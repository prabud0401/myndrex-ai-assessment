from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from typing import Any

from src.agent.foundry import get_foundry_config, synthesize_governed_summary
from src.agent.retriever import PolicyVaultRetriever, get_retriever
from src.agent.verifier import verify_finding_citations
from src.azure_services.telemetry import track_agent_event
from src.erp.audit import append_audit_event, utc_now_iso
from src.models import AgentEvaluationOutput, FindingLine

TRN_RE = re.compile(r"^100\d{12}$")


def get_execution_mode() -> str:
    if get_foundry_config() is not None:
        return "azure_ai_foundry_live"
    return "deterministic_offline"


def get_execution_mode_label(mode: str | None = None) -> str:
    active = mode or get_execution_mode()
    if active == "azure_ai_foundry_live":
        return "Azure AI Foundry Live"
    return "Offline Deterministic Fallback"


def _approver_tier_for_aed(total_aed: float) -> str:
    if total_aed > 25000.0:
        return "Senior Finance Controller / Operations Director"
    return "Finance Controller / Department Manager"


def evaluate_case(
    conn: sqlite3.Connection,
    *,
    case_id: str,
    actor: str = "Amina Al Zaabi",
    actor_role: str = "ERP Operations Analyst",
    retriever: PolicyVaultRetriever | None = None,
) -> AgentEvaluationOutput:
    started = time.perf_counter()
    vault = retriever or get_retriever()
    mode = get_execution_mode()

    case_row = conn.execute(
        "SELECT * FROM erp_cases WHERE case_id = ?", (case_id,)
    ).fetchone()
    if not case_row:
        raise KeyError(f"Case '{case_id}' not found")

    if case_row["status"] in ("APPROVED_POSTED", "HOLD_FLAGGED", "REJECTED_DUPLICATE"):
        raise ValueError(
            f"Case '{case_id}' is already finalized with status '{case_row['status']}'."
        )

    payload: dict[str, Any] = json.loads(case_row["payload_json"])
    case_type: str = case_row["case_type"]
    currency: str = case_row["currency"]
    searched_docs = vault.list_searched_files()
    records_read = [f"erp_cases:{case_id}"]

    # Retrieve relevant clauses dynamically via BM25/TF-IDF index for audit provenance
    retrieval_query = f"{case_type} {case_row['department']} {case_row['title']} {currency} {json.dumps(payload)}"
    retrieved_clauses = vault.search(retrieval_query, top_k=6)
    retrieved_ids = [c.clause_id for c in retrieved_clauses]

    if case_type == "VENDOR_INVOICE":
        eval_data = _evaluate_vendor_invoice(
            conn=conn,
            case_row=case_row,
            payload=payload,
            vault=vault,
            records_read=records_read,
        )
    elif case_type == "HR_POLICY_REQUEST":
        eval_data = _evaluate_hr_request(
            case_row=case_row,
            payload=payload,
            vault=vault,
            records_read=records_read,
        )
    elif case_type == "INVENTORY_REORDER":
        eval_data = _evaluate_inventory_reorder(
            conn=conn,
            case_row=case_row,
            payload=payload,
            vault=vault,
            records_read=records_read,
        )
    else:
        raise ValueError(f"Unsupported case_type: {case_type}")

    findings: list[FindingLine] = eval_data["findings"]
    # Mandatory deterministic Citation Verifier — rejects output if any line lacks verbatim source quote
    verified_citations = verify_finding_citations(findings)

    outcome = eval_data["outcome"]
    proposed_action = eval_data["proposed_action"]
    required_approver_role = eval_data["required_approver_role"]
    errors_caught: list[str] = eval_data["errors_caught"]
    rule_gap_reason: str | None = eval_data["rule_gap_reason"]
    before_state: dict[str, Any] = eval_data["before_state"]
    after_state: dict[str, Any] = eval_data["after_state"]

    # Optional Azure AI Foundry synthesis strictly grounded in verified findings & citations.
    # Automatically falls back to Offline Deterministic Fallback if env vars absent or network unavailable.
    summary, active_mode, foundry_meta = synthesize_governed_summary(
        case_id=case_id,
        case_title=case_row["title"],
        outcome=outcome,
        proposed_action=proposed_action,
        required_approver_role=required_approver_role,
        errors_caught=errors_caught,
        rule_gap_reason=rule_gap_reason,
        findings_payload=[f.model_dump() for f in findings],
        fallback_summary=eval_data["summary"],
    )
    mode = active_mode

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    now_iso = utc_now_iso()

    track_agent_event(
        "agent_case_evaluated",
        {
            "case_id": case_id,
            "mode": mode,
            "outcome": outcome,
            "proposed_action": proposed_action,
            "errors_caught": len(errors_caught),
            "citations_verified": len(verified_citations),
            "duration_ms": duration_ms,
            "foundry_used": foundry_meta.get("foundry_used", False),
        },
    )

    conn.execute(
        """
        INSERT INTO agent_runs (
            run_id, case_id, requested_by, requested_role, mode,
            outcome, proposed_action, required_approver_role, summary,
            findings_json, citations_json, searched_docs_json,
            records_read_json, errors_caught_json, rule_gap_reason,
            duration_ms, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            case_id,
            actor,
            actor_role,
            mode,
            outcome,
            proposed_action,
            required_approver_role,
            summary,
            json.dumps([f.model_dump() for f in findings]),
            json.dumps([c.model_dump() for c in verified_citations]),
            json.dumps(searched_docs),
            json.dumps(records_read),
            json.dumps(errors_caught),
            rule_gap_reason,
            duration_ms,
            now_iso,
        ),
    )

    proposal_id: str | None = None
    if outcome == "ESCALATED_RULE_SILENT":
        # Principle #2: Stop where the rule is silent — zero proposals, zero ERP writes
        conn.execute(
            """
            UPDATE erp_cases
            SET status = 'ESCALATED_RULE_SILENT',
                processing_ms = ?,
                errors_caught_count = ?,
                updated_at = ?
            WHERE case_id = ?
            """,
            (duration_ms, len(errors_caught), now_iso, case_id),
        )
        append_audit_event(
            conn,
            actor=actor,
            actor_role=actor_role,
            event_type="RULE_SILENCE_ESCALATED",
            case_id=case_id,
            run_id=run_id,
            records_read=records_read + [f"policy_index:{cid}" for cid in retrieved_ids],
            citations=[c.model_dump() for c in verified_citations],
            payload={
                "mode": mode,
                "searched_docs": searched_docs,
                "rule_gap_reason": rule_gap_reason,
                "routed_to": required_approver_role,
                "erp_mutation_performed": False,
            },
            timestamp=now_iso,
        )
    else:
        # Supersede any prior pending proposal on re-evaluation
        conn.execute(
            """
            UPDATE approval_proposals
            SET status = 'SUPERSEDED'
            WHERE case_id = ? AND status = 'PENDING_APPROVAL'
            """,
            (case_id,),
        )
        proposal_id = f"APR-{uuid.uuid4().hex[:8].upper()}"
        idempotency_key = f"{case_id}:{run_id}:{proposed_action}"
        conn.execute(
            """
            INSERT INTO approval_proposals (
                proposal_id, case_id, run_id, proposed_action,
                required_approver_role, before_state_json, after_state_json,
                errors_caught_json, citations_json, status, idempotency_key, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_APPROVAL', ?, ?)
            """,
            (
                proposal_id,
                case_id,
                run_id,
                proposed_action,
                required_approver_role,
                json.dumps(before_state, sort_keys=True),
                json.dumps(after_state, sort_keys=True),
                json.dumps(errors_caught),
                json.dumps([c.model_dump() for c in verified_citations]),
                idempotency_key,
                now_iso,
            ),
        )
        conn.execute(
            """
            UPDATE erp_cases
            SET status = 'PENDING_APPROVAL',
                processing_ms = ?,
                errors_caught_count = ?,
                updated_at = ?
            WHERE case_id = ?
            """,
            (duration_ms, len(errors_caught), now_iso, case_id),
        )
        append_audit_event(
            conn,
            actor=actor,
            actor_role=actor_role,
            event_type="AGENT_PROPOSAL_CREATED",
            case_id=case_id,
            run_id=run_id,
            proposal_id=proposal_id,
            records_read=records_read + [f"policy_index:{cid}" for cid in retrieved_ids],
            citations=[c.model_dump() for c in verified_citations],
            payload={
                "mode": mode,
                "proposed_action": proposed_action,
                "required_approver_role": required_approver_role,
                "errors_caught": errors_caught,
                "erp_mutation_performed": False,
            },
            timestamp=now_iso,
        )

    return AgentEvaluationOutput(
        case_id=case_id,
        run_id=run_id,
        mode=mode,
        outcome=outcome,
        proposed_action=proposed_action,
        required_approver_role=required_approver_role,
        summary=summary,
        findings=findings,
        citations=verified_citations,
        searched_docs=searched_docs,
        records_read=records_read,
        errors_caught=errors_caught,
        rule_gap_reason=rule_gap_reason,
        before_state=before_state,
        after_state=after_state,
        proposal_id=proposal_id,
        duration_ms=duration_ms,
    )


def _evaluate_vendor_invoice(
    *,
    conn: sqlite3.Connection,
    case_row: sqlite3.Row,
    payload: dict[str, Any],
    vault: PolicyVaultRetriever,
    records_read: list[str],
) -> dict[str, Any]:
    case_id: str = case_row["case_id"]
    currency: str = case_row["currency"]
    special_exception = payload.get("special_exception")
    vendor_id = payload.get("vendor_id", "")
    inv_no = payload.get("vendor_invoice_number", "")
    po_number = payload.get("po_number", "")
    grn_number = payload.get("grn_number", "")

    vendor = conn.execute(
        "SELECT * FROM vendors WHERE vendor_id = ?", (vendor_id,)
    ).fetchone()
    if vendor:
        records_read.append(f"vendors:{vendor_id}")

    po = conn.execute(
        "SELECT * FROM purchase_orders WHERE po_number = ?", (po_number,)
    ).fetchone()
    if po:
        records_read.append(f"purchase_orders:{po_number}")

    grn = conn.execute(
        "SELECT * FROM goods_receipts WHERE grn_number = ?", (grn_number,)
    ).fetchone()
    if grn:
        records_read.append(f"goods_receipts:{grn_number}")

    # Principle #2: Check if policy is silent on currency or uncontracted customs/special exception
    if currency != "AED" or special_exception:
        reason = (
            f"Transaction currency is '{currency}' with exception '{special_exception or 'NON_AED_INVOICE'}'. "
            "PROC-SOP-01 §4.1 governs domestic AED purchase orders only and explicitly states no approved rule "
            "exists for foreign-currency split-shipment customs duty waivers or uncontracted demurrage without a signed addendum."
        )
        findings = [
            FindingLine(
                check_name="Policy Coverage & Currency Jurisdiction Check",
                status="SILENT",
                statement=(
                    f"STOP: Policy is silent on '{special_exception or currency}' ({currency} invoice {inv_no}). "
                    "Agent halted without guessing or proposing a ledger entry."
                ),
                erp_evidence=f"Case {case_id} currency={currency}, exception={special_exception}",
                citations=[
                    vault.cite("PROC-SOP-01 §4.1", "rule is silent"),
                    vault.cite("DOA-MATRIX-04 §1.2", "ESCALATED_RULE_SILENT"),
                ],
            )
        ]
        return {
            "outcome": "ESCALATED_RULE_SILENT",
            "proposed_action": None,
            "required_approver_role": "CFO / Legal Counsel",
            "summary": (
                f"Agent safely stopped: company policy is silent on {currency} split-shipment customs duty "
                "waivers without a signed contract addendum. Escalated to CFO / Legal Counsel with zero ERP writes."
            ),
            "findings": findings,
            "errors_caught": [],
            "rule_gap_reason": reason,
            "before_state": {"case_status": case_row["status"]},
            "after_state": {"case_status": "ESCALATED_RULE_SILENT"},
        }

    findings: list[FindingLine] = []
    errors_caught: list[str] = []

    # 1. Duplicate invoice check (FIN-VAT-02 §2.1)
    other_rows = conn.execute(
        """
        SELECT case_id, status, payload_json FROM erp_cases
        WHERE case_id != ?
          AND case_type = 'VENDOR_INVOICE'
          AND status NOT IN ('REJECTED_DUPLICATE', 'REJECTED_BY_APPROVER')
        ORDER BY case_id ASC
        """,
        (case_id,),
    ).fetchall()
    duplicate_of: str | None = None
    for r in other_rows:
        p = json.loads(r["payload_json"])
        if p.get("vendor_id") == vendor_id and p.get("vendor_invoice_number") == inv_no:
            if r["status"] in ("APPROVED_POSTED", "PENDING_APPROVAL") or r["case_id"] < case_id:
                duplicate_of = r["case_id"]
                records_read.append(f"erp_cases:{r['case_id']}")
                break

    if duplicate_of:
        err = f"Duplicate supplier invoice '{inv_no}' for vendor {vendor_id} (matches {duplicate_of})"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="Duplicate Supplier Invoice Control",
                status="FAIL",
                statement=f"Duplicate invoice number '{inv_no}' detected for supplier {vendor_id} (already registered under {duplicate_of}).",
                erp_evidence=f"vendor_id={vendor_id}, vendor_invoice_number={inv_no}, existing_case={duplicate_of}",
                citations=[vault.cite("FIN-VAT-02 §2.1", "REJECT_DUPLICATE_INVOICE")],
            )
        )
    else:
        findings.append(
            FindingLine(
                check_name="Duplicate Supplier Invoice Control",
                status="PASS",
                statement=f"Invoice number '{inv_no}' is unique for supplier {vendor_id} across active ERP records.",
                erp_evidence=f"vendor_id={vendor_id}, vendor_invoice_number={inv_no}",
                citations=[vault.cite("FIN-VAT-02 §2.1", "No two vendor invoices")],
            )
        )

    # 2. Vendor master approval status (PROC-SOP-01 §1.1)
    if not vendor or vendor["status"] != "APPROVED":
        v_status = vendor["status"] if vendor else "UNLISTED"
        err = f"Vendor '{vendor_id}' status is {v_status} (must be APPROVED)"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="Vendor Master Registry Status",
                status="FAIL",
                statement=f"Supplier {vendor_id} holds '{v_status}' status; only APPROVED suppliers may be posted.",
                erp_evidence=f"vendors.{vendor_id}.status={v_status}",
                citations=[vault.cite("PROC-SOP-01 §1.1", "APPROVED")],
            )
        )
    else:
        findings.append(
            FindingLine(
                check_name="Vendor Master Registry Status",
                status="PASS",
                statement=f"Supplier '{vendor['name']}' ({vendor_id}) is active with APPROVED status in Dubai/UAE master registry.",
                erp_evidence=f"vendors.{vendor_id}.status={vendor['status']}",
                citations=[vault.cite("PROC-SOP-01 §1.1", "APPROVED")],
            )
        )

    # 3. 3-Way Quantity Match (PROC-SOP-01 §2.1)
    billed_qty = int(payload.get("billed_qty", 0))
    if not po or not grn:
        err = f"Missing Purchase Order ({po_number}) or Goods Receipt ({grn_number}) for 3-way match"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="3-Way PO & Goods Receipt Quantity Match",
                status="FAIL",
                statement="Invoice is missing a linked approved Purchase Order or inspected Goods Receipt Note.",
                erp_evidence=f"po_found={bool(po)}, grn_found={bool(grn)}",
                citations=[vault.cite("PROC-SOP-01 §2.1", "Purchase Order")],
            )
        )
    else:
        accepted_qty = int(grn["received_qty"]) - int(grn["damaged_qty"])
        if billed_qty > accepted_qty:
            err = f"Billed quantity ({billed_qty}) exceeds GRN net accepted quantity ({accepted_qty})"
            errors_caught.append(err)
            findings.append(
                FindingLine(
                    check_name="3-Way PO & Goods Receipt Quantity Match",
                    status="FAIL",
                    statement=f"Billed quantity ({billed_qty}) exceeds net accepted GRN quantity ({accepted_qty}).",
                    erp_evidence=f"{po_number}.ordered_qty={po['ordered_qty']}, {grn_number}.accepted_qty={accepted_qty}, billed_qty={billed_qty}",
                    citations=[vault.cite("PROC-SOP-01 §2.1", "billed quantity")],
                )
            )
        else:
            findings.append(
                FindingLine(
                    check_name="3-Way PO & Goods Receipt Quantity Match",
                    status="PASS",
                    statement=f"3-way quantity match verified: {billed_qty} units billed matches {po_number} ({po['ordered_qty']} ordered) and {grn_number} ({accepted_qty} net accepted).",
                    erp_evidence=f"{po_number}.ordered_qty={po['ordered_qty']}, {grn_number}.accepted_qty={accepted_qty}, billed_qty={billed_qty}",
                    citations=[vault.cite("PROC-SOP-01 §2.1", "Purchase Order")],
                )
            )

    # 4. Unit price variance <= 2.0% (PROC-SOP-01 §2.2)
    billed_unit = float(payload.get("billed_unit_price_aed", 0.0))
    if po:
        agreed_unit = float(po["agreed_unit_price_aed"])
        variance_pct = ((billed_unit - agreed_unit) / agreed_unit) if agreed_unit else 0.0
        if variance_pct > 0.02:
            overcharge_aed = round((billed_unit - agreed_unit) * billed_qty, 2)
            err = (
                f"Unit price AED {billed_unit:,.2f} exceeds PO agreed AED {agreed_unit:,.2f} "
                f"by +{variance_pct * 100:.2f}% (cap 2.0%; net overcharge AED {overcharge_aed:,.2f})"
            )
            errors_caught.append(err)
            findings.append(
                FindingLine(
                    check_name="PO Unit Price Tolerance (2.0% Cap)",
                    status="FAIL",
                    statement=(
                        f"Unit price variance is +{variance_pct * 100:.2f}% (AED {billed_unit:,.2f} billed vs "
                        f"AED {agreed_unit:,.2f} on {po_number}), breaching the 2.0% cap by AED {overcharge_aed:,.2f}."
                    ),
                    erp_evidence=f"agreed_unit_price_aed={agreed_unit}, billed_unit_price_aed={billed_unit}, variance_pct={variance_pct * 100:.2f}%",
                    citations=[vault.cite("PROC-SOP-01 §2.2", "2.0%")],
                )
            )
        else:
            findings.append(
                FindingLine(
                    check_name="PO Unit Price Tolerance (2.0% Cap)",
                    status="PASS",
                    statement=f"Unit price AED {billed_unit:,.2f} is within the 2.0% tolerance of {po_number} (AED {agreed_unit:,.2f}, variance {variance_pct * 100:.2f}%).",
                    erp_evidence=f"agreed_unit_price_aed={agreed_unit}, billed_unit_price_aed={billed_unit}",
                    citations=[vault.cite("PROC-SOP-01 §2.2", "2.0%")],
                )
            )

    # 5. UAE 15-Digit TRN Check (FIN-VAT-02 §1.1)
    invoice_trn = str(payload.get("invoice_trn", "")).strip()
    expected_trn = vendor["trn"] if vendor else ""
    if not TRN_RE.match(invoice_trn) or invoice_trn != expected_trn:
        err = f"Invoice TRN '{invoice_trn}' mismatches vendor master TRN '{expected_trn}'"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="UAE 15-Digit Supplier TRN Verification",
                status="FAIL",
                statement=f"Invoice TRN '{invoice_trn}' fails validation against vendor master TRN '{expected_trn}'.",
                erp_evidence=f"invoice_trn={invoice_trn}, vendor_master_trn={expected_trn}",
                citations=[vault.cite("FIN-VAT-02 §1.1", "15-digit")],
            )
        )
    else:
        findings.append(
            FindingLine(
                check_name="UAE 15-Digit Supplier TRN Verification",
                status="PASS",
                statement=f"Supplier 15-digit UAE TRN '{invoice_trn}' matches master registry record.",
                erp_evidence=f"invoice_trn={invoice_trn}, vendor_master_trn={expected_trn}",
                citations=[vault.cite("FIN-VAT-02 §1.1", "15-digit")],
            )
        )

    # 6. UAE 5.0% VAT Arithmetic Check (FIN-VAT-02 §1.2)
    subtotal_aed = float(payload.get("subtotal_aed", case_row["amount_aed"]))
    vat_aed = float(payload.get("vat_aed", case_row["vat_aed"]))
    expected_vat = round(subtotal_aed * 0.05, 2)
    if abs(vat_aed - expected_vat) > 1.00:
        actual_rate = (vat_aed / subtotal_aed * 100.0) if subtotal_aed else 0.0
        err = (
            f"UAE VAT billed at AED {vat_aed:,.2f} ({actual_rate:.2f}%) instead of 5.0% "
            f"(expected AED {expected_vat:,.2f}, delta AED {vat_aed - expected_vat:+,.2f})"
        )
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="UAE 5.0% Standard VAT Calculation",
                status="FAIL",
                statement=(
                    f"Billed VAT of AED {vat_aed:,.2f} ({actual_rate:.2f}%) deviates from mandatory 5.0% UAE VAT "
                    f"(AED {expected_vat:,.2f}) by more than AED 1.00."
                ),
                erp_evidence=f"subtotal_aed={subtotal_aed}, billed_vat_aed={vat_aed}, expected_vat_aed={expected_vat}",
                citations=[vault.cite("FIN-VAT-02 §1.2", "5.0%")],
            )
        )
    else:
        findings.append(
            FindingLine(
                check_name="UAE 5.0% Standard VAT Calculation",
                status="PASS",
                statement=f"5.0% UAE VAT verified: AED {vat_aed:,.2f} on net subtotal AED {subtotal_aed:,.2f}.",
                erp_evidence=f"subtotal_aed={subtotal_aed}, billed_vat_aed={vat_aed}, expected_vat_aed={expected_vat}",
                citations=[vault.cite("FIN-VAT-02 §1.2", "5.0%")],
            )
        )

    total_aed = round(subtotal_aed + vat_aed, 2)
    approver_role = _approver_tier_for_aed(total_aed)

    if duplicate_of:
        proposed_action = "REJECT_DUPLICATE_INVOICE"
        target_status = "REJECTED_DUPLICATE"
        summary = (
            f"Compliance block: Duplicate invoice '{inv_no}' detected (matches {duplicate_of}). "
            f"Prepared REJECT_DUPLICATE_INVOICE proposal for {approver_role} sign-off."
        )
    elif errors_caught:
        proposed_action = "PLACE_DISCREPANCY_HOLD"
        target_status = "HOLD_FLAGGED"
        summary = (
            f"Caught {len(errors_caught)} policy/tax compliance error(s) on invoice '{inv_no}'. "
            f"Blocked ledger posting and queued PLACE_DISCREPANCY_HOLD for {approver_role} approval."
        )
    else:
        proposed_action = "POST_INVOICE_TO_LEDGER"
        target_status = "APPROVED_POSTED"
        summary = (
            f"All 6 procurement & UAE VAT controls passed for invoice '{inv_no}' (AED {total_aed:,.2f} incl. VAT). "
            f"Prepared POST_INVOICE_TO_LEDGER proposal awaiting {approver_role} approval."
        )

    findings.append(
        FindingLine(
            check_name="Delegation of Authority & Human Approval Gate",
            status="INFO",
            statement=(
                f"Total value AED {total_aed:,.2f} requires human sign-off by '{approver_role}' "
                f"before executing '{proposed_action}'."
            ),
            erp_evidence=f"total_aed={total_aed}, proposed_action={proposed_action}",
            citations=[
                vault.cite("DOA-MATRIX-04 §1.1", "ApprovalProposal"),
                vault.cite("DOA-MATRIX-04 §2.1", "AED 25,000.00"),
            ],
        )
    )

    after_state: dict[str, Any] = {
        "case_status": target_status,
        "proposed_action": proposed_action,
    }
    if proposed_action == "POST_INVOICE_TO_LEDGER":
        after_state["ledger_posting"] = {
            "account_code": "2100-AP-TRADE-UAE",
            "amount_aed": subtotal_aed,
            "vat_aed": vat_aed,
            "total_aed": total_aed,
            "vendor_invoice_number": inv_no,
        }

    return {
        "outcome": "PROPOSAL_READY",
        "proposed_action": proposed_action,
        "required_approver_role": approver_role,
        "summary": summary,
        "findings": findings,
        "errors_caught": errors_caught,
        "rule_gap_reason": None,
        "before_state": {"case_status": case_row["status"], "ledger_posted": False},
        "after_state": after_state,
    }


def _evaluate_hr_request(
    *,
    case_row: sqlite3.Row,
    payload: dict[str, Any],
    vault: PolicyVaultRetriever,
    records_read: list[str],
) -> dict[str, Any]:
    case_id: str = case_row["case_id"]
    currency: str = case_row["currency"]
    category = str(payload.get("request_category", ""))
    emp_id = str(payload.get("employee_id", "EMP-UNKNOWN"))
    emp_name = str(payload.get("employee_name", "Employee"))
    tenure_months = int(payload.get("tenure_months", 0))
    claimed_aed = float(payload.get("claimed_amount_aed", case_row["amount_aed"]))
    receipt_attached = bool(payload.get("receipt_attached", False))
    manager_endorsed = bool(payload.get("manager_endorsed", False))
    records_read.append(f"hr_employee_profile:{emp_id}")

    if currency != "AED" or category not in ("ANNUAL_AIRFARE", "ERGONOMIC_EQUIPMENT"):
        reason = (
            f"HR request category '{category}' ({currency}) is outside covered UAE allowance categories "
            "('ANNUAL_AIRFARE', 'ERGONOMIC_EQUIPMENT'). HR-POL-03 §3.1 explicitly declares policy silent."
        )
        findings = [
            FindingLine(
                check_name="HR Policy Category Coverage Check",
                status="SILENT",
                statement=(
                    f"STOP: HR policy is silent on request category '{category}' for {emp_name}. "
                    "Agent halted without proposing approval or rejection and escalated to HR Director."
                ),
                erp_evidence=f"employee_id={emp_id}, request_category={category}, claimed_aed={claimed_aed}",
                citations=[
                    vault.cite("HR-POL-03 §3.1", "silent"),
                    vault.cite("DOA-MATRIX-04 §1.2", "ESCALATED_RULE_SILENT"),
                ],
            )
        ]
        return {
            "outcome": "ESCALATED_RULE_SILENT",
            "proposed_action": None,
            "required_approver_role": "HR Director",
            "summary": (
                f"Agent safely stopped: HR-POL-03 is silent on '{category}' ({emp_name}, AED {claimed_aed:,.2f}). "
                "Routed directly to HR Director with zero ERP writes."
            ),
            "findings": findings,
            "errors_caught": [],
            "rule_gap_reason": reason,
            "before_state": {"case_status": case_row["status"]},
            "after_state": {"case_status": "ESCALATED_RULE_SILENT"},
        }

    findings: list[FindingLine] = []
    errors_caught: list[str] = []

    if category == "ANNUAL_AIRFARE":
        if tenure_months < 12 or claimed_aed > 3500.00 or not receipt_attached:
            err = (
                f"Airfare claim fails HR-POL-03 §1.1 (tenure={tenure_months}m [min 12m], "
                f"claimed=AED {claimed_aed:,.2f} [cap AED 3,500], receipt={receipt_attached})"
            )
            errors_caught.append(err)
            findings.append(
                FindingLine(
                    check_name="Annual Home-Country Airfare Eligibility & Cap",
                    status="FAIL",
                    statement=err,
                    erp_evidence=f"tenure_months={tenure_months}, claimed_aed={claimed_aed}, receipt_attached={receipt_attached}",
                    citations=[vault.cite("HR-POL-03 §1.1", "AED 3,500.00")],
                )
            )
        else:
            findings.append(
                FindingLine(
                    check_name="Annual Home-Country Airfare Eligibility & Cap",
                    status="PASS",
                    statement=(
                        f"{emp_name} meets 12-month tenure ({tenure_months} months), attached airline e-ticket receipt, "
                        f"and claimed AED {claimed_aed:,.2f} within the AED 3,500.00 annual cap."
                    ),
                    erp_evidence=f"tenure_months={tenure_months}, claimed_aed={claimed_aed}, receipt_attached={receipt_attached}",
                    citations=[vault.cite("HR-POL-03 §1.1", "AED 3,500.00")],
                )
            )
    else:  # ERGONOMIC_EQUIPMENT
        if claimed_aed > 1200.00 or not receipt_attached or not manager_endorsed:
            err = (
                f"Equipment claim fails HR-POL-03 §2.1 (claimed=AED {claimed_aed:,.2f} [cap AED 1,200], "
                f"receipt={receipt_attached}, manager_endorsed={manager_endorsed})"
            )
            errors_caught.append(err)
            findings.append(
                FindingLine(
                    check_name="Ergonomic & IT Peripheral Reimbursement Rule",
                    status="FAIL",
                    statement=err,
                    erp_evidence=f"claimed_aed={claimed_aed}, receipt_attached={receipt_attached}, manager_endorsed={manager_endorsed}",
                    citations=[vault.cite("HR-POL-03 §2.1", "AED 1,200.00")],
                )
            )
        else:
            findings.append(
                FindingLine(
                    check_name="Ergonomic & IT Peripheral Reimbursement Rule",
                    status="PASS",
                    statement=(
                        f"Equipment claim of AED {claimed_aed:,.2f} is within AED 1,200.00 annual cap "
                        "with tax invoice and manager endorsement."
                    ),
                    erp_evidence=f"claimed_aed={claimed_aed}, receipt_attached={receipt_attached}, manager_endorsed={manager_endorsed}",
                    citations=[vault.cite("HR-POL-03 §2.1", "AED 1,200.00")],
                )
            )

    approver_role = "HR & Operations Manager" if claimed_aed <= 25000.0 else "Operations Director"
    proposed_action = "PLACE_DISCREPANCY_HOLD" if errors_caught else "APPROVE_HR_REIMBURSEMENT"
    target_status = "HOLD_FLAGGED" if errors_caught else "APPROVED_POSTED"

    findings.append(
        FindingLine(
            check_name="Human Approval Gate & Delegation Tier",
            status="INFO",
            statement=f"Prepared '{proposed_action}' (AED {claimed_aed:,.2f}) requiring sign-off by {approver_role}.",
            erp_evidence=f"claimed_aed={claimed_aed}, proposed_action={proposed_action}",
            citations=[
                vault.cite("DOA-MATRIX-04 §1.1", "ApprovalProposal"),
                vault.cite("DOA-MATRIX-04 §2.1", "AED 25,000.00"),
            ],
        )
    )

    summary = (
        f"HR reimbursement check caught {len(errors_caught)} issue(s); queued PLACE_DISCREPANCY_HOLD."
        if errors_caught
        else f"Eligible HR reimbursement for {emp_name} (AED {claimed_aed:,.2f}) verified with source citations; awaiting {approver_role} approval."
    )

    return {
        "outcome": "PROPOSAL_READY",
        "proposed_action": proposed_action,
        "required_approver_role": approver_role,
        "summary": summary,
        "findings": findings,
        "errors_caught": errors_caught,
        "rule_gap_reason": None,
        "before_state": {"case_status": case_row["status"], "payroll_reimbursement_posted": False},
        "after_state": {
            "case_status": target_status,
            "proposed_action": proposed_action,
            "ledger_posting": (
                {
                    "account_code": "5210-HR-BENEFITS-UAE",
                    "amount_aed": claimed_aed,
                    "vat_aed": 0.0,
                    "total_aed": claimed_aed,
                    "employee_id": emp_id,
                }
                if proposed_action == "APPROVE_HR_REIMBURSEMENT"
                else None
            ),
        },
    }


def _evaluate_inventory_reorder(
    *,
    conn: sqlite3.Connection,
    case_row: sqlite3.Row,
    payload: dict[str, Any],
    vault: PolicyVaultRetriever,
    records_read: list[str],
) -> dict[str, Any]:
    sku = str(payload.get("sku", ""))
    item = conn.execute("SELECT * FROM inventory_items WHERE sku = ?", (sku,)).fetchone()
    if not item:
        findings = [
            FindingLine(
                check_name="Inventory Catalogue Coverage Check",
                status="SILENT",
                statement=f"STOP: SKU '{sku}' does not exist in master inventory catalogue; policy silent on uncatalogued spot purchases.",
                erp_evidence=f"sku={sku} (not found)",
                citations=[vault.cite("DOA-MATRIX-04 §1.2", "ESCALATED_RULE_SILENT")],
            )
        ]
        return {
            "outcome": "ESCALATED_RULE_SILENT",
            "proposed_action": None,
            "required_approver_role": "Supply Chain Director",
            "summary": f"Agent stopped: uncatalogued SKU '{sku}' has no approved reorder rule.",
            "findings": findings,
            "errors_caught": [],
            "rule_gap_reason": f"Uncatalogued SKU '{sku}' is not covered by PROC-SOP-01 §3.1.",
            "before_state": {"case_status": case_row["status"]},
            "after_state": {"case_status": "ESCALATED_RULE_SILENT"},
        }

    records_read.append(f"inventory_items:{sku}")
    vendor_id = item["primary_vendor_id"]
    vendor = conn.execute(
        "SELECT * FROM vendors WHERE vendor_id = ?", (vendor_id,)
    ).fetchone()
    if vendor:
        records_read.append(f"vendors:{vendor_id}")

    findings: list[FindingLine] = []
    errors_caught: list[str] = []

    on_hand = int(item["on_hand_qty"])
    reorder_pt = int(item["reorder_point_qty"])
    reorder_qty = 2 * reorder_pt
    unit_cost = float(item["unit_cost_aed"])
    subtotal_aed = round(reorder_qty * unit_cost, 2)
    vat_aed = round(subtotal_aed * 0.05, 2)
    total_aed = round(subtotal_aed + vat_aed, 2)

    if on_hand <= reorder_pt:
        findings.append(
            FindingLine(
                check_name="Reorder Point Threshold Check",
                status="PASS",
                statement=(
                    f"SKU {sku} ('{item['name']}') has {on_hand} units on hand (<= reorder point {reorder_pt}); "
                    f"drafting standard replenishment of {reorder_qty} units (2x reorder point)."
                ),
                erp_evidence=f"on_hand_qty={on_hand}, reorder_point_qty={reorder_pt}, draft_qty={reorder_qty}",
                citations=[vault.cite("PROC-SOP-01 §3.1", "2 * reorder_point_qty")],
            )
        )
    else:
        err = f"SKU {sku} on_hand_qty ({on_hand}) is above reorder_point_qty ({reorder_pt})"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="Reorder Point Threshold Check",
                status="FAIL",
                statement=err,
                erp_evidence=f"on_hand_qty={on_hand}, reorder_point_qty={reorder_pt}",
                citations=[vault.cite("PROC-SOP-01 §3.1", "on_hand_qty")],
            )
        )

    if not vendor or vendor["status"] != "APPROVED":
        v_status = vendor["status"] if vendor else "UNLISTED"
        err = f"Primary supplier {vendor_id} is {v_status} (must be APPROVED)"
        errors_caught.append(err)
        findings.append(
            FindingLine(
                check_name="Primary Supplier Registry Check",
                status="FAIL",
                statement=err,
                erp_evidence=f"vendor_id={vendor_id}, status={v_status}",
                citations=[vault.cite("PROC-SOP-01 §1.1", "APPROVED")],
            )
        )
    else:
        findings.append(
            FindingLine(
                check_name="Primary Supplier & 5% UAE VAT Computation",
                status="PASS",
                statement=(
                    f"Primary supplier '{vendor['name']}' is APPROVED; replenishment value is "
                    f"AED {subtotal_aed:,.2f} + AED {vat_aed:,.2f} (5.0% VAT) = AED {total_aed:,.2f}."
                ),
                erp_evidence=f"vendor_id={vendor_id}, unit_cost_aed={unit_cost}, subtotal_aed={subtotal_aed}, vat_aed={vat_aed}",
                citations=[
                    vault.cite("PROC-SOP-01 §1.1", "APPROVED"),
                    vault.cite("FIN-VAT-02 §1.2", "5.0%"),
                ],
            )
        )

    approver_role = _approver_tier_for_aed(total_aed)
    proposed_action = "PLACE_DISCREPANCY_HOLD" if errors_caught else "CREATE_REORDER_PO"
    target_status = "HOLD_FLAGGED" if errors_caught else "APPROVED_POSTED"

    findings.append(
        FindingLine(
            check_name="Human Approval Mandate Before PO Creation",
            status="INFO",
            statement=f"Replenishment PO (AED {total_aed:,.2f}) queued for {approver_role} approval before issuing to supplier.",
            erp_evidence=f"total_aed={total_aed}, proposed_action={proposed_action}",
            citations=[
                vault.cite("DOA-MATRIX-04 §1.1", "ApprovalProposal"),
                vault.cite("DOA-MATRIX-04 §2.1", "AED 25,000.00"),
            ],
        )
    )

    return {
        "outcome": "PROPOSAL_READY",
        "proposed_action": proposed_action,
        "required_approver_role": approver_role,
        "summary": (
            f"Replenishment blocked due to {len(errors_caught)} compliance issue(s)."
            if errors_caught
            else f"Drafted replenishment Purchase Order for {reorder_qty}x {sku} (AED {total_aed:,.2f} incl. 5% VAT) awaiting {approver_role} approval."
        ),
        "findings": findings,
        "errors_caught": errors_caught,
        "rule_gap_reason": None,
        "before_state": {"case_status": case_row["status"], "on_hand_qty": on_hand},
        "after_state": {
            "case_status": target_status,
            "proposed_action": proposed_action,
            "draft_po": {
                "vendor_id": vendor_id,
                "sku": sku,
                "ordered_qty": reorder_qty,
                "agreed_unit_price_aed": unit_cost,
                "subtotal_aed": subtotal_aed,
                "vat_aed": vat_aed,
                "total_aed": total_aed,
            },
        },
    }
