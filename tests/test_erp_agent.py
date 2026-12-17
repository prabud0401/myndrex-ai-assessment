from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.agent.verifier import CitationVerificationError, verify_finding_citations
from src.db import get_connection
from src.main import app
from src.models import Citation, FindingLine
from src.seed import reseed_clean


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_myndrex_erp.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    reseed_clean()
    with TestClient(app) as c:
        yield c


def test_health_and_policy_index(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["synthetic_data_only"] is True
    assert body["policy_documents_indexed"] == 4
    assert body["policy_clauses_indexed"] >= 14
    assert body["cases_count"] == 8
    assert body["audit_chain_valid"] is True


def test_ui_assets_served_offline(client: TestClient):
    assert client.get("/").status_code == 200
    assert "MYNDREX OpsPilot" in client.get("/").text
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_happy_path_vendor_invoice_human_approval_gate(client: TestClient):
    ev = client.post("/api/cases/CASE-2026-001/evaluate")
    assert ev.status_code == 200
    data = ev.json()
    assert data["outcome"] == "PROPOSAL_READY"
    assert data["proposed_action"] == "POST_INVOICE_TO_LEDGER"
    assert data["errors_caught"] == []
    assert len(data["citations"]) >= 6
    prop_id = data["proposal_id"]
    assert prop_id is not None

    # Invariant: ZERO ledger entries before human sign-off
    snap_before = client.get("/api/erp/snapshot").json()
    assert len(snap_before["ledger_entries"]) == 0

    # Human signs off -> atomic General Ledger posting
    dec = client.post(
        f"/api/approvals/{prop_id}/decide",
        json={
            "decision": "APPROVE",
            "decided_by": "Sarah Al Maktoum",
            "decided_role": "Finance Controller",
            "decision_note": "Verified 3-way match and 5% UAE VAT citations.",
        },
    )
    assert dec.status_code == 200
    assert dec.json()["new_case_status"] == "APPROVED_POSTED"
    assert dec.json()["erp_mutation"]["committed"] is True

    snap_after = client.get("/api/erp/snapshot").json()
    assert len(snap_after["ledger_entries"]) == 1
    assert snap_after["ledger_entries"][0]["total_aed"] == 22050.0
    assert snap_after["ledger_entries"][0]["approved_by"] == "Sarah Al Maktoum"


def test_double_submit_returns_409_conflict(client: TestClient):
    prop_id = client.post("/api/cases/CASE-2026-001/evaluate").json()["proposal_id"]
    payload = {
        "decision": "APPROVE",
        "decided_by": "Sarah Al Maktoum",
        "decided_role": "Finance Controller",
        "decision_note": "First approval",
    }
    first = client.post(f"/api/approvals/{prop_id}/decide", json=payload)
    assert first.status_code == 200

    second = client.post(f"/api/approvals/{prop_id}/decide", json=payload)
    assert second.status_code == 409
    assert "double-submit prevented" in second.json()["detail"].lower()

    # Still exactly one ledger entry
    assert len(client.get("/api/erp/snapshot").json()["ledger_entries"]) == 1


def test_human_rejection_commits_zero_erp_writes(client: TestClient):
    prop_id = client.post("/api/cases/CASE-2026-006/evaluate").json()["proposal_id"]
    res = client.post(
        f"/api/approvals/{prop_id}/decide",
        json={
            "decision": "REJECT",
            "decided_by": "Nadia Al Hashimi",
            "decided_role": "HR & Operations Manager",
            "decision_note": "Hold until Q1 travel budget refresh.",
        },
    )
    assert res.status_code == 200
    assert res.json()["new_case_status"] == "REJECTED_BY_APPROVER"
    assert res.json()["erp_mutation"]["committed"] is False
    assert len(client.get("/api/erp/snapshot").json()["ledger_entries"]) == 0


def test_po_price_variance_over_2_percent_caught(client: TestClient):
    res = client.post("/api/cases/CASE-2026-002/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["outcome"] == "PROPOSAL_READY"
    assert data["proposed_action"] == "PLACE_DISCREPANCY_HOLD"
    assert len(data["errors_caught"]) == 1
    assert "+8.16%" in data["errors_caught"][0]
    cited_ids = {c["clause_id"] for c in data["citations"]}
    assert "PROC-SOP-01 §2.2" in cited_ids


def test_trn_mismatch_and_vat_overcharge_both_caught(client: TestClient):
    res = client.post("/api/cases/CASE-2026-003/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["proposed_action"] == "PLACE_DISCREPANCY_HOLD"
    assert len(data["errors_caught"]) == 2
    joined = " ".join(data["errors_caught"]).lower()
    assert "trn" in joined
    assert "vat" in joined
    cited_ids = {c["clause_id"] for c in data["citations"]}
    assert "FIN-VAT-02 §1.1" in cited_ids
    assert "FIN-VAT-02 §1.2" in cited_ids


def test_duplicate_supplier_invoice_caught(client: TestClient):
    res = client.post("/api/cases/CASE-2026-004/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["proposed_action"] == "REJECT_DUPLICATE_INVOICE"
    assert len(data["errors_caught"]) == 1
    assert "duplicate" in data["errors_caught"][0].lower()
    cited_ids = {c["clause_id"] for c in data["citations"]}
    assert "FIN-VAT-02 §2.1" in cited_ids


def test_rule_silent_procurement_stops_with_zero_proposals_or_writes(client: TestClient):
    res = client.post("/api/cases/CASE-2026-005/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["outcome"] == "ESCALATED_RULE_SILENT"
    assert data["proposed_action"] is None
    assert data["proposal_id"] is None
    assert data["required_approver_role"] == "CFO / Legal Counsel"
    assert len(data["searched_docs"]) == 4
    assert data["rule_gap_reason"] is not None

    case_detail = client.get("/api/cases/CASE-2026-005").json()
    assert case_detail["case"]["status"] == "ESCALATED_RULE_SILENT"
    assert case_detail["latest_proposal"] is None
    assert len(client.get("/api/erp/snapshot").json()["ledger_entries"]) == 0


def test_rule_silent_hr_stops_safely(client: TestClient):
    res = client.post("/api/cases/CASE-2026-008/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["outcome"] == "ESCALATED_RULE_SILENT"
    assert data["proposed_action"] is None
    assert data["proposal_id"] is None
    assert data["required_approver_role"] == "HR Director"


def test_inventory_reorder_creates_po_only_after_human_approval(client: TestClient):
    before_pos = len(client.get("/api/erp/snapshot").json()["purchase_orders"])
    ev = client.post("/api/cases/CASE-2026-007/evaluate").json()
    assert ev["proposed_action"] == "CREATE_REORDER_PO"
    assert ev["after_state"]["draft_po"]["ordered_qty"] == 30
    assert len(client.get("/api/erp/snapshot").json()["purchase_orders"]) == before_pos

    dec = client.post(
        f"/api/approvals/{ev['proposal_id']}/decide",
        json={
            "decision": "APPROVE",
            "decided_by": "Rashid Al Ketbi",
            "decided_role": "Procurement Manager",
            "decision_note": "Approved replenishment PO for SKU-HSP-205.",
        },
    )
    assert dec.status_code == 200
    assert len(client.get("/api/erp/snapshot").json()["purchase_orders"]) == before_pos + 1


def test_citation_verifier_rejects_hallucinated_quote():
    fake = FindingLine(
        check_name="Adversarial Hallucination Check",
        status="PASS",
        statement="Claiming a 20% tolerance that does not exist in company policy.",
        erp_evidence="test",
        citations=[
            Citation(
                doc_id="PROC-SOP-01",
                clause_id="PROC-SOP-01 §2.2",
                clause_title="Unit Price Variance Tolerance (2.0% Cap)",
                source_file="data/policies/PROC-SOP-01.md",
                line_start=10,
                line_end=11,
                quote="Invoices up to 20% over Purchase Order price are auto-approved without sign-off.",
            )
        ],
    )
    with pytest.raises(CitationVerificationError):
        verify_finding_citations([fake])


def test_citation_verifier_rejects_out_of_bounds_line_span():
    bad_span = FindingLine(
        check_name="Invalid Span Check",
        status="PASS",
        statement="Bad line span.",
        erp_evidence="test",
        citations=[
            Citation(
                doc_id="FIN-VAT-02",
                clause_id="FIN-VAT-02 §1.2",
                clause_title="Standard 5.0% UAE VAT Calculation Check",
                source_file="data/policies/FIN-VAT-02.md",
                line_start=999,
                line_end=1001,
                quote="Standard-rated UAE domestic supplies must apply 5.0% VAT.",
            )
        ],
    )
    with pytest.raises(CitationVerificationError):
        verify_finding_citations([bad_span])


def test_audit_events_table_is_immutable_at_database_layer(client: TestClient):
    client.post("/api/cases/CASE-2026-001/evaluate")
    assert client.get("/api/audit/verify").json()["valid"] is True

    with get_connection() as conn:
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute("UPDATE audit_events SET actor = 'TAMPERED' WHERE seq = 1")
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute("DELETE FROM audit_events WHERE seq = 1")


def test_batch_evaluation_dashboard_four_numbers_and_reset(client: TestClient):
    batch = client.post("/api/cases/evaluate-all")
    assert batch.status_code == 200
    assert batch.json()["evaluated_count"] == 8

    dash = client.get("/api/dashboard").json()
    fn = dash["four_numbers"]
    assert fn["errors_caught"] == 4
    assert fn["items_cleared"]["evaluated"] == 8
    assert fn["hours_returned"]["measured_on_batch_hours"] > 0
    assert dash["audit_integrity"]["valid"] is True

    # Reset cleanly restores 8 OPEN cases and valid genesis audit chain
    rst = client.post("/api/demo/reset")
    assert rst.status_code == 200
    assert client.get("/api/dashboard").json()["counts"]["evaluated_cases"] == 0
    assert client.get("/api/audit/verify").json()["valid"] is True


def test_custom_case_submission_and_evaluation(client: TestClient):
    created = client.post(
        "/api/cases",
        json={
            "case_type": "HR_POLICY_REQUEST",
            "department": "HR & Operations",
            "title": "Omar Al Suwaidi — Ergonomic Monitor Claim (AED 950)",
            "submitted_by": "Omar Al Suwaidi",
            "amount_aed": 950.0,
            "vat_aed": 0.0,
            "currency": "AED",
            "payload": {
                "employee_id": "EMP-DXB-115",
                "employee_name": "Omar Al Suwaidi",
                "request_category": "ERGONOMIC_EQUIPMENT",
                "tenure_months": 14,
                "claimed_amount_aed": 950.0,
                "receipt_attached": True,
                "manager_endorsed": True,
            },
        },
    )
    assert created.status_code == 201
    case_id = created.json()["case"]["case_id"]
    ev = client.post(f"/api/cases/{case_id}/evaluate").json()
    assert ev["outcome"] == "PROPOSAL_READY"
    assert ev["proposed_action"] == "APPROVE_HR_REIMBURSEMENT"
    assert ev["errors_caught"] == []


def test_foundry_automatic_offline_fallback_on_unreachable_endpoint(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("AZURE_AI_FOUNDRY_ENDPOINT", "http://127.0.0.1:1")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("AZURE_AI_FOUNDRY_DEPLOYMENT", "gpt-4o-mini")

    health = client.get("/api/health").json()
    assert health["agent_mode"] == "azure_ai_foundry_live"
    assert health["agent_mode_label"] == "Azure AI Foundry Live"

    # When Foundry endpoint is unreachable, engine automatically falls back to deterministic_offline
    # while still verifying all disk citations and creating the approval proposal cleanly.
    ev = client.post("/api/cases/CASE-2026-001/evaluate")
    assert ev.status_code == 200
    body = ev.json()
    assert body["mode"] == "deterministic_offline"
    assert body["outcome"] == "PROPOSAL_READY"
    assert len(body["citations"]) >= 6
