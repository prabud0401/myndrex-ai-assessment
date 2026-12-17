from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, Query

from src.auth import assert_building_access, get_accessible_building_ids, get_current_user
from src.db import get_connection

router = APIRouter(prefix="/api", tags=["Search & Audit Trail"])


@router.get("/search")
def global_command_search(
    q: str = Query(min_length=1, max_length=80),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Fast <100ms RBAC-scoped Global Command Search (⌘K) across rooms, tenants, and invoices."""
    term = f"%{q.strip()}%"
    with get_connection() as conn:
        allowed = get_accessible_building_ids(conn, user)
        if not allowed:
            return {"rooms": [], "tenants": [], "invoices": []}
        placeholders = ", ".join("?" for _ in allowed)

        rooms = conn.execute(
            f"""
            SELECT r.room_id, r.building_id, b.name AS building_name, r.room_number,
                   r.floor_number, r.room_type, r.status, r.monthly_rent_aed
            FROM rooms r
            JOIN buildings b ON b.building_id = r.building_id
            WHERE r.building_id IN ({placeholders})
              AND (r.room_number LIKE ? OR r.room_id LIKE ? OR b.name LIKE ?)
            ORDER BY r.building_id, r.room_number
            LIMIT 8
            """,
            allowed + [term, term, term],
        ).fetchall()

        tenants = conn.execute(
            f"""
            SELECT a.agreement_id, a.building_id, b.name AS building_name, a.room_id,
                   r.room_number, t.tenant_id, t.full_name, t.phone, a.status
            FROM rental_agreements a
            JOIN tenants t ON t.tenant_id = a.tenant_id
            JOIN rooms r ON r.room_id = a.room_id
            JOIN buildings b ON b.building_id = a.building_id
            WHERE a.building_id IN ({placeholders})
              AND a.status = 'Active'
              AND (t.full_name LIKE ? OR t.email LIKE ? OR t.phone LIKE ?)
            ORDER BY t.full_name
            LIMIT 8
            """,
            allowed + [term, term, term],
        ).fetchall()

        invoices = conn.execute(
            f"""
            SELECT i.invoice_id, i.building_id, b.name AS building_name, i.room_id,
                   r.room_number, t.full_name AS tenant_name, i.status,
                   (i.expected_amount_aed - i.paid_amount_aed) AS balance_aed
            FROM rent_invoices i
            JOIN buildings b ON b.building_id = i.building_id
            JOIN rooms r ON r.room_id = i.room_id
            JOIN tenants t ON t.tenant_id = i.tenant_id
            WHERE i.building_id IN ({placeholders})
              AND (i.invoice_id LIKE ? OR t.full_name LIKE ? OR r.room_number LIKE ?)
            ORDER BY CASE i.status WHEN 'Overdue' THEN 1 WHEN 'Partial' THEN 2 ELSE 3 END
            LIMIT 8
            """,
            allowed + [term, term, term],
        ).fetchall()

    return {
        "rooms": [dict(r) for r in rooms],
        "tenants": [dict(r) for r in tenants],
        "invoices": [dict(r) for r in invoices],
    }


@router.get("/audit")
def list_audit_logs(
    building_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=10, le=300),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        if building_id:
            assert_building_access(conn, user, building_id)
            where = ["building_id = ?"]
            params: list[Any] = [building_id]
        elif user["role"] == "Owner":
            where = ["1=1"]
            params = []
        else:
            allowed = get_accessible_building_ids(conn, user)
            if not allowed:
                return {"logs": []}
            placeholders = ", ".join("?" for _ in allowed)
            where = [f"building_id IN ({placeholders})"]
            params = list(allowed)

        if action and action != "ALL":
            where.append("action = ?")
            params.append(action)

        rows = conn.execute(
            f"""
            SELECT * FROM audit_logs
            WHERE {' AND '.join(where)}
            ORDER BY created_at DESC, log_id DESC
            LIMIT ?
            """,
            params + [limit],
        ).fetchall()

    logs = []
    for r in rows:
        item = dict(r)
        try:
            item["details"] = json.loads(item.pop("details_json", "{}"))
        except Exception:
            item["details"] = {}
        logs.append(item)
    return {"logs": logs}
