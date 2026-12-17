from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.db import BASE_DIR

SOP_CONTAINER = "sop-policies"
AUDIT_CONTAINER = "audit-snapshots"


def is_blob_configured() -> bool:
    return bool(
        os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "").strip()
        or os.environ.get("AZURE_STORAGE_ACCOUNT_URL", "").strip()
    )


def _get_blob_service_client():
    from azure.storage.blob import BlobServiceClient

    conn_str = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "").strip()
    if conn_str:
        return BlobServiceClient.from_connection_string(conn_str)
    account_url = os.environ.get("AZURE_STORAGE_ACCOUNT_URL", "").strip()
    if account_url:
        from azure.identity import DefaultAzureCredential

        return BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
    return None


def sync_policies_and_audit_snapshot(
    *, audit_events: list[dict[str, Any]], audit_integrity: dict[str, Any]
) -> dict[str, Any]:
    if not is_blob_configured():
        return {"synced": False, "reason": "blob_storage_not_configured"}

    try:
        client = _get_blob_service_client()
        if client is None:
            return {"synced": False, "reason": "blob_client_unavailable"}

        for container_name in (SOP_CONTAINER, AUDIT_CONTAINER):
            try:
                client.create_container(container_name)
            except Exception:
                pass

        policy_dir = BASE_DIR / "data" / "policies"
        uploaded_policies: list[str] = []
        for md_file in sorted(policy_dir.glob("*.md")):
            blob_client = client.get_blob_client(container=SOP_CONTAINER, blob=md_file.name)
            blob_client.upload_blob(md_file.read_bytes(), overwrite=True)
            uploaded_policies.append(md_file.name)

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        snapshot_name = f"audit-ledger-{ts}.json"
        snapshot_body = json.dumps(
            {
                "exported_at_utc": ts,
                "integrity": audit_integrity,
                "events_count": len(audit_events),
                "events": audit_events,
            },
            indent=2,
        ).encode("utf-8")
        client.get_blob_client(container=AUDIT_CONTAINER, blob=snapshot_name).upload_blob(
            snapshot_body, overwrite=True
        )
        return {
            "synced": True,
            "sop_container": SOP_CONTAINER,
            "audit_container": AUDIT_CONTAINER,
            "policies_uploaded": uploaded_policies,
            "audit_snapshot_blob": snapshot_name,
        }
    except Exception as exc:
        return {"synced": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}"}
