from __future__ import annotations

import csv
import io
import uuid
from datetime import date
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from src.audit_service import record_audit
from src.auth import assert_building_access, get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.models import CreateExpenseRequest, RecordPaymentRequest
from src.routers.dashboard_router import compute_portfolio_summary
from src.seed import TODAY, utc_now_iso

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
        record_audit(
            conn,
            user=user,
            action="RENT_PAYMENT_RECORDED",
            entity_type="Payment",
            entity_id=payment_id,
            building_id=inv["building_id"],
            summary=f"Recorded AED {req.amount_aed:,.2f} ({req.payment_method}) for invoice {invoice_id} -> {new_status}.",
            details={"invoice_id": invoice_id, "amount_aed": req.amount_aed, "reference_no": ref_no},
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
        record_audit(
            conn,
            user=user,
            action="EXPENSE_RECORDED",
            entity_type="Expense",
            entity_id=exp_id,
            building_id=req.building_id,
            summary=f"Logged {req.category} expense of AED {req.amount_aed:,.2f} for {req.building_id}.",
            details={"category": req.category, "amount_aed": req.amount_aed, "expense_date": req.expense_date},
        )
    return {"expense_id": exp_id, "building_id": req.building_id, "amount_aed": req.amount_aed}


@router.get("/aging")
def get_overdue_aging_and_expenses(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Returns overdue receivables aging (0-30, 31-60, 60+ days) and expense category breakdown."""
    with get_connection() as conn:
        allowed = get_accessible_building_ids(conn, user)
        if not allowed:
            return {"aging_buckets": [], "expenses_by_category": []}
        placeholders = ", ".join("?" for _ in allowed)

        overdue_rows = conn.execute(
            f"""
            SELECT due_date, (expected_amount_aed - paid_amount_aed) AS balance_aed
            FROM rent_invoices
            WHERE building_id IN ({placeholders})
              AND status IN ('Overdue', 'Partial')
              AND (expected_amount_aed - paid_amount_aed) > 0
            """,
            allowed,
        ).fetchall()

        buckets = {
            "0-30 Days": {"bucket": "0-30 Days", "invoices_count": 0, "amount_aed": 0.0},
            "31-60 Days": {"bucket": "31-60 Days", "invoices_count": 0, "amount_aed": 0.0},
            "60+ Days": {"bucket": "60+ Days", "invoices_count": 0, "amount_aed": 0.0},
        }
        for r in overdue_rows:
            try:
                due_dt = date.fromisoformat(r["due_date"])
                days = max((TODAY - due_dt).days, 0)
            except Exception:
                days = 15
            key = "0-30 Days" if days <= 30 else ("31-60 Days" if days <= 60 else "60+ Days")
            buckets[key]["invoices_count"] += 1
            buckets[key]["amount_aed"] = round(buckets[key]["amount_aed"] + float(r["balance_aed"]), 2)

        exp_cats = conn.execute(
            f"""
            SELECT category, COUNT(*) AS entries_count, SUM(amount_aed) AS total_aed
            FROM expenses
            WHERE building_id IN ({placeholders})
            GROUP BY category
            ORDER BY total_aed DESC
            """,
            allowed,
        ).fetchall()

    return {
        "aging_buckets": list(buckets.values()),
        "expenses_by_category": [
            {
                "category": r["category"],
                "entries_count": int(r["entries_count"]),
                "total_aed": round(float(r["total_aed"] or 0.0), 2),
            }
            for r in exp_cats
        ],
    }


@router.get("/export/{report_type}.csv")
def export_finance_csv(
    report_type: str,
    building_id: str | None = Query(default=None),
    user: dict[str, Any] = Depends(get_current_user),
):
    if report_type not in ("invoices", "overdue", "expenses"):
        raise HTTPException(status_code=400, detail="Unsupported CSV export type.")
    with get_connection() as conn:
        if building_id:
            assert_building_access(conn, user, building_id)
            allowed = [building_id]
        else:
            allowed = get_accessible_building_ids(conn, user)
        placeholders = ", ".join("?" for _ in allowed)

        buf = io.StringIO()
        writer = csv.writer(buf)

        if report_type in ("invoices", "overdue"):
            status_clause = "AND i.status IN ('Overdue', 'Partial')" if report_type == "overdue" else ""
            rows = conn.execute(
                f"""
                SELECT i.invoice_id, i.building_id, b.name AS building_name, r.room_number,
                       t.full_name AS tenant_name, i.billing_month, i.due_date,
                       i.expected_amount_aed, i.paid_amount_aed,
                       (i.expected_amount_aed - i.paid_amount_aed) AS balance_aed, i.status
                FROM rent_invoices i
                JOIN buildings b ON b.building_id = i.building_id
                JOIN rooms r ON r.room_id = i.room_id
                JOIN tenants t ON t.tenant_id = i.tenant_id
                WHERE i.building_id IN ({placeholders}) {status_clause}
                ORDER BY i.building_id, i.due_date ASC
                """,
                allowed,
            ).fetchall()
            writer.writerow(["Invoice ID", "Building ID", "Building", "Room", "Tenant", "Month", "Due Date", "Expected AED", "Paid AED", "Balance AED", "Status"])
            for r in rows:
                writer.writerow([r["invoice_id"], r["building_id"], r["building_name"], r["room_number"], r["tenant_name"], r["billing_month"], r["due_date"], r["expected_amount_aed"], r["paid_amount_aed"], r["balance_aed"], r["status"]])
        else:
            rows = conn.execute(
                f"""
                SELECT e.expense_id, e.building_id, b.name AS building_name, e.category,
                       e.description, e.amount_aed, e.expense_date
                FROM expenses e
                JOIN buildings b ON b.building_id = e.building_id
                WHERE e.building_id IN ({placeholders})
                ORDER BY e.expense_date DESC
                """,
                allowed,
            ).fetchall()
            writer.writerow(["Expense ID", "Building ID", "Building", "Category", "Description", "Amount AED", "Date"])
            for r in rows:
                writer.writerow([r["expense_id"], r["building_id"], r["building_name"], r["category"], r["description"], r["amount_aed"], r["expense_date"]])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="waha-{report_type}-report.csv"'},
    )
