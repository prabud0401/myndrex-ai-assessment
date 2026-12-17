from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from src.db import DBConnection


def record_audit(
    conn: DBConnection,
    *,
    user: dict[str, Any],
    action: str,
    entity_type: str,
    entity_id: str,
    building_id: str | None,
    summary: str,
    details: dict[str, Any] | None = None,
) -> str:
    log_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    conn.execute(
        """
        INSERT INTO audit_logs (
            log_id, actor_id, actor_name, actor_role, action,
            entity_type, entity_id, building_id, summary, details_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            log_id,
            user["user_id"],
            user["full_name"],
            user["role"],
            action,
            entity_type,
            entity_id,
            building_id,
            summary,
            json.dumps(details or {}, sort_keys=True),
            now_iso,
        ),
    )
    return log_id
