from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query

from src.auth import assert_building_access, get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.models import CreateExpenseRequest, RecordPaymentRequest
from src.routers.dashboard_router import compute_portfolio_summary
from src.seed import utc_now_iso

router = APIRouter(prefix="/api/finance", tags=["Financial Management"])


@router.get("/summary")
def get_finance_summary(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        building_ids = get_accessible_building_ids(conn, user)
        summary = compute_portfolio_summary(conn, building_ids)
    return {"kpis": summary["kpis"], "buildings": summary["buildings"]}


@router.get("/invoices")
def list_invoices(
    building_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        if building_id:
            assert_building_access(conn, user, building_id)
            allowed = [building_id]
        else:
            allowed = get_accessible_building_ids(conn, user)

        if not allowed:
            return {"total_items": 0, "total_pages": 1, "page": page, "invoices": []}

        placeholders = ", ".join("?" for _ in allowed)
        where = [f"i.building_id IN ({placeholders})"]
        params: list[Any] = list(allowed)

        if status and status != "ALL":
            if status == "OUTSTANDING":
                where.append("i.status IN ('Overdue', 'Partial', 'Pending')")
            else:
                where.append("i.status = ?")
                params.append(status)
        if search and search.strip():
            like = f"%{search.strip()}%"
            where.append("(t.full_name LIKE ? OR r.room_number LIKE ? OR i.invoice_id LIKE ?)")
            params.extend([like, like, like])

        where_sql = " AND ".join(where)
        total = conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM rent_invoices i
            JOIN tenants t ON t.tenant_id = i.tenant_id
            JOIN rooms r ON r.room_id = i.room_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()["cnt"]

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT i.invoice_id, i.agreement_id, i.building_id, b.name AS building_name,
                   i.room_id, r.room_number, i.tenant_id, t.full_name AS tenant_name,
                   t.phone AS tenant_phone, i.billing_month, i.due_date,
                   i.expected_amount_aed, i.paid_amount_aed,
                   (i.expected_amount_aed - i.paid_amount_aed) AS balance_aed,
                   i.status
            FROM rent_invoices i
            JOIN buildings b ON b.building_id = i.building_id
            JOIN rooms r ON r.room_id = i.room_id
            JOIN tenants t ON t.tenant_id = i.tenant_id
            WHERE {where_sql}
            ORDER BY CASE i.status WHEN 'Overdue' THEN 1 WHEN 'Partial' THEN 2 WHEN 'Pending' THEN 3 ELSE 4 END,
                     i.due_date ASC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

    total_pages = max(1, (int(total) + page_size - 1) // page_size)
    return {
        "page": page,
        "page_size": page_size,
        "total_items": int(total),
        "total_pages": total_pages,
        "invoices": [dict(r) for r in rows],
    }


@router.post("/invoices/{invoice_id}/payments", status_code=201)
def record_payment(
    invoice_id: str,
    req: RecordPaymentRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Records a rental payment (Scenario 3) and updates invoice & portfolio balances live."""
    now_iso = utc_now_iso()
    with get_connection() as conn:
        inv = conn.execute(
            "SELECT * FROM rent_invoices WHERE invoice_id = ?", (invoice_id,)
        ).fetchone()
        if not inv:
            raise HTTPException(status_code=404, detail=f"Invoice '{invoice_id}' not found.")
        assert_building_access(conn, user, inv["building_id"])

        expected = float(inv["expected_amount_aed"])
        already_paid = float(inv["paid_amount_aed"])
        remaining = round(expected - already_paid, 2)
        if remaining <= 0:
            raise HTTPException(status_code=400, detail="Invoice is already fully paid.")
        if req.amount_aed > remaining + 0.01:
            raise HTTPException(
                status_code=400,
                detail=f"Payment AED {req.amount_aed:,.2f} exceeds remaining balance AED {remaining:,.2f}.",
            )

        new_paid = round(already_paid + req.amount_aed, 2)
        new_status = "Paid" if new_paid >= expected - 0.01 else "Partial"
        payment_id = f"PAY-{uuid.uuid4().hex[:6].upper()}"
        ref_no = req.reference_no.strip() or f"RCPT-{payment_id}"

        conn.execute(
            """
            INSERT INTO payments (
                payment_id, invoice_id, building_id, tenant_id,
                amount_aed, payment_method, reference_no, recorded_by, paid_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payment_id,
                invoice_id,
                inv["building_id"],
                inv["tenant_id"],
                req.amount_aed,
                req.payment_method,
                ref_no,
                user["user_id"],
                now_iso,
            ),
        )
        conn.execute(
            "UPDATE rent_invoices SET paid_amount_aed = ?, status = ? WHERE invoice_id = ?",
            (new_paid, new_status, invoice_id),
        )

    return {
        "payment_id": payment_id,
        "invoice_id": invoice_id,
        "building_id": inv["building_id"],
        "amount_paid_aed": req.amount_aed,
        "total_paid_aed": new_paid,
        "remaining_balance_aed": round(expected - new_paid, 2),
        "invoice_status": new_status,
        "recorded_by": user["full_name"],
    }


@router.get("/expenses")
def list_expenses(
    building_id: str | None = Query(default=None),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        if building_id:
            assert_building_access(conn, user, building_id)
            allowed = [building_id]
        else:
            allowed = get_accessible_building_ids(conn, user)

        if not allowed:
            return {"expenses": []}

        placeholders = ", ".join("?" for _ in allowed)
        rows = conn.execute(
            f"""
            SELECT e.*, b.name AS building_name, u.full_name AS recorded_by_name
            FROM expenses e
            JOIN buildings b ON b.building_id = e.building_id
            JOIN users u ON u.user_id = e.recorded_by
            WHERE e.building_id IN ({placeholders})
            ORDER BY e.expense_date DESC, e.created_at DESC
            LIMIT 200
            """,
            allowed,
        ).fetchall()
    return {"expenses": [dict(r) for r in rows]}


@router.post("/expenses", status_code=201)
def create_expense(
    req: CreateExpenseRequest, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    now_iso = utc_now_iso()
    with get_connection() as conn:
        assert_building_access(conn, user, req.building_id)
        exp_id = f"EXP-{uuid.uuid4().hex[:6].upper()}"
        conn.execute(
            """
            INSERT INTO expenses (
                expense_id, building_id, category, description,
                amount_aed, expense_date, maintenance_id, recorded_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                exp_id,
                req.building_id,
                req.category,
                req.description,
                req.amount_aed,
                req.expense_date,
                user["user_id"],
                now_iso,
            ),
        )
    return {"expense_id": exp_id, "building_id": req.building_id, "amount_aed": req.amount_aed}
