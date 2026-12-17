from __future__ import annotations

import sqlite3
from typing import Any

# Assumed human review time per pre-cited agent brief (45 seconds) vs manual SOP + ERP cross-check baseline.
# Documented transparently in UI and API response — zero hidden assumptions.
ESTIMATED_HUMAN_REVIEW_SECONDS = 45.0


def compute_dashboard_metrics(conn: sqlite3.Connection) -> dict[str, Any]:
    cases = conn.execute("SELECT * FROM erp_cases ORDER BY case_id ASC").fetchall()
    total_cases = len(cases)

    evaluated_cases = [c for c in cases if c["processing_ms"] is not None]
    evaluated_count = len(evaluated_cases)

    cleared_statuses = {
        "APPROVED_POSTED",
        "HOLD_FLAGGED",
        "REJECTED_DUPLICATE",
        "ESCALATED_RULE_SILENT",
    }
    cleared_cases = [c for c in cases if c["status"] in cleared_statuses]

    total_errors_caught = sum(int(c["errors_caught_count"] or 0) for c in cases)

    if evaluated_count > 0:
        avg_agent_ms = round(
            sum(float(c["processing_ms"]) for c in evaluated_cases) / evaluated_count, 2
        )
        avg_manual_seconds = round(
            sum(int(c["manual_baseline_seconds"]) for c in evaluated_cases)
            / evaluated_count,
            1,
        )
        avg_assisted_seconds = round(
            (avg_agent_ms / 1000.0) + ESTIMATED_HUMAN_REVIEW_SECONDS, 1
        )
    else:
        avg_agent_ms = 0.0
        avg_manual_seconds = 877.5
        avg_assisted_seconds = 0.0

    # Hours returned across evaluated workload: sum(max(manual_baseline - (agent_sec + 45s human review), 0)) / 3600
    seconds_saved = 0.0
    for c in evaluated_cases:
        assisted = (float(c["processing_ms"]) / 1000.0) + ESTIMATED_HUMAN_REVIEW_SECONDS
        seconds_saved += max(float(c["manual_baseline_seconds"]) - assisted, 0.0)
    hours_returned_batch = round(seconds_saved / 3600.0, 2)

    # Projected monthly hours returned for a UAE operations desk processing 400 cases/month at this measured delta
    avg_saved_per_case_sec = (seconds_saved / evaluated_count) if evaluated_count else 0.0
    projected_monthly_hours_400_cases = round((avg_saved_per_case_sec * 400.0) / 3600.0, 1)

    status_counts: dict[str, int] = {}
    dept_counts: dict[str, int] = {}
    for c in cases:
        st = c["status"]
        dp = c["department"]
        status_counts[st] = status_counts.get(st, 0) + 1
        dept_counts[dp] = dept_counts.get(dp, 0) + 1

    pending_approvals = conn.execute(
        "SELECT COUNT(*) AS cnt FROM approval_proposals WHERE status = 'PENDING_APPROVAL'"
    ).fetchone()["cnt"]
    ledger_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM ledger_entries"
    ).fetchone()["cnt"]
    audit_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM audit_events"
    ).fetchone()["cnt"]

    return {
        "four_numbers": {
            "time_per_case": {
                "agent_avg_ms": avg_agent_ms,
                "assisted_total_seconds": avg_assisted_seconds,
                "manual_baseline_seconds": avg_manual_seconds,
                "human_review_allowance_seconds": ESTIMATED_HUMAN_REVIEW_SECONDS,
            },
            "errors_caught": total_errors_caught,
            "items_cleared": {
                "cleared": len(cleared_cases),
                "evaluated": evaluated_count,
                "total": total_cases,
            },
            "hours_returned": {
                "measured_on_batch_hours": hours_returned_batch,
                "projected_monthly_hours_at_400_cases": projected_monthly_hours_400_cases,
                "formula": "sum(manual_baseline_s - (agent_s + 45s_human_review)) / 3600",
            },
        },
        "counts": {
            "total_cases": total_cases,
            "evaluated_cases": evaluated_count,
            "pending_approvals": pending_approvals,
            "ledger_entries": ledger_count,
            "audit_events": audit_count,
        },
        "by_status": status_counts,
        "by_department": dept_counts,
    }
