from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger("myndrex.opspilot")
_TELEMETRY_INITIALIZED = False


def is_app_insights_configured() -> bool:
    return bool(os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip())


def init_telemetry() -> bool:
    global _TELEMETRY_INITIALIZED
    if _TELEMETRY_INITIALIZED:
        return is_app_insights_configured()
    conn_str = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "").strip()
    if not conn_str:
        return False
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(connection_string=conn_str)
        _TELEMETRY_INITIALIZED = True
        logger.info("Azure Application Insights OpenTelemetry initialized for MYNDREX OpsPilot.")
        return True
    except Exception as exc:
        logger.warning("Application Insights init skipped: %s", exc)
        return False


def track_agent_event(event_name: str, properties: dict[str, Any]) -> None:
    logger.info("myndrex_event=%s properties=%s", event_name, properties)
