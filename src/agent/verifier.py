from __future__ import annotations

from pathlib import Path
from src.db import BASE_DIR
from src.models import Citation, FindingLine


class CitationVerificationError(ValueError):
    """Raised when any agent finding line lacks a verified verbatim source quote."""


def verify_finding_citations(
    findings: list[FindingLine], *, base_dir: Path | None = None
) -> list[Citation]:
    """
    Deterministic guardrail enforcing Myndrex Principle #1:
    'Every line cited to its source.'

    Verifies that:
    1. At least one finding exists.
    2. Every single finding line attaches >= 1 Citation.
    3. Every Citation points to an existing document on disk, a valid 1-based line range,
       and contains a verbatim substring (>= 15 chars) literally present in those exact lines.
    """
    root = base_dir or BASE_DIR
    if not findings:
        raise CitationVerificationError("Agent output must contain at least one cited finding line.")

    deduped: dict[tuple[str, int, int, str], Citation] = {}

    for idx, finding in enumerate(findings, start=1):
        if not finding.citations:
            raise CitationVerificationError(
                f"Finding #{idx} ('{finding.check_name}') has zero citations."
            )
        for cit in finding.citations:
            quote_clean = cit.quote.strip()
            if len(quote_clean) < 15:
                raise CitationVerificationError(
                    f"Citation quote for {cit.clause_id} is too short to be verifiable."
                )
            file_path = root / cit.source_file
            if not file_path.exists():
                raise CitationVerificationError(
                    f"Cited source file does not exist: {cit.source_file}"
                )
            lines = file_path.read_text(encoding="utf-8").splitlines()
            if (
                cit.line_start < 1
                or cit.line_end < cit.line_start
                or cit.line_end > len(lines)
            ):
                raise CitationVerificationError(
                    f"Invalid line span L{cit.line_start}-L{cit.line_end} in {cit.source_file} "
                    f"(file has {len(lines)} lines)."
                )
            span_text = "\n".join(lines[cit.line_start - 1 : cit.line_end])
            if quote_clean not in span_text:
                raise CitationVerificationError(
                    f"Unverified quote in {cit.clause_id} ({cit.source_file}:L{cit.line_start}-L{cit.line_end}): "
                    f"verbatim quote not found in cited lines."
                )
            key = (cit.source_file, cit.line_start, cit.line_end, quote_clean)
            deduped[key] = cit

    return list(deduped.values())
