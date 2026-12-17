from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.audit_service import record_audit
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
    ops_router,
    reports_router,
    tenants_router,
)
from src.routers.ai_router import get_foundry_config
from src.seed import reseed_clean, seed_if_empty

STATIC_DIR = Path(__file__).resolve().parent / "static"
DIST_DIR = STATIC_DIR / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_telemetry()
    seed_if_empty()
    yield


app = FastAPI(
    title="Waha Residences — Property Management ERP",
    description=(
        "Enterprise Property Management ERP for 9 Dubai residential buildings (5,850 rooms) "
        "with backend-enforced RBAC, live financial analytics, maintenance workflows, audit trail, "
        "and Azure AI Foundry Portfolio Assistant."
    ),
    version="3.0.0",
    lifespan=lifespan,
)

app.include_router(auth_router.router)
app.include_router(dashboard_router.router)
app.include_router(buildings_router.router)
app.include_router(tenants_router.router)
app.include_router(finance_router.router)
app.include_router(maintenance_router.router)
app.include_router(reports_router.router)
app.include_router(ops_router.router)
app.include_router(ai_router.router)

DIST_ASSETS = DIST_DIR / "assets"
if DIST_ASSETS.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_ASSETS)), name="assets")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _index_file() -> Path:
    dist_idx = DIST_DIR / "index.html"
    if dist_idx.exists():
        return dist_idx
    return STATIC_DIR / "index.html"


@app.get("/", include_in_schema=False)
def serve_ui():
    return FileResponse(str(_index_file()))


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
        "version": "3.0.0",
        "total_buildings": int(blds),
        "total_rooms": int(rooms),
        "active_leases": int(active_leases),
        "database_backend": get_database_backend(),
        "ai_mode": "azure_ai_foundry_live" if fcfg else "deterministic_offline",
        "ai_mode_label": (
            "Azure AI Foundry · UAE North" if fcfg else "Offline Analytics Engine"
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


@app.get("/api/ready", tags=["System"])
def readiness_check() -> dict[str, Any]:
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        return {"ready": True, "database_backend": get_database_backend()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc


@app.post("/api/demo/reset", tags=["Admin"])
def reset_portfolio(owner: dict[str, Any] = Depends(require_owner)) -> dict[str, Any]:
    """Owner-only admin endpoint to restore the initial 9-building / 5,850-room dataset."""
    reseed_clean()
    with get_connection() as conn:
        record_audit(
            conn,
            user=owner,
            action="PORTFOLIO_RESET",
            entity_type="Portfolio",
            entity_id="WAHA-ALL",
            building_id=None,
            summary="Restored baseline 9-building / 5,850-room portfolio ledger.",
        )
    return {"status": "reset_complete", "total_buildings": 9, "total_rooms": 5850}
