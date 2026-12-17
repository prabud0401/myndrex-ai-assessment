from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

GENESIS_HASH = "0" * 64


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _canonical_hash_payload(
    *,
    event_id: str,
    timestamp: str,
    actor: str,
    actor_role: str,
    event_type: str,
    case_id: str | None,
    run_id: str | None,
    proposal_id: str | None,
    records_read_json: str,
    citations_json: str,
    payload_json: str,
    prev_hash: str,
) -> str:
    envelope = {
        "actor": actor,
        "actor_role": actor_role,
        "case_id": case_id,
        "citations": json.loads(citations_json),
        "event_id": event_id,
        "event_type": event_type,
        "payload": json.loads(payload_json),
        "prev_hash": prev_hash,
        "proposal_id": proposal_id,
        "records_read": json.loads(records_read_json),
        "run_id": run_id,
        "timestamp": timestamp,
    }
    encoded = json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def append_audit_event(
    conn: sqlite3.Connection,
    *,
    actor: str,
    actor_role: str,
    event_type: str,
    case_id: str | None = None,
    run_id: str | None = None,
    proposal_id: str | None = None,
    records_read: list[str] | None = None,
    citations: list[dict[str, Any]] | None = None,
    payload: dict[str, Any] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    last_row = conn.execute(
        "SELECT entry_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
    ).fetchone()
    prev_hash = last_row["entry_hash"] if last_row else GENESIS_HASH

    event_id = f"AUD-{uuid.uuid4().hex[:10].upper()}"
    ts = timestamp or utc_now_iso()
    records_read_json = json.dumps(records_read or [], sort_keys=True)
    citations_json = json.dumps(citations or [], sort_keys=True)
    payload_json = json.dumps(payload or {}, sort_keys=True)

    entry_hash = _canonical_hash_payload(
        event_id=event_id,
        timestamp=ts,
        actor=actor,
        actor_role=actor_role,
        event_type=event_type,
        case_id=case_id,
        run_id=run_id,
        proposal_id=proposal_id,
        records_read_json=records_read_json,
        citations_json=citations_json,
        payload_json=payload_json,
        prev_hash=prev_hash,
    )

    row = conn.execute(
        """
        INSERT INTO audit_events (
            event_id, timestamp, actor, actor_role, event_type,
            case_id, run_id, proposal_id,
            records_read_json, citations_json, payload_json,
            prev_hash, entry_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        RETURNING seq
        """,
        (
            event_id,
            ts,
            actor,
            actor_role,
            event_type,
            case_id,
            run_id,
            proposal_id,
            records_read_json,
            citations_json,
            payload_json,
            prev_hash,
            entry_hash,
        ),
    ).fetchone()
    return {
        "seq": row["seq"],
        "event_id": event_id,
        "timestamp": ts,
        "actor": actor,
        "actor_role": actor_role,
        "event_type": event_type,
        "case_id": case_id,
        "run_id": run_id,
        "proposal_id": proposal_id,
        "prev_hash": prev_hash,
        "entry_hash": entry_hash,
    }


def list_audit_events(
    conn: sqlite3.Connection, *, case_id: str | None = None, limit: int = 200
) -> list[dict[str, Any]]:
    if case_id:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE case_id = ? ORDER BY seq DESC LIMIT ?",
            (case_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?", (limit,)
        ).fetchall()

    results = []
    for r in rows:
        results.append(
            {
                "seq": r["seq"],
                "event_id": r["event_id"],
                "timestamp": r["timestamp"],
                "actor": r["actor"],
                "actor_role": r["actor_role"],
                "event_type": r["event_type"],
                "case_id": r["case_id"],
                "run_id": r["run_id"],
                "proposal_id": r["proposal_id"],
                "records_read": json.loads(r["records_read_json"]),
                "citations": json.loads(r["citations_json"]),
                "payload": json.loads(r["payload_json"]),
                "prev_hash": r["prev_hash"],
                "entry_hash": r["entry_hash"],
            }
        )
    return results


def verify_audit_chain(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute("SELECT * FROM audit_events ORDER BY seq ASC").fetchall()
    expected_prev = GENESIS_HASH
    checked = 0

    for idx, r in enumerate(rows, start=1):
        if idx != r["seq"]:
            return {
                "valid": False,
                "events_checked": checked,
                "broken_at_seq": r["seq"],
                "reason": f"Sequence gap detected before seq {r['seq']} (expected {idx})",
            }
        if r["prev_hash"] != expected_prev:
            return {
                "valid": False,
                "events_checked": checked,
                "broken_at_seq": r["seq"],
                "reason": f"prev_hash mismatch at seq {r['seq']}",
            }
        recomputed = _canonical_hash_payload(
            event_id=r["event_id"],
            timestamp=r["timestamp"],
            actor=r["actor"],
            actor_role=r["actor_role"],
            event_type=r["event_type"],
            case_id=r["case_id"],
            run_id=r["run_id"],
            proposal_id=r["proposal_id"],
            records_read_json=r["records_read_json"],
            citations_json=r["citations_json"],
            payload_json=r["payload_json"],
            prev_hash=r["prev_hash"],
        )
        if recomputed != r["entry_hash"]:
            return {
                "valid": False,
                "events_checked": checked,
                "broken_at_seq": r["seq"],
                "reason": f"SHA-256 entry_hash mismatch at seq {r['seq']}",
            }
        expected_prev = r["entry_hash"]
        checked += 1

    return {
        "valid": True,
        "events_checked": checked,
        "head_hash": expected_prev,
        "genesis_hash": GENESIS_HASH,
    }
