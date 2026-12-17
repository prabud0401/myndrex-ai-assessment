from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query

from src.audit_service import record_audit
from src.auth import assert_building_access, get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.models import CreateMaintenanceRequest, UpdateMaintenanceRequest
from src.seed import TODAY, utc_now_iso

router = APIRouter(prefix="/api/maintenance", tags=["Maintenance Management"])


@router.get("")
def list_maintenance(
    building_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    with get_connection() as conn:
        if building_id:
            assert_building_access(conn, user, building_id)
            allowed = [building_id]
        else:
            allowed = get_accessible_building_ids(conn, user)

        if not allowed:
            return {"tickets": []}

        placeholders = ", ".join("?" for _ in allowed)
        where = [f"m.building_id IN ({placeholders})"]
        params: list[Any] = list(allowed)

        if status and status != "ALL":
            where.append("m.status = ?")
            params.append(status)
        if priority and priority != "ALL":
            where.append("m.priority = ?")
            params.append(priority)

        where_sql = " AND ".join(where)
        rows = conn.execute(
            f"""
            SELECT m.*, b.name AS building_name, r.room_number, r.status AS room_status,
                   u.full_name AS created_by_name
            FROM maintenance_requests m
            JOIN buildings b ON b.building_id = m.building_id
            JOIN rooms r ON r.room_id = m.room_id
            JOIN users u ON u.user_id = m.created_by
            WHERE {where_sql}
            ORDER BY CASE m.status WHEN 'Open' THEN 1 WHEN 'In Progress' THEN 2 ELSE 3 END,
                     CASE m.priority WHEN 'Urgent' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END,
                     m.created_at DESC
            LIMIT 200
            """,
            params,
        ).fetchall()
    return {"tickets": [dict(r) for r in rows]}


@router.post("", status_code=201)
def create_maintenance_ticket(
    req: CreateMaintenanceRequest, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    """
    Creates a maintenance request (Scenario 4).
    When mark_room_unavailable=True, updates room status to 'Under maintenance'.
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

        ticket_id = f"MNT-{uuid.uuid4().hex[:6].upper()}"
        conn.execute(
            """
            INSERT INTO maintenance_requests (
                ticket_id, building_id, room_id, title, description, category,
                assigned_to, priority, status, mark_room_unavailable,
                estimated_cost_aed, actual_cost_aed, created_by, created_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?, ?, NULL, ?, ?, NULL)
            """,
            (
                ticket_id,
                req.building_id,
                req.room_id,
                req.title,
                req.description,
                req.category,
                req.assigned_to,
                req.priority,
                1 if req.mark_room_unavailable else 0,
                req.estimated_cost_aed,
                user["user_id"],
                now_iso,
            ),
        )

        new_room_status = room["status"]
        if req.mark_room_unavailable:
            new_room_status = "Under maintenance"
            conn.execute(
                "UPDATE rooms SET status = 'Under maintenance' WHERE room_id = ?",
                (req.room_id,),
            )

        record_audit(
            conn,
            user=user,
            action="MAINTENANCE_CREATED",
            entity_type="Maintenance",
            entity_id=ticket_id,
            building_id=req.building_id,
            summary=f"Opened {req.priority} ticket '{req.title}' for Room {room['room_number']} (status: {new_room_status}).",
            details={"room_id": req.room_id, "assigned_to": req.assigned_to, "estimated_cost_aed": req.estimated_cost_aed},
        )

    return {
        "ticket_id": ticket_id,
        "building_id": req.building_id,
        "room_id": req.room_id,
        "room_status": new_room_status,
        "status": "Open",
    }


@router.patch("/{ticket_id}")
def update_maintenance_ticket(
    ticket_id: str,
    req: UpdateMaintenanceRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """
    Updates a maintenance ticket. When transitioning to 'Completed':
    1. Records actual_cost_aed and creates a linked building operating expense row.
    2. Restores room status to 'Occupied' (if an Active lease exists) or 'Available'.
    """
    now_iso = utc_now_iso()
    with get_connection() as conn:
        ticket = conn.execute(
            "SELECT * FROM maintenance_requests WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
        assert_building_access(conn, user, ticket["building_id"])

        assigned_to = req.assigned_to or ticket["assigned_to"]
        priority = req.priority or ticket["priority"]
        new_status = req.status or ticket["status"]
        actual_cost = (
            req.actual_cost_aed
            if req.actual_cost_aed is not None
            else ticket["actual_cost_aed"]
        )
        completed_at = ticket["completed_at"]

        expense_id = None
        restored_room_status = None

        if new_status == "Completed" and ticket["status"] != "Completed":
            completed_at = now_iso
            cost_to_book = float(actual_cost if actual_cost is not None else ticket["estimated_cost_aed"])
            actual_cost = cost_to_book

            if cost_to_book > 0:
                expense_id = f"EXP-{uuid.uuid4().hex[:6].upper()}"
                conn.execute(
                    """
                    INSERT INTO expenses (
                        expense_id, building_id, category, description,
                        amount_aed, expense_date, maintenance_id, recorded_by, created_at
                    ) VALUES (?, ?, 'Maintenance', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        expense_id,
                        ticket["building_id"],
                        f"Completed ticket {ticket_id}: {ticket['title']}",
                        cost_to_book,
                        TODAY.isoformat(),
                        ticket_id,
                        user["user_id"],
                        now_iso,
                    ),
                )

            # Restore room availability if it was marked Under maintenance
            active_lease = conn.execute(
                "SELECT agreement_id FROM rental_agreements WHERE room_id = ? AND status = 'Active'",
                (ticket["room_id"],),
            ).fetchone()
            restored_room_status = "Occupied" if active_lease else "Available"
            conn.execute(
                "UPDATE rooms SET status = ? WHERE room_id = ?",
                (restored_room_status, ticket["room_id"]),
            )

        conn.execute(
            """
            UPDATE maintenance_requests
            SET assigned_to = ?, priority = ?, status = ?, actual_cost_aed = ?, completed_at = ?
            WHERE ticket_id = ?
            """,
            (assigned_to, priority, new_status, actual_cost, completed_at, ticket_id),
        )
        record_audit(
            conn,
            user=user,
            action="MAINTENANCE_COMPLETED" if new_status == "Completed" else "MAINTENANCE_UPDATED",
            entity_type="Maintenance",
            entity_id=ticket_id,
            building_id=ticket["building_id"],
            summary=f"Updated ticket {ticket_id} to {new_status}" + (f" (actual cost AED {actual_cost:,.2f}, room -> {restored_room_status})." if new_status == "Completed" else "."),
            details={"status": new_status, "actual_cost_aed": actual_cost, "expense_id": expense_id},
        )

    return {
        "ticket_id": ticket_id,
        "status": new_status,
        "actual_cost_aed": actual_cost,
        "expense_id": expense_id,
        "restored_room_status": restored_room_status,
    }
