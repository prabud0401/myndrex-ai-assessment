from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import APIRouter, Depends

from src.auth import get_accessible_building_ids, get_current_user
from src.db import get_connection
from src.models import AskAIRequest
from src.routers.dashboard_router import compute_portfolio_summary

router = APIRouter(prefix="/api/ai", tags=["AI Business Assistant"])


@dataclass(frozen=True)
class FoundryConfig:
    endpoint: str
    api_key: str
    deployment: str
    api_version: str


def get_foundry_config() -> FoundryConfig | None:
    endpoint = (
        os.environ.get("AZURE_AI_FOUNDRY_ENDPOINT")
        or os.environ.get("AZURE_OPENAI_ENDPOINT")
        or ""
    ).strip()
    api_key = (
        os.environ.get("AZURE_AI_FOUNDRY_API_KEY")
        or os.environ.get("AZURE_OPENAI_API_KEY")
        or ""
    ).strip()
    deployment = (
        os.environ.get("AZURE_AI_FOUNDRY_DEPLOYMENT")
        or os.environ.get("AZURE_OPENAI_DEPLOYMENT")
        or ""
    ).strip()
    api_version = (
        os.environ.get("AZURE_AI_FOUNDRY_API_VERSION")
        or os.environ.get("AZURE_OPENAI_API_VERSION")
        or "2024-10-21"
    ).strip()
    if endpoint and api_key and deployment:
        return FoundryConfig(
            endpoint=endpoint.rstrip("/"),
            api_key=api_key,
            deployment=deployment,
            api_version=api_version,
        )
    return None


def _offline_deterministic_answer(question: str, summary: dict[str, Any], user: dict[str, Any]) -> str:
    k = summary["kpis"]
    blds = summary["buildings"]
    q = question.lower()

    lowest_occ = min(blds, key=lambda b: b["occupancy_pct"]) if blds else None
    highest_overdue = max(blds, key=lambda b: b["overdue_amount_aed"]) if blds else None
    top_profit = max(blds, key=lambda b: b["operating_profit_aed"]) if blds else None

    if "overdue" in q or "outstanding" in q or "collect" in q:
        return (
            f"Across your {k['total_buildings']} accessible building(s), total outstanding rent is "
            f"AED {k['outstanding_payments_aed']:,.2f} ({k['overdue_invoices_count']} overdue/partial invoices totaling "
            f"AED {k['overdue_amount_aed']:,.2f}). The highest overdue balance is in {highest_overdue['name']} "
            f"({highest_overdue['building_id']}, Manager: {highest_overdue['manager_name']}) at "
            f"AED {highest_overdue['overdue_amount_aed']:,.2f} across {highest_overdue['overdue_invoices_count']} invoices."
        )
    if "underperform" in q or "vacant" in q or "occupan" in q or "lowest" in q:
        under = [b for b in blds if b["occupancy_pct"] < 75.0]
        names = ", ".join(f"{b['name']} ({b['occupancy_pct']}%)" for b in under) or f"{lowest_occ['name']} ({lowest_occ['occupancy_pct']}%)"
        return (
            f"Portfolio occupancy is {k['portfolio_occupancy_pct']}% ({k['occupied_rooms']:,} occupied / "
            f"{k['vacant_rooms']:,} vacant out of {k['total_rooms']:,} rooms). "
            f"Buildings needing immediate leasing focus (<75% occupancy): {names}."
        )
    if "profit" in q or "expense" in q or "revenue" in q or "financ" in q:
        return (
            f"Monthly expected rent is AED {k['expected_monthly_rent_aed']:,.2f}, actual collections are "
            f"AED {k['actual_collections_aed']:,.2f} ({k['collection_rate_pct']}% collection rate), operating expenses "
            f"are AED {k['monthly_expenses_aed']:,.2f}, yielding an estimated operating profit of "
            f"AED {k['estimated_operating_profit_aed']:,.2f}. Top net earner: {top_profit['name']} "
            f"(AED {top_profit['operating_profit_aed']:,.2f})."
        )
    if "maint" in q or "ticket" in q:
        return (
            f"There are currently {k['open_maintenance_tickets']} unresolved maintenance tickets and "
            f"{k['maintenance_rooms']} rooms marked 'Under maintenance' across your {k['total_buildings']} accessible building(s)."
        )

    return (
        f"Waha Residences Live Snapshot ({user['role']} scope — {k['total_buildings']} buildings, {k['total_rooms']:,} rooms): "
        f"Occupancy {k['portfolio_occupancy_pct']}%, Collections AED {k['actual_collections_aed']:,.2f} vs "
        f"Expected AED {k['expected_monthly_rent_aed']:,.2f}, Outstanding AED {k['outstanding_payments_aed']:,.2f}, "
        f"Expenses AED {k['monthly_expenses_aed']:,.2f}, Est. Operating Profit AED {k['estimated_operating_profit_aed']:,.2f}. "
        f"Priority focus: {lowest_occ['name']} ({lowest_occ['occupancy_pct']}% occ.) and {highest_overdue['name']} "
        f"(AED {highest_overdue['overdue_amount_aed']:,.2f} overdue)."
    )


@router.post("/ask")
def ask_ai_assistant(
    req: AskAIRequest, user: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    """
    RBAC-scoped AI Business Assistant:
    - Computes live SQL portfolio metrics ONLY for buildings the authenticated user can access.
    - Uses Azure AI Foundry (gpt-4.1-mini) when configured, falling back automatically to deterministic analytics offline.
    """
    with get_connection() as conn:
        building_ids = get_accessible_building_ids(conn, user)
        summary = compute_portfolio_summary(conn, building_ids)

    fallback = _offline_deterministic_answer(req.question, summary, user)
    cfg = get_foundry_config()
    if not cfg:
        return {
            "mode": "deterministic_offline",
            "mode_label": "Offline Deterministic Fallback",
            "answer": fallback,
            "scope_buildings": len(building_ids),
            "grounded_kpis": summary["kpis"],
        }

    url = f"{cfg.endpoint}/openai/deployments/{cfg.deployment}/chat/completions?api-version={cfg.api_version}"
    system_prompt = (
        "You are the Waha Residences Property Management ERP Executive AI Assistant in Dubai, UAE. "
        "Answer the user's question concisely using ONLY the live database JSON figures provided below. "
        "NEVER fabricate numbers, building names, or records outside the JSON context. "
        "Format AED amounts clearly and recommend 1-2 concrete operational actions."
    )
    context = {
        "user_role": user["role"],
        "user_name": user["full_name"],
        "kpis": summary["kpis"],
        "alerts_summary": summary["alerts_summary"],
        "buildings": [
            {
                "id": b["building_id"],
                "name": b["name"],
                "manager": b["manager_name"],
                "rooms": b["total_rooms"],
                "occupancy_pct": b["occupancy_pct"],
                "vacant": b["vacant_rooms"],
                "collections_aed": b["actual_collections_aed"],
                "overdue_aed": b["overdue_amount_aed"],
                "overdue_count": b["overdue_invoices_count"],
                "expenses_aed": b["expenses_aed"],
                "profit_aed": b["operating_profit_aed"],
                "open_maintenance": b["open_maintenance_tickets"],
            }
            for b in summary["buildings"]
        ],
    }

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                url,
                headers={"Content-Type": "application/json", "api-key": cfg.api_key},
                json={
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Live DB Context:\n{json.dumps(context)}\n\nQuestion: {req.question}"},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 320,
                },
            )
            resp.raise_for_status()
            answer = resp.json()["choices"][0]["message"]["content"].strip()
        return {
            "mode": "azure_ai_foundry_live",
            "mode_label": f"Azure AI Foundry Live ({cfg.deployment})",
            "answer": answer,
            "scope_buildings": len(building_ids),
            "grounded_kpis": summary["kpis"],
        }
    except Exception:
        return {
            "mode": "deterministic_offline",
            "mode_label": "Offline Deterministic Fallback",
            "answer": fallback,
            "scope_buildings": len(building_ids),
            "grounded_kpis": summary["kpis"],
        }
