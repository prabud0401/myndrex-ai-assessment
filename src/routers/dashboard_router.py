from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends

from src.auth import get_accessible_building_ids, get_current_user
from src.db import DBConnection, get_connection

router = APIRouter(prefix="/api/dashboard", tags=["Executive Dashboard"])


def compute_portfolio_summary(conn: DBConnection, building_ids: list[str]) -> dict[str, Any]:
    if not building_ids:
        return {"kpis": {}, "buildings": [], "alerts_summary": {}}

    placeholders = ", ".join("?" for _ in building_ids)

    blds = conn.execute(
        f"""
        SELECT b.building_id, b.code, b.name, b.district, b.floors_count,
               b.manager_id, u.full_name AS manager_name, u.email AS manager_email
        FROM buildings b
        JOIN users u ON u.user_id = b.manager_id
        WHERE b.building_id IN ({placeholders})
        ORDER BY b.building_id ASC
        """,
        building_ids,
    ).fetchall()

    room_stats = conn.execute(
        f"""
        SELECT building_id,
               COUNT(*) AS total_rooms,
               SUM(CASE WHEN status = 'Occupied' THEN 1 ELSE 0 END) AS occupied_rooms,
               SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) AS vacant_rooms,
               SUM(CASE WHEN status = 'Reserved' THEN 1 ELSE 0 END) AS reserved_rooms,
               SUM(CASE WHEN status = 'Under maintenance' THEN 1 ELSE 0 END) AS maintenance_rooms
        FROM rooms
        WHERE building_id IN ({placeholders})
        GROUP BY building_id
        """,
        building_ids,
    ).fetchall()
    rooms_by_bld = {r["building_id"]: dict(r) for r in room_stats}

    inv_stats = conn.execute(
        f"""
        SELECT building_id,
               COALESCE(SUM(expected_amount_aed), 0) AS expected_rent_aed,
               COALESCE(SUM(paid_amount_aed), 0) AS actual_collections_aed,
               COALESCE(SUM(expected_amount_aed - paid_amount_aed), 0) AS outstanding_aed,
               SUM(CASE WHEN status IN ('Overdue', 'Partial') THEN 1 ELSE 0 END) AS overdue_invoices_count,
               COALESCE(SUM(CASE WHEN status IN ('Overdue', 'Partial') THEN (expected_amount_aed - paid_amount_aed) ELSE 0 END), 0) AS overdue_amount_aed
        FROM rent_invoices
        WHERE building_id IN ({placeholders})
        GROUP BY building_id
        """,
        building_ids,
    ).fetchall()
    inv_by_bld = {r["building_id"]: dict(r) for r in inv_stats}

    exp_stats = conn.execute(
        f"""
        SELECT building_id, COALESCE(SUM(amount_aed), 0) AS expenses_aed
        FROM expenses
        WHERE building_id IN ({placeholders})
        GROUP BY building_id
        """,
        building_ids,
    ).fetchall()
    exp_by_bld = {r["building_id"]: float(r["expenses_aed"]) for r in exp_stats}

    maint_stats = conn.execute(
        f"""
        SELECT building_id,
               SUM(CASE WHEN status != 'Completed' THEN 1 ELSE 0 END) AS open_tickets
        FROM maintenance_requests
        WHERE building_id IN ({placeholders})
        GROUP BY building_id
        """,
        building_ids,
    ).fetchall()
    maint_by_bld = {r["building_id"]: int(r["open_tickets"] or 0) for r in maint_stats}

    building_rows = []
    tot_rooms = tot_occ = tot_vac = tot_res = tot_mnt = 0
    tot_expected = tot_collected = tot_outstanding = tot_overdue_amt = tot_expenses = 0.0
    tot_overdue_cnt = tot_open_tickets = 0

    for b in blds:
        bid = b["building_id"]
        rs = rooms_by_bld.get(bid, {})
        ivs = inv_by_bld.get(bid, {})
        tr = int(rs.get("total_rooms") or 0)
        occ = int(rs.get("occupied_rooms") or 0)
        vac = int(rs.get("vacant_rooms") or 0)
        res = int(rs.get("reserved_rooms") or 0)
        mnt = int(rs.get("maintenance_rooms") or 0)
        occ_pct = round((occ / tr * 100.0), 1) if tr else 0.0

        expected = round(float(ivs.get("expected_rent_aed") or 0.0), 2)
        collected = round(float(ivs.get("actual_collections_aed") or 0.0), 2)
        outstanding = round(float(ivs.get("outstanding_aed") or 0.0), 2)
        overdue_cnt = int(ivs.get("overdue_invoices_count") or 0)
        overdue_amt = round(float(ivs.get("overdue_amount_aed") or 0.0), 2)
        expenses = round(exp_by_bld.get(bid, 0.0), 2)
        profit = round(collected - expenses, 2)
        open_tk = maint_by_bld.get(bid, 0)

        tot_rooms += tr
        tot_occ += occ
        tot_vac += vac
        tot_res += res
        tot_mnt += mnt
        tot_expected += expected
        tot_collected += collected
        tot_outstanding += outstanding
        tot_overdue_cnt += overdue_cnt
        tot_overdue_amt += overdue_amt
        tot_expenses += expenses
        tot_open_tickets += open_tk

        performance_flag = "Healthy"
        if occ_pct < 75.0 or overdue_amt > 200000:
            performance_flag = "Needs Attention"
        elif occ_pct < 82.0:
            performance_flag = "Watch"

        building_rows.append(
            {
                "building_id": bid,
                "code": b["code"],
                "name": b["name"],
                "district": b["district"],
                "floors_count": b["floors_count"],
                "manager_id": b["manager_id"],
                "manager_name": b["manager_name"],
                "manager_email": b["manager_email"],
                "total_rooms": tr,
                "occupied_rooms": occ,
                "vacant_rooms": vac,
                "reserved_rooms": res,
                "maintenance_rooms": mnt,
                "occupancy_pct": occ_pct,
                "expected_rent_aed": expected,
                "actual_collections_aed": collected,
                "outstanding_aed": outstanding,
                "overdue_invoices_count": overdue_cnt,
                "overdue_amount_aed": overdue_amt,
                "expenses_aed": expenses,
                "operating_profit_aed": profit,
                "open_maintenance_tickets": open_tk,
                "performance_flag": performance_flag,
            }
        )

    expiring_30d = conn.execute(
        f"""
        SELECT COUNT(*) AS cnt FROM rental_agreements
        WHERE building_id IN ({placeholders})
          AND status = 'Active'
          AND end_date <= '2027-01-16'
        """,
        building_ids,
    ).fetchone()["cnt"]

    underperforming_count = sum(1 for b in building_rows if b["occupancy_pct"] < 75.0)
    portfolio_occ_pct = round((tot_occ / tot_rooms * 100.0), 1) if tot_rooms else 0.0
    collection_rate_pct = round((tot_collected / tot_expected * 100.0), 1) if tot_expected else 0.0

    return {
        "kpis": {
            "total_buildings": len(building_rows),
            "total_rooms": tot_rooms,
            "occupied_rooms": tot_occ,
            "vacant_rooms": tot_vac,
            "reserved_rooms": tot_res,
            "maintenance_rooms": tot_mnt,
            "portfolio_occupancy_pct": portfolio_occ_pct,
            "expected_monthly_rent_aed": round(tot_expected, 2),
            "actual_collections_aed": round(tot_collected, 2),
            "collection_rate_pct": collection_rate_pct,
            "outstanding_payments_aed": round(tot_outstanding, 2),
            "overdue_invoices_count": tot_overdue_cnt,
            "overdue_amount_aed": round(tot_overdue_amt, 2),
            "monthly_expenses_aed": round(tot_expenses, 2),
            "estimated_operating_profit_aed": round(tot_collected - tot_expenses, 2),
            "open_maintenance_tickets": tot_open_tickets,
        },
        "alerts_summary": {
            "overdue_invoices": tot_overdue_cnt,
            "expiring_agreements_30d": int(expiring_30d),
            "vacant_rooms": tot_vac,
            "unresolved_maintenance": tot_open_tickets,
            "underperforming_buildings": underperforming_count,
        },
        "buildings": building_rows,
    }


@router.get("")
def get_dashboard(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    with get_connection() as conn:
        building_ids = get_accessible_building_ids(conn, user)
        summary = compute_portfolio_summary(conn, building_ids)
    return {"user": user, **summary}
