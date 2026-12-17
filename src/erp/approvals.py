from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from src.erp.audit import append_audit_event, utc_now_iso
from src.models import ApprovalDecisionRequest


class DuplicateApprovalDecisionError(RuntimeError):
    """Raised when attempting to approve/reject an already-decided proposal (HTTP 409)."""


def list_proposals(
    conn: sqlite3.Connection, *, status: str | None = None
) -> list[dict[str, Any]]:
    if status:
        rows = conn.execute(
            """
            SELECT p.*, c.title AS case_title, c.department, c.case_type, c.amount_aed, c.vat_aed
            FROM approval_proposals p
            JOIN erp_cases c ON c.case_id = p.case_id
            WHERE p.status = ?
            ORDER BY p.created_at DESC
            """,
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT p.*, c.title AS case_title, c.department, c.case_type, c.amount_aed, c.vat_aed
            FROM approval_proposals p
            JOIN erp_cases c ON c.case_id = p.case_id
            ORDER BY p.created_at DESC
            """
        ).fetchall()

    return [_serialize_proposal(r) for r in rows]


def _serialize_proposal(r: sqlite3.Row) -> dict[str, Any]:
    data = {
        "proposal_id": r["proposal_id"],
        "case_id": r["case_id"],
        "run_id": r["run_id"],
        "proposed_action": r["proposed_action"],
        "required_approver_role": r["required_approver_role"],
        "before_state": json.loads(r["before_state_json"]),
        "after_state": json.loads(r["after_state_json"]),
        "errors_caught": json.loads(r["errors_caught_json"]),
        "citations": json.loads(r["citations_json"]),
        "status": r["status"],
        "idempotency_key": r["idempotency_key"],
        "decided_by": r["decided_by"],
        "decided_role": r["decided_role"],
        "decision_note": r["decision_note"],
        "decided_at": r["decided_at"],
        "created_at": r["created_at"],
    }
    if "case_title" in r.keys():
        data["case_title"] = r["case_title"]
        data["department"] = r["department"]
        data["case_type"] = r["case_type"]
    return data


def decide_proposal(
    conn: sqlite3.Connection,
    *,
    proposal_id: str,
    req: ApprovalDecisionRequest,
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ?", (proposal_id,)
    ).fetchone()
    if not row:
        raise KeyError(f"Proposal '{proposal_id}' not found")

    if row["status"] != "PENDING_APPROVAL":
        raise DuplicateApprovalDecisionError(
            f"Proposal '{proposal_id}' has already been decided with status '{row['status']}' "
            f"(double-submit prevented)."
        )

    case_id: str = row["case_id"]
    run_id: str = row["run_id"]
    proposed_action: str = row["proposed_action"]
    after_state: dict[str, Any] = json.loads(row["after_state_json"])
    citations: list[dict[str, Any]] = json.loads(row["citations_json"])
    now_iso = utc_now_iso()

    new_proposal_status = "APPROVED" if req.decision == "APPROVE" else "REJECTED"
    conn.execute(
        """
        UPDATE approval_proposals
        SET status = ?,
            decided_by = ?,
            decided_role = ?,
            decision_note = ?,
            decided_at = ?
        WHERE proposal_id = ?
        """,
        (
            new_proposal_status,
            req.decided_by,
            req.decided_role,
            req.decision_note,
            now_iso,
            proposal_id,
        ),
    )

    erp_mutation_summary: dict[str, Any] = {"committed": False}

    if req.decision == "REJECT":
        new_case_status = "REJECTED_BY_APPROVER"
        conn.execute(
            "UPDATE erp_cases SET status = ?, updated_at = ? WHERE case_id = ?",
            (new_case_status, now_iso, case_id),
        )
        append_audit_event(
            conn,
            actor=req.decided_by,
            actor_role=req.decided_role,
            event_type="HUMAN_PROPOSAL_REJECTED",
            case_id=case_id,
            run_id=run_id,
            proposal_id=proposal_id,
            records_read=[f"approval_proposals:{proposal_id}", f"erp_cases:{case_id}"],
            citations=citations,
            payload={
                "proposed_action": proposed_action,
                "decision": "REJECT",
                "decision_note": req.decision_note,
                "new_case_status": new_case_status,
                "erp_mutation_performed": False,
            },
            timestamp=now_iso,
        )
    else:
        # Human explicitly APPROVED the agent's proposed action -> commit atomic ERP write
        if proposed_action == "POST_INVOICE_TO_LEDGER":
            posting = after_state["ledger_posting"]
            entry_id = f"GL-{uuid.uuid4().hex[:8].upper()}"
            conn.execute(
                """
                INSERT INTO ledger_entries (
                    entry_id, case_id, proposal_id, entry_type, account_code,
                    amount_aed, vat_aed, total_aed, narration,
                    approved_by, approved_role, posted_at
                ) VALUES (?, ?, ?, 'AP_INVOICE_POSTING', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    case_id,
                    proposal_id,
                    posting["account_code"],
                    posting["amount_aed"],
                    posting["vat_aed"],
                    posting["total_aed"],
                    f"Approved vendor invoice {posting['vendor_invoice_number']} posted to UAE AP Ledger",
                    req.decided_by,
                    req.decided_role,
                    now_iso,
                ),
            )
            new_case_status = "APPROVED_POSTED"
            erp_mutation_summary = {
                "committed": True,
                "table": "ledger_entries",
                "record_id": entry_id,
                "total_aed": posting["total_aed"],
            }
        elif proposed_action == "APPROVE_HR_REIMBURSEMENT":
            posting = after_state["ledger_posting"]
            entry_id = f"GL-{uuid.uuid4().hex[:8].upper()}"
            conn.execute(
                """
                INSERT INTO ledger_entries (
                    entry_id, case_id, proposal_id, entry_type, account_code,
                    amount_aed, vat_aed, total_aed, narration,
                    approved_by, approved_role, posted_at
                ) VALUES (?, ?, ?, 'HR_REIMBURSEMENT_POSTING', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    case_id,
                    proposal_id,
                    posting["account_code"],
                    posting["amount_aed"],
                    0.0,
                    posting["total_aed"],
                    f"Approved HR reimbursement for employee {posting['employee_id']}",
                    req.decided_by,
                    req.decided_role,
                    now_iso,
                ),
            )
            new_case_status = "APPROVED_POSTED"
            erp_mutation_summary = {
                "committed": True,
                "table": "ledger_entries",
                "record_id": entry_id,
                "total_aed": posting["total_aed"],
            }
        elif proposed_action == "CREATE_REORDER_PO":
            draft_po = after_state["draft_po"]
            po_number = f"PO-2026-R{uuid.uuid4().hex[:4].upper()}"
            conn.execute(
                """
                INSERT INTO purchase_orders (
                    po_number, vendor_id, department, sku, ordered_qty,
                    agreed_unit_price_aed, subtotal_aed, vat_aed, total_aed,
                    currency, status, created_at
                ) VALUES (?, ?, 'Supply Chain', ?, ?, ?, ?, ?, ?, 'AED', 'DRAFT_APPROVED_BY_HUMAN', ?)
                """,
                (
                    po_number,
                    draft_po["vendor_id"],
                    draft_po["sku"],
                    draft_po["ordered_qty"],
                    draft_po["agreed_unit_price_aed"],
                    draft_po["subtotal_aed"],
                    draft_po["vat_aed"],
                    draft_po["total_aed"],
                    now_iso,
                ),
            )
            new_case_status = "APPROVED_POSTED"
            erp_mutation_summary = {
                "committed": True,
                "table": "purchase_orders",
                "record_id": po_number,
                "total_aed": draft_po["total_aed"],
            }
        elif proposed_action == "PLACE_DISCREPANCY_HOLD":
            new_case_status = "HOLD_FLAGGED"
            erp_mutation_summary = {
                "committed": True,
                "table": "erp_cases",
                "record_id": case_id,
                "action": "DISCREPANCY_HOLD_LOCKED",
            }
        elif proposed_action == "REJECT_DUPLICATE_INVOICE":
            new_case_status = "REJECTED_DUPLICATE"
            erp_mutation_summary = {
                "committed": True,
                "table": "erp_cases",
                "record_id": case_id,
                "action": "DUPLICATE_INVOICE_BLOCKED",
            }
        else:
            raise ValueError(f"Unknown proposed_action: {proposed_action}")

        conn.execute(
            "UPDATE erp_cases SET status = ?, updated_at = ? WHERE case_id = ?",
            (new_case_status, now_iso, case_id),
        )
        append_audit_event(
            conn,
            actor=req.decided_by,
            actor_role=req.decided_role,
            event_type="HUMAN_APPROVED_AND_COMMITTED",
            case_id=case_id,
            run_id=run_id,
            proposal_id=proposal_id,
            records_read=[f"approval_proposals:{proposal_id}", f"erp_cases:{case_id}"],
            citations=citations,
            payload={
                "proposed_action": proposed_action,
                "decision": "APPROVE",
                "decision_note": req.decision_note,
                "new_case_status": new_case_status,
                "erp_mutation": erp_mutation_summary,
            },
            timestamp=now_iso,
        )

    updated = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ?", (proposal_id,)
    ).fetchone()
    return {
        "proposal": _serialize_proposal(updated),
        "new_case_status": new_case_status,
        "erp_mutation": erp_mutation_summary,
    }
