from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class Citation(BaseModel):
    doc_id: str
    clause_id: str
    clause_title: str
    source_file: str
    line_start: int
    line_end: int
    quote: str


class FindingLine(BaseModel):
    check_name: str
    status: Literal["PASS", "FAIL", "SILENT", "INFO"]
    statement: str
    erp_evidence: str
    citations: list[Citation] = Field(min_length=1)


class AgentEvaluationOutput(BaseModel):
    case_id: str
    run_id: str
    mode: str
    outcome: Literal["PROPOSAL_READY", "ESCALATED_RULE_SILENT"]
    proposed_action: str | None = None
    required_approver_role: str
    summary: str
    findings: list[FindingLine]
    citations: list[Citation]
    searched_docs: list[str]
    records_read: list[str]
    errors_caught: list[str]
    rule_gap_reason: str | None = None
    before_state: dict[str, Any] = Field(default_factory=dict)
    after_state: dict[str, Any] = Field(default_factory=dict)
    proposal_id: str | None = None
    duration_ms: float


class EvaluateCaseRequest(BaseModel):
    actor: str = Field(default="Amina Al Zaabi", min_length=2)
    actor_role: str = Field(default="ERP Operations Analyst", min_length=2)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    decided_by: str = Field(min_length=2)
    decided_role: str = Field(min_length=2)
    decision_note: str = Field(default="Verified cited SOP clauses and ERP records.")


class CreateCaseRequest(BaseModel):
    case_type: Literal["VENDOR_INVOICE", "HR_POLICY_REQUEST", "INVENTORY_REORDER"]
    department: Literal["Finance & Procurement", "HR & Operations", "Supply Chain"]
    title: str = Field(min_length=4)
    submitted_by: str = Field(default="Omar Al Suwaidi")
    amount_aed: float = Field(ge=0.0)
    vat_aed: float = Field(default=0.0, ge=0.0)
    currency: str = Field(default="AED", min_length=3, max_length=3)
    manual_baseline_seconds: int = Field(default=720, ge=60)
    payload: dict[str, Any]
