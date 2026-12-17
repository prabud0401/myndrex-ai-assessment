from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from src.db import BASE_DIR
from src.models import Citation

POLICY_DIR = BASE_DIR / "data" / "policies"
HEADING_RE = re.compile(r"^##\s+\[(?P<clause_id>[^\]]+)\]\s+(?P<title>.+)$")
TOKEN_RE = re.compile(r"[a-z0-9_§.%]+")


@dataclass(frozen=True)
class PolicyClause:
    doc_id: str
    doc_title: str
    clause_id: str
    clause_title: str
    source_file: str
    line_start: int
    line_end: int
    body_lines: tuple[tuple[int, str], ...]

    @property
    def full_text(self) -> str:
        return " ".join(text.strip() for _, text in self.body_lines if text.strip())


class PolicyVaultRetriever:
    """Indexes line-numbered Markdown company SOPs and retrieves exact cited spans."""

    def __init__(self, policy_dir: Path | None = None) -> None:
        self.policy_dir = policy_dir or POLICY_DIR
        self.clauses: list[PolicyClause] = []
        self.by_clause_id: dict[str, PolicyClause] = {}
        self.documents: list[dict[str, object]] = []
        self._idf: dict[str, float] = {}
        self._clause_tokens: list[dict[str, int]] = []
        self.reload()

    def reload(self) -> None:
        self.clauses.clear()
        self.by_clause_id.clear()
        self.documents.clear()
        self._clause_tokens.clear()

        md_files = sorted(self.policy_dir.glob("*.md"))
        for md_path in md_files:
            raw_text = md_path.read_text(encoding="utf-8")
            lines = raw_text.splitlines()
            doc_id = md_path.stem
            doc_title = lines[0].lstrip("# ").strip() if lines else doc_id
            rel_path = str(md_path.relative_to(BASE_DIR))

            doc_clauses: list[PolicyClause] = []
            current_id: str | None = None
            current_title: str | None = None
            current_start = 1
            current_body: list[tuple[int, str]] = []

            for idx, line in enumerate(lines, start=1):
                match = HEADING_RE.match(line.strip())
                if match:
                    if current_id and current_title:
                        clause = PolicyClause(
                            doc_id=doc_id,
                            doc_title=doc_title,
                            clause_id=current_id,
                            clause_title=current_title,
                            source_file=rel_path,
                            line_start=current_start,
                            line_end=idx - 1,
                            body_lines=tuple(current_body),
                        )
                        self._register_clause(clause)
                        doc_clauses.append(clause)
                    current_id = match.group("clause_id").strip()
                    current_title = match.group("title").strip()
                    current_start = idx
                    current_body = []
                elif current_id is not None:
                    current_body.append((idx, line))

            if current_id and current_title:
                clause = PolicyClause(
                    doc_id=doc_id,
                    doc_title=doc_title,
                    clause_id=current_id,
                    clause_title=current_title,
                    source_file=rel_path,
                    line_start=current_start,
                    line_end=len(lines),
                    body_lines=tuple(current_body),
                )
                self._register_clause(clause)
                doc_clauses.append(clause)

            self.documents.append(
                {
                    "doc_id": doc_id,
                    "doc_title": doc_title,
                    "source_file": rel_path,
                    "line_count": len(lines),
                    "clauses_count": len(doc_clauses),
                    "lines": [
                        {"line_number": i, "text": txt}
                        for i, txt in enumerate(lines, start=1)
                    ],
                }
            )

        self._build_idf()

    def _register_clause(self, clause: PolicyClause) -> None:
        self.clauses.append(clause)
        self.by_clause_id[clause.clause_id] = clause
        tokens = TOKEN_RE.findall(
            f"{clause.clause_id} {clause.clause_title} {clause.full_text}".lower()
        )
        counts: dict[str, int] = {}
        for tok in tokens:
            counts[tok] = counts.get(tok, 0) + 1
        self._clause_tokens.append(counts)

    def _build_idf(self) -> None:
        n_docs = max(len(self.clauses), 1)
        df: dict[str, int] = {}
        for counts in self._clause_tokens:
            for tok in counts:
                df[tok] = df.get(tok, 0) + 1
        self._idf = {
            tok: math.log((n_docs + 1) / (freq + 1)) + 1.0 for tok, freq in df.items()
        }

    def list_searched_files(self) -> list[str]:
        return [str(d["source_file"]) for d in self.documents]

    def search(self, query: str, top_k: int = 5) -> list[PolicyClause]:
        q_tokens = TOKEN_RE.findall(query.lower())
        scored: list[tuple[float, int, PolicyClause]] = []
        for idx, clause in enumerate(self.clauses):
            counts = self._clause_tokens[idx]
            score = 0.0
            for tok in q_tokens:
                if tok in counts:
                    score += (1.0 + math.log(counts[tok])) * self._idf.get(tok, 1.0)
            if score > 0:
                scored.append((score, -idx, clause))
        scored.sort(reverse=True)
        return [item[2] for item in scored[:top_k]]

    def cite(self, clause_id: str, keyword_hint: str | None = None) -> Citation:
        if clause_id not in self.by_clause_id:
            raise KeyError(f"Unknown policy clause_id: {clause_id}")
        clause = self.by_clause_id[clause_id]
        non_empty = [(ln, txt.strip()) for ln, txt in clause.body_lines if txt.strip()]
        if not non_empty:
            raise ValueError(f"Clause {clause_id} has no body lines to cite")

        chosen_line_no, chosen_line = non_empty[0]
        if keyword_hint:
            hint_lower = keyword_hint.lower()
            for ln, txt in non_empty:
                if hint_lower in txt.lower():
                    chosen_line_no, chosen_line = ln, txt
                    break

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chosen_line) if s.strip()]
        quote = chosen_line
        if keyword_hint and sentences:
            for s in sentences:
                if keyword_hint.lower() in s.lower():
                    quote = s
                    break
        elif sentences:
            quote = sentences[0]

        return Citation(
            doc_id=clause.doc_id,
            clause_id=clause.clause_id,
            clause_title=clause.clause_title,
            source_file=clause.source_file,
            line_start=chosen_line_no,
            line_end=chosen_line_no,
            quote=quote,
        )


_DEFAULT_RETRIEVER: PolicyVaultRetriever | None = None


def get_retriever() -> PolicyVaultRetriever:
    global _DEFAULT_RETRIEVER
    if _DEFAULT_RETRIEVER is None:
        _DEFAULT_RETRIEVER = PolicyVaultRetriever()
    return _DEFAULT_RETRIEVER
