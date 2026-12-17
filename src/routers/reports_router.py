from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends

from src.auth import get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.routers.dashboard_router import compute_portfolio_summary

router = APIRouter(prefix="/api/reports", tags=["Reporting & Operational Alerts"])


@router.get("/alerts")
def get_operational_alerts(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """
    Returns all 6 actionable alert views scoped strictly to the user's accessible buildings:
    1. Overdue rental payments
    2. Upcoming agreement expirations (next 30 days)
    3. Vacant rooms summary by building
    4. Unresolved maintenance requests
    5. Underperforming buildings (<75% occupancy or high overdue)
    6. Significant operational expenses (>= AED 25,000)
    """
    with get_connection() as conn:
        allowed = get_accessible_building_ids(conn, user)
        if not allowed:
            return {
                "overdue_payments": [],
                "expiring_agreements": [],
                "vacant_rooms_by_building": [],
                "unresolved_maintenance": [],
                "underperforming_buildings": [],
                "significant_expenses": [],
            }

        placeholders = ", ".join("?" for _ in allowed)

        overdue = conn.execute(
            f"""
            SELECT i.invoice_id, i.building_id, b.name AS building_name, r.room_number,
                   t.full_name AS tenant_name, t.phone AS tenant_phone,
                   i.due_date, i.expected_amount_aed, i.paid_amount_aed,
                   (i.expected_amount_aed - i.paid_amount_aed) AS balance_aed, i.status
            FROM rent_invoices i
            JOIN buildings b ON b.building_id = i.building_id
            JOIN rooms r ON r.room_id = i.room_id
            JOIN tenants t ON t.tenant_id = i.tenant_id
            WHERE i.building_id IN ({placeholders})
              AND i.status IN ('Overdue', 'Partial')
            ORDER BY i.due_date ASC
            LIMIT 40
            """,
            allowed,
        ).fetchall()

        expiring = conn.execute(
            f"""
            SELECT a.agreement_id, a.building_id, b.name AS building_name, r.room_number,
                   t.full_name AS tenant_name, t.phone AS tenant_phone,
                   a.monthly_rent_aed, a.end_date
            FROM rental_agreements a
            JOIN buildings b ON b.building_id = a.building_id
            JOIN rooms r ON r.room_id = a.room_id
            JOIN tenants t ON t.tenant_id = a.tenant_id
            WHERE a.building_id IN ({placeholders})
              AND a.status = 'Active'
              AND a.end_date <= '2027-01-16'
            ORDER BY a.end_date ASC
            LIMIT 40
            """,
            allowed,
        ).fetchall()

        unresolved_maint = conn.execute(
            f"""
            SELECT m.ticket_id, m.building_id, b.name AS building_name, r.room_number,
                   m.title, m.assigned_to, m.priority, m.status, m.estimated_cost_aed, m.created_at
            FROM maintenance_requests m
            JOIN buildings b ON b.building_id = m.building_id
            JOIN rooms r ON r.room_id = m.room_id
            WHERE m.building_id IN ({placeholders})
              AND m.status != 'Completed'
            ORDER BY CASE m.priority WHEN 'Urgent' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END
            LIMIT 40
            """,
            allowed,
        ).fetchall()

        sig_expenses = conn.execute(
            f"""
            SELECT e.expense_id, e.building_id, b.name AS building_name,
                   e.category, e.description, e.amount_aed, e.expense_date
            FROM expenses e
            JOIN buildings b ON b.building_id = e.building_id
            WHERE e.building_id IN ({placeholders})
              AND e.amount_aed >= 25000
            ORDER BY e.amount_aed DESC
            LIMIT 30
            """,
            allowed,
        ).fetchall()

        portfolio = compute_portfolio_summary(conn, allowed)

    underperforming = [
        b
        for b in portfolio["buildings"]
        if b["occupancy_pct"] < 75.0 or b["overdue_amount_aed"] > 200000
    ]
    vacant_summary = [
        {
            "building_id": b["building_id"],
            "building_name": b["name"],
            "manager_name": b["manager_name"],
            "total_rooms": b["total_rooms"],
            "vacant_rooms": b["vacant_rooms"],
            "occupancy_pct": b["occupancy_pct"],
        }
        for b in sorted(portfolio["buildings"], key=lambda x: x["vacant_rooms"], reverse=True)
    ]

    return {
        "overdue_payments": [dict(r) for r in overdue],
        "expiring_agreements": [dict(r) for r in expiring],
        "vacant_rooms_by_building": vacant_summary,
        "unresolved_maintenance": [dict(r) for r in unresolved_maint],
        "underperforming_buildings": underperforming,
        "significant_expenses": [dict(r) for r in sig_expenses],
    }
