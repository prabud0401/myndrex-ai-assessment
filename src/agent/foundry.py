from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class FoundryConfig:
    endpoint: str
    api_key: str
    deployment: str
    api_version: str


def get_foundry_config() -> FoundryConfig | None:
    endpoint = (
        os.environ.get("AZURE_AI_FOUNDRY_ENDPOINT")
        or os.environ.get("AZURE_OPENAI_ENDPOINT")
        or ""
    ).strip()
    api_key = (
        os.environ.get("AZURE_AI_FOUNDRY_API_KEY")
        or os.environ.get("AZURE_OPENAI_API_KEY")
        or ""
    ).strip()
    deployment = (
        os.environ.get("AZURE_AI_FOUNDRY_DEPLOYMENT")
        or os.environ.get("AZURE_OPENAI_DEPLOYMENT")
        or ""
    ).strip()
    api_version = (
        os.environ.get("AZURE_AI_FOUNDRY_API_VERSION")
        or os.environ.get("AZURE_OPENAI_API_VERSION")
        or "2024-10-21"
    ).strip()
    if endpoint and api_key and deployment:
        return FoundryConfig(
            endpoint=endpoint.rstrip("/"),
            api_key=api_key,
            deployment=deployment,
            api_version=api_version,
        )
    return None


def _build_chat_url(cfg: FoundryConfig) -> str:
    ep = cfg.endpoint
    if "/chat/completions" in ep:
        return ep
    if ".services.ai.azure.com" in ep and "/models" in ep:
        return f"{ep}/chat/completions?api-version={cfg.api_version}"
    return f"{ep}/openai/deployments/{cfg.deployment}/chat/completions?api-version={cfg.api_version}"


def synthesize_governed_summary(
    *,
    case_id: str,
    case_title: str,
    outcome: str,
    proposed_action: str | None,
    required_approver_role: str,
    errors_caught: list[str],
    rule_gap_reason: str | None,
    findings_payload: list[dict[str, Any]],
    fallback_summary: str,
) -> tuple[str, str, dict[str, Any]]:
    """
    Calls Azure AI Foundry / Azure OpenAI to generate an executive UAE ERP audit summary
    strictly grounded in the deterministic verified findings & SOP citations.
    Falls back cleanly to deterministic offline mode if env vars are unset or network fails.
    """
    cfg = get_foundry_config()
    if not cfg:
        return fallback_summary, "deterministic_offline", {"foundry_used": False, "reason": "not_configured"}

    url = _build_chat_url(cfg)
    system_prompt = (
        "You are MYNDREX OpsPilot, a governed UAE ERP audit assistant. "
        "Summarize ONLY the verified findings and verbatim SOP citations provided below in 2 crisp executive sentences. "
        "NEVER invent policies, amounts, or clause IDs. "
        "If outcome is ESCALATED_RULE_SILENT, clearly state that company policy is silent and zero ERP writes were performed. "
        "Respond with JSON: {\"executive_summary\": \"...\"}."
    )
    user_payload = {
        "case_id": case_id,
        "case_title": case_title,
        "outcome": outcome,
        "proposed_action": proposed_action,
        "required_approver_role": required_approver_role,
        "errors_caught": errors_caught,
        "rule_gap_reason": rule_gap_reason,
        "verified_findings": [
            {
                "check": f["check_name"],
                "status": f["status"],
                "statement": f["statement"],
                "clauses": [c["clause_id"] for c in f["citations"]],
            }
            for f in findings_payload
        ],
    }

    body: dict[str, Any] = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload)},
        ],
        "temperature": 0.0,
        "max_tokens": 220,
        "response_format": {"type": "json_object"},
    }
    if ".services.ai.azure.com" in cfg.endpoint and "/models" in cfg.endpoint:
        body["model"] = cfg.deployment

    headers = {
        "Content-Type": "application/json",
        "api-key": cfg.api_key,
    }

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        raw_content = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw_content)
        summary_text = str(parsed.get("executive_summary", "")).strip()
        if len(summary_text) < 20:
            raise ValueError("Foundry returned empty executive_summary")
        usage = data.get("usage") or {}
        return (
            summary_text,
            "azure_ai_foundry_live",
            {
                "foundry_used": True,
                "deployment": cfg.deployment,
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
            },
        )
    except Exception as exc:
        return (
            fallback_summary,
            "deterministic_offline",
            {
                "foundry_used": False,
                "fallback_reason": f"{type(exc).__name__}: {str(exc)[:140]}",
            },
        )
