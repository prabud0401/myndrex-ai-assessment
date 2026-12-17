from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.auth import require_owner
from src.azure_services.telemetry import init_telemetry, is_app_insights_configured
from src.db import get_connection, get_database_backend
from src.routers import (
    ai_router,
    auth_router,
    buildings_router,
    dashboard_router,
    finance_router,
    maintenance_router,
    reports_router,
    tenants_router,
)
from src.routers.ai_router import get_foundry_config
from src.seed import reseed_clean, seed_if_empty

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_telemetry()
    seed_if_empty()
    yield


app = FastAPI(
    title="Waha Residences — Property Management ERP",
    description=(
        "Enterprise Property Management ERP for 9 residential buildings (~5,850 rooms) "
        "with backend-enforced RBAC, real-time financials, maintenance workflows, and Azure AI Foundry assistant."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router.router)
app.include_router(dashboard_router.router)
app.include_router(buildings_router.router)
app.include_router(tenants_router.router)
app.include_router(finance_router.router)
app.include_router(maintenance_router.router)
app.include_router(reports_router.router)
app.include_router(ai_router.router)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_ui():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health", tags=["System"])
def health_check() -> dict[str, Any]:
    with get_connection() as conn:
        blds = conn.execute("SELECT COUNT(*) AS cnt FROM buildings").fetchone()["cnt"]
        rooms = conn.execute("SELECT COUNT(*) AS cnt FROM rooms").fetchone()["cnt"]
        active_leases = conn.execute(
            "SELECT COUNT(*) AS cnt FROM rental_agreements WHERE status = 'Active'"
        ).fetchone()["cnt"]

    fcfg = get_foundry_config()
    return {
        "status": "ok",
        "service": "waha-residences-erp",
        "synthetic_data_only": True,
        "total_buildings": int(blds),
        "total_rooms": int(rooms),
        "active_leases": int(active_leases),
        "database_backend": get_database_backend(),
        "ai_mode": "azure_ai_foundry_live" if fcfg else "deterministic_offline",
        "ai_mode_label": (
            f"Azure AI Foundry Live ({fcfg.deployment})"
            if fcfg
            else "Offline Deterministic Fallback"
        ),
        "region": os.environ.get("AZURE_REGION", "uaenorth" if fcfg else "local"),
        "azure_services": {
            "ai_foundry": fcfg is not None,
            "postgresql": get_database_backend() == "postgresql",
            "key_vault": bool(os.environ.get("AZURE_KEY_VAULT_NAME", "").strip()),
            "app_insights": is_app_insights_configured(),
            "blob_storage": bool(
                os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "").strip()
                or os.environ.get("AZURE_STORAGE_ACCOUNT_URL", "").strip()
            ),
        },
    }


@app.post("/api/demo/reset", tags=["System"])
def reset_demo_portfolio(_: dict[str, Any] = Depends(require_owner)) -> dict[str, Any]:
    """Owner-only clean reset back to the initial 9-building / 5,850-room synthetic dataset."""
    reseed_clean()
    return {"status": "reset_complete", "total_buildings": 9, "total_rooms": 5850}
