from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query

from src.audit_service import record_audit
from src.auth import (
    assert_building_access,
    get_accessible_building_ids,
    get_current_user,
    require_owner,
)
from src.db import get_connection
from src.models import ReassignManagerRequest
from src.routers.dashboard_router import compute_portfolio_summary

router = APIRouter(prefix="/api/buildings", tags=["Buildings & Room Explorer"])


@router.get("")
def list_buildings(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        building_ids = get_accessible_building_ids(conn, user)
        summary = compute_portfolio_summary(conn, building_ids)
        managers = [
            dict(r)
            for r in conn.execute(
                "SELECT user_id, full_name, email FROM users WHERE role = 'PropertyManager' ORDER BY user_id ASC"
            ).fetchall()
        ]
    return {"buildings": summary["buildings"], "managers": managers}


@router.get("/{building_id}")
def get_building_detail(
    building_id: str, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    with get_connection() as conn:
        assert_building_access(conn, user, building_id)
        summary = compute_portfolio_summary(conn, [building_id])
        floor_rows = conn.execute(
            """
            SELECT floor_number,
                   COUNT(*) AS total,
                   SUM(CASE WHEN status = 'Occupied' THEN 1 ELSE 0 END) AS occupied,
                   SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) AS available,
                   SUM(CASE WHEN status = 'Under maintenance' THEN 1 ELSE 0 END) AS maintenance
            FROM rooms
            WHERE building_id = ?
            GROUP BY floor_number
            ORDER BY floor_number ASC
            """,
            (building_id,),
        ).fetchall()
    return {
        "building": summary["buildings"][0],
        "floors": [dict(r) for r in floor_rows],
    }


@router.patch("/{building_id}/manager")
def reassign_building_manager(
    building_id: str,
    req: ReassignManagerRequest,
    owner: dict[str, Any] = Depends(require_owner),
) -> dict[str, Any]:
    with get_connection() as conn:
        bld = conn.execute(
            "SELECT * FROM buildings WHERE building_id = ?", (building_id,)
        ).fetchone()
        if not bld:
            raise HTTPException(status_code=404, detail=f"Building '{building_id}' not found.")
        mgr = conn.execute(
            "SELECT user_id, full_name, email FROM users WHERE user_id = ? AND role = 'PropertyManager'",
            (req.manager_id,),
        ).fetchone()
        if not mgr:
            raise HTTPException(
                status_code=400, detail=f"PropertyManager '{req.manager_id}' not found."
            )
        conn.execute(
            "UPDATE buildings SET manager_id = ? WHERE building_id = ?",
            (req.manager_id, building_id),
        )
        record_audit(
            conn,
            user=owner,
            action="MANAGER_REASSIGNED",
            entity_type="Building",
            entity_id=building_id,
            building_id=building_id,
            summary=f"Reassigned {bld['name']} ({building_id}) to {mgr['full_name']}.",
            details={"previous_manager_id": bld["manager_id"], "new_manager_id": req.manager_id},
        )
    return {
        "building_id": building_id,
        "building_name": bld["name"],
        "new_manager": dict(mgr),
        "updated_by": owner["full_name"],
    }


@router.get("/rooms/{room_id}/detail")
def get_room_detail(
    room_id: str, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    """Full room slide-over drawer payload: room status, active lease, invoices/payments, maintenance."""
    with get_connection() as conn:
        room = conn.execute(
            """
            SELECT r.*, b.name AS building_name, b.district, b.manager_id
            FROM rooms r
            JOIN buildings b ON b.building_id = r.building_id
            WHERE r.room_id = ?
            """,
            (room_id,),
        ).fetchone()
        if not room:
            raise HTTPException(status_code=404, detail=f"Room '{room_id}' not found.")
        assert_building_access(conn, user, room["building_id"])

        active_lease = conn.execute(
            """
            SELECT a.*, t.full_name AS tenant_name, t.email AS tenant_email,
                   t.phone AS tenant_phone, t.nationality, t.id_reference
            FROM rental_agreements a
            JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE a.room_id = ? AND a.status = 'Active'
            LIMIT 1
            """,
            (room_id,),
        ).fetchone()

        lease_history = conn.execute(
            """
            SELECT a.agreement_id, a.start_date, a.end_date, a.monthly_rent_aed, a.status,
                   t.full_name AS tenant_name
            FROM rental_agreements a
            JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE a.room_id = ?
            ORDER BY a.created_at DESC
            LIMIT 10
            """,
            (room_id,),
        ).fetchall()

        invoices = conn.execute(
            """
            SELECT i.invoice_id, i.billing_month, i.due_date, i.expected_amount_aed,
                   i.paid_amount_aed, (i.expected_amount_aed - i.paid_amount_aed) AS balance_aed,
                   i.status, t.full_name AS tenant_name
            FROM rent_invoices i
            JOIN tenants t ON t.tenant_id = i.tenant_id
            WHERE i.room_id = ?
            ORDER BY i.due_date DESC
            LIMIT 12
            """,
            (room_id,),
        ).fetchall()

        maintenance = conn.execute(
            """
            SELECT ticket_id, title, category, assigned_to, priority, status,
                   estimated_cost_aed, actual_cost_aed, created_at, completed_at
            FROM maintenance_requests
            WHERE room_id = ?
            ORDER BY created_at DESC
            LIMIT 12
            """,
            (room_id,),
        ).fetchall()

    return {
        "room": dict(room),
        "active_lease": dict(active_lease) if active_lease else None,
        "lease_history": [dict(r) for r in lease_history],
        "invoices": [dict(r) for r in invoices],
        "maintenance": [dict(r) for r in maintenance],
    }


@router.get("/{building_id}/rooms")
def list_building_rooms(
    building_id: str,
    floor: int | None = Query(default=None, ge=1, le=50),
    status: str | None = Query(default=None),
    room_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=5, le=100),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Fast indexed, server-side paginated room explorer designed for 600–700 rooms/building
    with zero excessive scrolling.
    """
    with get_connection() as conn:
        assert_building_access(conn, user, building_id)

        where = ["r.building_id = ?"]
        params: list[Any] = [building_id]
        if floor is not None:
            where.append("r.floor_number = ?")
            params.append(floor)
        if status:
            where.append("r.status = ?")
            params.append(status)
        if room_type:
            where.append("r.room_type = ?")
            params.append(room_type)
        if search and search.strip():
            like = f"%{search.strip()}%"
            where.append("(r.room_number LIKE ? OR t.full_name LIKE ?)")
            params.extend([like, like])

        where_sql = " AND ".join(where)

        total_count = conn.execute(
            f"""
            SELECT COUNT(*) AS cnt
            FROM rooms r
            LEFT JOIN rental_agreements a ON a.room_id = r.room_id AND a.status = 'Active'
            LEFT JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE {where_sql}
            """,
            params,
        ).fetchone()["cnt"]

        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT r.room_id, r.building_id, r.room_number, r.floor_number,
                   r.room_type, r.monthly_rent_aed, r.status,
                   a.agreement_id, a.end_date AS lease_end_date,
                   t.tenant_id, t.full_name AS tenant_name, t.phone AS tenant_phone
            FROM rooms r
            LEFT JOIN rental_agreements a ON a.room_id = r.room_id AND a.status = 'Active'
            LEFT JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE {where_sql}
            ORDER BY r.floor_number ASC, r.room_number ASC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

    total_pages = max(1, (int(total_count) + page_size - 1) // page_size)
    return {
        "building_id": building_id,
        "page": page,
        "page_size": page_size,
        "total_items": int(total_count),
        "total_pages": total_pages,
        "rooms": [dict(r) for r in rows],
    }
