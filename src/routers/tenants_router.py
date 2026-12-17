from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query

from src.audit_service import record_audit
from src.auth import assert_building_access, get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.models import CheckoutRequest, OnboardTenantRequest, RenewAgreementRequest
from src.seed import CURRENT_BILLING_MONTH, utc_now_iso

router = APIRouter(prefix="/api", tags=["Tenants & Rental Agreements"])


@router.get("/tenants")
def list_tenants(
    building_id: str | None = Query(default=None),
    status: str | None = Query(default="Active"),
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
            return {"total_items": 0, "total_pages": 1, "page": page, "agreements": []}

        placeholders = ", ".join("?" for _ in allowed)
        where = [f"a.building_id IN ({placeholders})"]
        params: list[Any] = list(allowed)

        if status and status != "ALL":
            where.append("a.status = ?")
            params.append(status)
        if search and search.strip():
            like = f"%{search.strip()}%"
            where.append("(t.full_name LIKE ? OR t.email LIKE ? OR r.room_number LIKE ? OR a.agreement_id LIKE ?)")
            params.extend([like, like, like, like])

        where_sql = " AND ".join(where)
        total = conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM rental_agreements a
            JOIN tenants t ON t.tenant_id = a.tenant_id
            JOIN rooms r ON r.room_id = a.room_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()["cnt"]

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT a.agreement_id, a.building_id, b.name AS building_name,
                   a.room_id, r.room_number, r.floor_number, r.room_type,
                   a.tenant_id, t.full_name AS tenant_name, t.email AS tenant_email,
                   t.phone AS tenant_phone, t.nationality,
                   a.monthly_rent_aed, a.payment_frequency, a.security_deposit_aed,
                   a.start_date, a.end_date, a.status
            FROM rental_agreements a
            JOIN buildings b ON b.building_id = a.building_id
            JOIN rooms r ON r.room_id = a.room_id
            JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE {where_sql}
            ORDER BY a.created_at DESC, a.agreement_id DESC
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
        "agreements": [dict(r) for r in rows],
    }


@router.post("/tenants/onboard", status_code=201)
def onboard_tenant(
    req: OnboardTenantRequest, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    """
    Atomic Tenant Onboarding workflow (Scenario 2):
    1. Enforces backend RBAC on building_id (403 if unassigned manager).
    2. Verifies room exists, belongs to building, is Available, and has NO active agreement
       (backed by DB unique partial index idx_one_active_lease_per_room -> HTTP 409 Conflict).
    3. Registers tenant, creates rental agreement, sets room -> Occupied, generates current rent invoice,
       and optionally records initial payment so dashboard & financials update immediately.
    """
    now_iso = utc_now_iso()
    with get_connection() as conn:
        assert_building_access(conn, user, req.building_id)

        room = conn.execute(
            "SELECT * FROM rooms WHERE room_id = ? AND building_id = ?",
            (req.room_id, req.building_id),
        ).fetchone()
        if not room:
            raise HTTPException(
                status_code=404,
                detail=f"Room '{req.room_id}' not found in building '{req.building_id}'.",
            )

        existing_active = conn.execute(
            "SELECT agreement_id FROM rental_agreements WHERE room_id = ? AND status = 'Active'",
            (req.room_id,),
        ).fetchone()
        if existing_active or room["status"] != "Available":
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Room conflict: Room {room['room_number']} ({req.room_id}) is currently "
                    f"'{room['status']}' and cannot be double-booked."
                ),
            )

        tenant_id = f"TNT-{uuid.uuid4().hex[:6].upper()}"
        agreement_id = f"AGR-{uuid.uuid4().hex[:6].upper()}"
        invoice_id = f"INV-{uuid.uuid4().hex[:6].upper()}"

        conn.execute(
            """
            INSERT INTO tenants (tenant_id, full_name, email, phone, nationality, id_reference, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (tenant_id, req.full_name, req.email, req.phone, req.nationality, req.id_reference, now_iso),
        )
        conn.execute(
            """
            INSERT INTO rental_agreements (
                agreement_id, building_id, room_id, tenant_id, monthly_rent_aed,
                payment_frequency, security_deposit_aed, start_date, end_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', ?)
            """,
            (
                agreement_id,
                req.building_id,
                req.room_id,
                tenant_id,
                req.monthly_rent_aed,
                req.payment_frequency,
                req.security_deposit_aed,
                req.start_date,
                req.end_date,
                now_iso,
            ),
        )
        conn.execute(
            "UPDATE rooms SET status = 'Occupied', monthly_rent_aed = ? WHERE room_id = ?",
            (req.monthly_rent_aed, req.room_id),
        )

        paid_amt = min(float(req.initial_payment_aed), float(req.monthly_rent_aed))
        if paid_amt >= req.monthly_rent_aed:
            inv_status = "Paid"
        elif paid_amt > 0:
            inv_status = "Partial"
        else:
            inv_status = "Pending"

        conn.execute(
            """
            INSERT INTO rent_invoices (
                invoice_id, agreement_id, building_id, room_id, tenant_id,
                billing_month, due_date, expected_amount_aed, paid_amount_aed, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                agreement_id,
                req.building_id,
                req.room_id,
                tenant_id,
                CURRENT_BILLING_MONTH,
                req.start_date,
                req.monthly_rent_aed,
                paid_amt,
                inv_status,
                now_iso,
            ),
        )

        payment_id = None
        if paid_amt > 0:
            payment_id = f"PAY-{uuid.uuid4().hex[:6].upper()}"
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
                    req.building_id,
                    tenant_id,
                    paid_amt,
                    req.payment_method,
                    f"ONBOARD-{agreement_id}",
                    user["user_id"],
                    now_iso,
                ),
            )

        record_audit(
            conn,
            user=user,
            action="TENANT_ONBOARDED",
            entity_type="Agreement",
            entity_id=agreement_id,
            building_id=req.building_id,
            summary=f"Onboarded {req.full_name} to Room {room['room_number']} ({req.building_id}) at AED {req.monthly_rent_aed:,.0f}/mo.",
            details={"room_id": req.room_id, "tenant_id": tenant_id, "initial_payment_aed": paid_amt},
        )

    return {
        "tenant_id": tenant_id,
        "agreement_id": agreement_id,
        "invoice_id": invoice_id,
        "payment_id": payment_id,
        "room_id": req.room_id,
        "room_status": "Occupied",
        "invoice_status": inv_status,
    }


@router.post("/agreements/{agreement_id}/renew")
def renew_agreement(
    agreement_id: str,
    req: RenewAgreementRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        ag = conn.execute(
            "SELECT * FROM rental_agreements WHERE agreement_id = ?", (agreement_id,)
        ).fetchone()
        if not ag:
            raise HTTPException(status_code=404, detail="Rental agreement not found.")
        assert_building_access(conn, user, ag["building_id"])
        if ag["status"] != "Active":
            raise HTTPException(status_code=400, detail="Only Active agreements can be renewed.")

        new_rent = req.new_monthly_rent_aed or float(ag["monthly_rent_aed"])
        conn.execute(
            "UPDATE rental_agreements SET end_date = ?, monthly_rent_aed = ? WHERE agreement_id = ?",
            (req.new_end_date, new_rent, agreement_id),
        )
        conn.execute(
            "UPDATE rooms SET monthly_rent_aed = ? WHERE room_id = ?",
            (new_rent, ag["room_id"]),
        )
        record_audit(
            conn,
            user=user,
            action="LEASE_RENEWED",
            entity_type="Agreement",
            entity_id=agreement_id,
            building_id=ag["building_id"],
            summary=f"Renewed agreement {agreement_id} through {req.new_end_date} at AED {new_rent:,.0f}/mo.",
            details={"room_id": ag["room_id"], "new_end_date": req.new_end_date, "monthly_rent_aed": new_rent},
        )
    return {
        "agreement_id": agreement_id,
        "new_end_date": req.new_end_date,
        "monthly_rent_aed": new_rent,
    }


@router.post("/agreements/{agreement_id}/checkout")
def checkout_tenant(
    agreement_id: str,
    req: CheckoutRequest | None = None,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    deduction = float(req.deposit_deduction_aed) if req else 0.0
    note = req.settlement_note if req else "Unit inspection completed; deposit settled."
    with get_connection() as conn:
        ag = conn.execute(
            "SELECT * FROM rental_agreements WHERE agreement_id = ?", (agreement_id,)
        ).fetchone()
        if not ag:
            raise HTTPException(status_code=404, detail="Rental agreement not found.")
        assert_building_access(conn, user, ag["building_id"])
        if ag["status"] != "Active":
            raise HTTPException(status_code=400, detail="Agreement is already ended.")

        deposit = float(ag["security_deposit_aed"])
        refund_aed = round(max(deposit - deduction, 0.0), 2)

        conn.execute(
            "UPDATE rental_agreements SET status = 'Ended' WHERE agreement_id = ?",
            (agreement_id,),
        )
        conn.execute(
            "UPDATE rooms SET status = 'Available' WHERE room_id = ?",
            (ag["room_id"],),
        )
        record_audit(
            conn,
            user=user,
            action="TENANT_CHECKED_OUT",
            entity_type="Agreement",
            entity_id=agreement_id,
            building_id=ag["building_id"],
            summary=f"Checked out {agreement_id} ({ag['room_id']}); refunded AED {refund_aed:,.2f} of AED {deposit:,.2f} deposit.",
            details={"room_id": ag["room_id"], "deposit_deduction_aed": deduction, "refund_aed": refund_aed, "note": note},
        )
    return {
        "agreement_id": agreement_id,
        "room_id": ag["room_id"],
        "agreement_status": "Ended",
        "room_status": "Available",
        "deposit_aed": deposit,
        "deposit_deduction_aed": deduction,
        "deposit_refund_aed": refund_aed,
    }
