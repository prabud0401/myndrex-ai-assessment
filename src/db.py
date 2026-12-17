from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "myndrex_erp.db"


def get_db_path() -> Path:
    configured = os.environ.get("DATABASE_PATH")
    if configured:
        p = Path(configured)
        return p if p.is_absolute() else (BASE_DIR / p)
    return DEFAULT_DB_PATH


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS vendors (
    vendor_id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    trn TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('APPROVED', 'SUSPENDED')),
    currency TEXT NOT NULL DEFAULT 'AED',
    payment_terms_days INTEGER NOT NULL DEFAULT 30,
    emirate TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory_items (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    primary_vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
    unit_cost_aed REAL NOT NULL,
    on_hand_qty INTEGER NOT NULL,
    reorder_point_qty INTEGER NOT NULL,
    warehouse_location TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    po_number TEXT PRIMARY KEY,
    vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
    department TEXT NOT NULL,
    sku TEXT NOT NULL REFERENCES inventory_items(sku),
    ordered_qty INTEGER NOT NULL,
    agreed_unit_price_aed REAL NOT NULL,
    subtotal_aed REAL NOT NULL,
    vat_aed REAL NOT NULL,
    total_aed REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'AED',
    status TEXT NOT NULL CHECK (status IN ('APPROVED', 'DRAFT_APPROVED_BY_HUMAN', 'CLOSED')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS goods_receipts (
    grn_number TEXT PRIMARY KEY,
    po_number TEXT NOT NULL REFERENCES purchase_orders(po_number),
    received_qty INTEGER NOT NULL,
    damaged_qty INTEGER NOT NULL DEFAULT 0,
    received_date TEXT NOT NULL,
    inspected_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS erp_cases (
    case_id TEXT PRIMARY KEY,
    case_type TEXT NOT NULL CHECK (case_type IN ('VENDOR_INVOICE', 'HR_POLICY_REQUEST', 'INVENTORY_REORDER')),
    department TEXT NOT NULL,
    title TEXT NOT NULL,
    submitted_by TEXT NOT NULL,
    amount_aed REAL NOT NULL,
    vat_aed REAL NOT NULL DEFAULT 0.0,
    currency TEXT NOT NULL DEFAULT 'AED',
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'OPEN',
            'PENDING_APPROVAL',
            'APPROVED_POSTED',
            'HOLD_FLAGGED',
            'REJECTED_DUPLICATE',
            'REJECTED_BY_APPROVER',
            'ESCALATED_RULE_SILENT'
        )
    ),
    manual_baseline_seconds INTEGER NOT NULL DEFAULT 720,
    processing_ms REAL,
    errors_caught_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    entry_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES erp_cases(case_id),
    proposal_id TEXT NOT NULL,
    entry_type TEXT NOT NULL,
    account_code TEXT NOT NULL,
    amount_aed REAL NOT NULL,
    vat_aed REAL NOT NULL,
    total_aed REAL NOT NULL,
    narration TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_role TEXT NOT NULL,
    posted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_runs (
    run_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES erp_cases(case_id),
    requested_by TEXT NOT NULL,
    requested_role TEXT NOT NULL,
    mode TEXT NOT NULL,
    outcome TEXT NOT NULL,
    proposed_action TEXT,
    required_approver_role TEXT NOT NULL,
    summary TEXT NOT NULL,
    findings_json TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    searched_docs_json TEXT NOT NULL,
    records_read_json TEXT NOT NULL,
    errors_caught_json TEXT NOT NULL,
    rule_gap_reason TEXT,
    duration_ms REAL NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approval_proposals (
    proposal_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES erp_cases(case_id),
    run_id TEXT NOT NULL REFERENCES agent_runs(run_id),
    proposed_action TEXT NOT NULL,
    required_approver_role TEXT NOT NULL,
    before_state_json TEXT NOT NULL,
    after_state_json TEXT NOT NULL,
    errors_caught_json TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'SUPERSEDED')),
    idempotency_key TEXT NOT NULL UNIQUE,
    decided_by TEXT,
    decided_role TEXT,
    decision_note TEXT,
    decided_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    timestamp TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    event_type TEXT NOT NULL,
    case_id TEXT,
    run_id TEXT,
    proposal_id TEXT,
    records_read_json TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);

CREATE TRIGGER IF NOT EXISTS prevent_audit_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events table is immutable: UPDATE is prohibited');
END;

CREATE TRIGGER IF NOT EXISTS prevent_audit_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'audit_events table is immutable: DELETE is prohibited');
END;
"""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)


def reset_db() -> None:
    db_path = get_db_path()
    if db_path.exists():
        db_path.unlink()
    init_db()
