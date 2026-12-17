from __future__ import annotations

import json
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.agent.engine import evaluate_case, get_execution_mode, get_execution_mode_label
from src.agent.foundry import get_foundry_config
from src.agent.retriever import get_retriever
from src.agent.verifier import CitationVerificationError
from src.azure_services.blob import is_blob_configured, sync_policies_and_audit_snapshot
from src.azure_services.telemetry import init_telemetry, is_app_insights_configured
from src.db import get_connection, get_database_backend
from src.erp.approvals import (
    DuplicateApprovalDecisionError,
    decide_proposal,
    list_proposals,
)
from src.erp.audit import append_audit_event, list_audit_events, utc_now_iso, verify_audit_chain
from src.erp.metrics import compute_dashboard_metrics
from src.models import (
    ApprovalDecisionRequest,
    CreateCaseRequest,
    EvaluateCaseRequest,
)
from src.seed import reseed_clean, seed_if_empty

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _azure_runtime_status() -> dict[str, Any]:
    fcfg = get_foundry_config()
    mode = get_execution_mode()
    return {
        "agent_mode": mode,
        "agent_mode_label": get_execution_mode_label(mode),
        "foundry_deployment": fcfg.deployment if fcfg else None,
        "database_backend": get_database_backend(),
        "region": os.environ.get("AZURE_REGION", "uaenorth" if fcfg else "local"),
        "azure_services": {
            "ai_foundry": fcfg is not None,
            "postgresql": get_database_backend() == "postgresql",
            "blob_storage": is_blob_configured(),
            "app_insights": is_app_insights_configured(),
            "key_vault": bool(os.environ.get("AZURE_KEY_VAULT_NAME", "").strip()),
        },
    }


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_telemetry()
    seed_if_empty()
    get_retriever()
    if is_blob_configured():
        with get_connection() as conn:
            sync_policies_and_audit_snapshot(
                audit_events=list_audit_events(conn, limit=200),
                audit_integrity=verify_audit_chain(conn),
            )
    yield


app = FastAPI(
    title="MYNDREX OpsPilot — Governed AI & UAE ERP Control Plane",
    description=(
        "AI-native UAE ERP vertical slice enforcing verified source citations, "
        "rule-silence safe stops, human approval gates, and a SHA-256 immutable audit ledger."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_ui():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        return {"status": "UI initializing"}
    return FileResponse(str(index_path))


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    vault = get_retriever()
    with get_connection() as conn:
        audit_check = verify_audit_chain(conn)
        cases_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM erp_cases").fetchone()["cnt"]
    runtime = _azure_runtime_status()
    return {
        "status": "ok",
        "service": "myndrex-opspilot-erp",
        "synthetic_data_only": True,
        "policy_documents_indexed": len(vault.documents),
        "policy_clauses_indexed": len(vault.clauses),
        "cases_count": cases_cnt,
        "audit_chain_valid": audit_check["valid"],
        **runtime,
    }


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    with get_connection() as conn:
        metrics = compute_dashboard_metrics(conn)
        audit_check = verify_audit_chain(conn)
    metrics["audit_integrity"] = audit_check
    metrics.update(_azure_runtime_status())
    return metrics


@app.post("/api/azure/sync-blob")
def sync_blob_endpoint() -> dict[str, Any]:
    with get_connection() as conn:
        events = list_audit_events(conn, limit=500)
        integrity = verify_audit_chain(conn)
    return sync_policies_and_audit_snapshot(audit_events=events, audit_integrity=integrity)


@app.get("/api/policies")
def get_policies() -> dict[str, Any]:
    vault = get_retriever()
    return {
        "documents": vault.documents,
        "clauses": [
            {
                "doc_id": c.doc_id,
                "doc_title": c.doc_title,
                "clause_id": c.clause_id,
                "clause_title": c.clause_title,
                "source_file": c.source_file,
                "line_start": c.line_start,
                "line_end": c.line_end,
                "text": c.full_text,
            }
            for c in vault.clauses
        ],
    }


@app.get("/api/erp/snapshot")
def get_erp_snapshot() -> dict[str, Any]:
    with get_connection() as conn:
        vendors = [dict(r) for r in conn.execute("SELECT * FROM vendors ORDER BY vendor_id").fetchall()]
        items = [dict(r) for r in conn.execute("SELECT * FROM inventory_items ORDER BY sku").fetchall()]
        pos = [
            dict(r)
            for r in conn.execute("SELECT * FROM purchase_orders ORDER BY created_at DESC").fetchall()
        ]
        grns = [
            dict(r)
            for r in conn.execute("SELECT * FROM goods_receipts ORDER BY grn_number").fetchall()
        ]
        ledger = [
            dict(r)
            for r in conn.execute("SELECT * FROM ledger_entries ORDER BY posted_at DESC").fetchall()
        ]
    return {
        "vendors": vendors,
        "inventory_items": items,
        "purchase_orders": pos,
        "goods_receipts": grns,
        "ledger_entries": ledger,
    }


def _serialize_case_row(r) -> dict[str, Any]:
    return {
        "case_id": r["case_id"],
        "case_type": r["case_type"],
        "department": r["department"],
        "title": r["title"],
        "submitted_by": r["submitted_by"],
        "amount_aed": r["amount_aed"],
        "vat_aed": r["vat_aed"],
        "total_aed": round(float(r["amount_aed"]) + float(r["vat_aed"]), 2),
        "currency": r["currency"],
        "payload": json.loads(r["payload_json"]),
        "status": r["status"],
        "manual_baseline_seconds": r["manual_baseline_seconds"],
        "processing_ms": r["processing_ms"],
        "errors_caught_count": r["errors_caught_count"],
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


@app.get("/api/cases")
def list_cases(
    status: str | None = Query(default=None),
    department: str | None = Query(default=None),
) -> dict[str, Any]:
    query = "SELECT * FROM erp_cases WHERE 1=1"
    params: list[Any] = []
    if status:
        query += " AND status = ?"
        params.append(status)
    if department:
        query += " AND department = ?"
        params.append(department)
    query += " ORDER BY case_id ASC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return {"cases": [_serialize_case_row(r) for r in rows]}


@app.get("/api/cases/{case_id}")
def get_case_detail(case_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM erp_cases WHERE case_id = ?", (case_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")

        case_obj = _serialize_case_row(row)
        payload = case_obj["payload"]

        linked_erp: dict[str, Any] = {}
        if payload.get("vendor_id"):
            v = conn.execute(
                "SELECT * FROM vendors WHERE vendor_id = ?", (payload["vendor_id"],)
            ).fetchone()
            if v:
                linked_erp["vendor"] = dict(v)
        if payload.get("po_number"):
            p = conn.execute(
                "SELECT * FROM purchase_orders WHERE po_number = ?", (payload["po_number"],)
            ).fetchone()
            if p:
                linked_erp["purchase_order"] = dict(p)
        if payload.get("grn_number"):
            g = conn.execute(
                "SELECT * FROM goods_receipts WHERE grn_number = ?", (payload["grn_number"],)
            ).fetchone()
            if g:
                linked_erp["goods_receipt"] = dict(g)
        if payload.get("sku"):
            it = conn.execute(
                "SELECT * FROM inventory_items WHERE sku = ?", (payload["sku"],)
            ).fetchone()
            if it:
                linked_erp["inventory_item"] = dict(it)

        run_row = conn.execute(
            "SELECT * FROM agent_runs WHERE case_id = ? ORDER BY created_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
        latest_run = None
        if run_row:
            latest_run = {
                "run_id": run_row["run_id"],
                "case_id": run_row["case_id"],
                "requested_by": run_row["requested_by"],
                "requested_role": run_row["requested_role"],
                "mode": run_row["mode"],
                "outcome": run_row["outcome"],
                "proposed_action": run_row["proposed_action"],
                "required_approver_role": run_row["required_approver_role"],
                "summary": run_row["summary"],
                "findings": json.loads(run_row["findings_json"]),
                "citations": json.loads(run_row["citations_json"]),
                "searched_docs": json.loads(run_row["searched_docs_json"]),
                "records_read": json.loads(run_row["records_read_json"]),
                "errors_caught": json.loads(run_row["errors_caught_json"]),
                "rule_gap_reason": run_row["rule_gap_reason"],
                "duration_ms": run_row["duration_ms"],
                "created_at": run_row["created_at"],
            }

        prop_row = conn.execute(
            """
            SELECT * FROM approval_proposals
            WHERE case_id = ? AND status != 'SUPERSEDED'
            ORDER BY created_at DESC LIMIT 1
            """,
            (case_id,),
        ).fetchone()
        latest_proposal = None
        if prop_row:
            latest_proposal = {
                "proposal_id": prop_row["proposal_id"],
                "case_id": prop_row["case_id"],
                "run_id": prop_row["run_id"],
                "proposed_action": prop_row["proposed_action"],
                "required_approver_role": prop_row["required_approver_role"],
                "before_state": json.loads(prop_row["before_state_json"]),
                "after_state": json.loads(prop_row["after_state_json"]),
                "errors_caught": json.loads(prop_row["errors_caught_json"]),
                "citations": json.loads(prop_row["citations_json"]),
                "status": prop_row["status"],
                "idempotency_key": prop_row["idempotency_key"],
                "decided_by": prop_row["decided_by"],
                "decided_role": prop_row["decided_role"],
                "decision_note": prop_row["decision_note"],
                "decided_at": prop_row["decided_at"],
                "created_at": prop_row["created_at"],
            }

        audit_trail = list_audit_events(conn, case_id=case_id, limit=50)

    return {
        "case": case_obj,
        "linked_erp": linked_erp,
        "latest_run": latest_run,
        "latest_proposal": latest_proposal,
        "audit_trail": audit_trail,
    }


@app.post("/api/cases", status_code=201)
def create_custom_case(req: CreateCaseRequest) -> dict[str, Any]:
    now_iso = utc_now_iso()
    with get_connection() as conn:
        cnt = conn.execute("SELECT COUNT(*) AS cnt FROM erp_cases").fetchone()["cnt"]
        case_id = f"CASE-2026-{cnt + 1:03d}-{uuid.uuid4().hex[:3].upper()}"
        conn.execute(
            """
            INSERT INTO erp_cases (
                case_id, case_type, department, title, submitted_by,
                amount_aed, vat_aed, currency, payload_json, status,
                manual_baseline_seconds, processing_ms, errors_caught_count,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, NULL, 0, ?, ?)
            """,
            (
                case_id,
                req.case_type,
                req.department,
                req.title,
                req.submitted_by,
                req.amount_aed,
                req.vat_aed,
                req.currency.upper(),
                json.dumps(req.payload, sort_keys=True),
                req.manual_baseline_seconds,
                now_iso,
                now_iso,
            ),
        )
        append_audit_event(
            conn,
            actor=req.submitted_by,
            actor_role="Operations Submitter",
            event_type="CASE_SUBMITTED",
            case_id=case_id,
            records_read=[],
            citations=[],
            payload={
                "case_type": req.case_type,
                "department": req.department,
                "title": req.title,
                "amount_aed": req.amount_aed,
                "currency": req.currency.upper(),
            },
            timestamp=now_iso,
        )
        created = conn.execute(
            "SELECT * FROM erp_cases WHERE case_id = ?", (case_id,)
        ).fetchone()
    return {"case": _serialize_case_row(created)}


@app.post("/api/cases/evaluate-all")
def evaluate_all_open_cases(req: EvaluateCaseRequest | None = None) -> dict[str, Any]:
    actor = req.actor if req else "Amina Al Zaabi"
    actor_role = req.actor_role if req else "ERP Operations Analyst"
    results = []
    with get_connection() as conn:
        open_rows = conn.execute(
            "SELECT case_id FROM erp_cases WHERE status = 'OPEN' ORDER BY case_id ASC"
        ).fetchall()
        for r in open_rows:
            out = evaluate_case(
                conn,
                case_id=r["case_id"],
                actor=actor,
                actor_role=actor_role,
            )
            results.append(out.model_dump())
    return {"evaluated_count": len(results), "results": results}


@app.post("/api/cases/{case_id}/evaluate")
def run_case_evaluation(
    case_id: str, req: EvaluateCaseRequest | None = None
) -> dict[str, Any]:
    actor = req.actor if req else "Amina Al Zaabi"
    actor_role = req.actor_role if req else "ERP Operations Analyst"
    try:
        with get_connection() as conn:
            result = evaluate_case(
                conn,
                case_id=case_id,
                actor=actor,
                actor_role=actor_role,
            )
        return result.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CitationVerificationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/approvals")
def get_approvals(status: str | None = Query(default=None)) -> dict[str, Any]:
    with get_connection() as conn:
        proposals = list_proposals(conn, status=status)
    return {"proposals": proposals}


@app.post("/api/approvals/{proposal_id}/decide")
def post_approval_decision(
    proposal_id: str, req: ApprovalDecisionRequest
) -> dict[str, Any]:
    try:
        with get_connection() as conn:
            return decide_proposal(conn, proposal_id=proposal_id, req=req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateApprovalDecisionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/audit")
def get_audit_trail(
    case_id: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    with get_connection() as conn:
        events = list_audit_events(conn, case_id=case_id, limit=limit)
        integrity = verify_audit_chain(conn)
    return {"integrity": integrity, "events": events}


@app.get("/api/audit/verify")
def verify_audit_endpoint() -> dict[str, Any]:
    with get_connection() as conn:
        return verify_audit_chain(conn)


@app.post("/api/demo/reset")
def reset_demo_state() -> dict[str, Any]:
    reseed_clean()
    with get_connection() as conn:
        metrics = compute_dashboard_metrics(conn)
    return {"status": "reset_complete", "dashboard": metrics}
