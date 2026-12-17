from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query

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
    return {
        "building_id": building_id,
        "building_name": bld["name"],
        "new_manager": dict(mgr),
        "updated_by": owner["full_name"],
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
