# Assessment Brief & Requirements Checklist — Myndrex AI (ERP Software Engineer)

> **Brief Status (Updated Thu 17 Dec 2026, 5:10 PM Dubai / GST):**
> - Phone call completed at **3:52 PM Dubai time** on Thu 17 Dec 2026: **18-hour assessment window**, **in-person office presentation on Fri 18 Dec 2026 at 10:00 AM Dubai time**, and **any tool allowed**.
> - Follow-up sent via WhatsApp at **~5:08 PM Dubai time** requesting the written brief and office location pin.
> - **Execution Strategy:** Per engineering plan, we have frozen a **modular, production-grade UAE ERP + Cited AI Agent vertical slice** aligned 1:1 with Myndrex's published ERP Software Engineer specification and five core agent principles. The policy vault, data adapters, and workflow cases are decoupled so any additional prompt details from Myndrex can be plugged in cleanly without re-architecting.

---

## 1. Drop-In Slot (For Written Brief / Office Pin Update)

```text
Received via:            Phone call (3:52 PM GST) + WhatsApp follow-up sent (5:08 PM GST)
Deadline stated:         Fri 18 Dec 2026, 10:00 AM Dubai time (18-hour window)
Submission method:       In-person live demo & presentation + GitHub repository
Office address:          Pending WhatsApp confirmation (Dubai, UAE)
Presentation length:     10-minute presentation & live demo + 5-minute Q&A (adaptable to 45 min)
Tools policy:            Any tool allowed ("use any tool needed, up to you")
```

---

## 2. Extracted Requirements Checklist (Phase 1 Freeze)

| # | Requirement Area | Concrete Specification | Target Module / Deliverable |
|---|---|---|---|
| R1 | **Business Process** | UAE multi-department ERP operations: **(A) Finance & Procurement** (3-way match of Vendor Invoices against Purchase Orders, Goods Receipts, Inventory, and 5% UAE VAT/TRN rules) and **(B) HR & Operations** (employee allowance / leave policy requests). | `src/erp/`, `data/seed_synthetic.py` |
| R2 | **Every Line Cited to Source** | Agent retrieves company SOP clauses and ERP records; every finding and recommendation line carries `[doc_id, clause_id, source_file, line_range, exact_quote]`, checked by a deterministic **Citation Verifier** before output is accepted. | `src/agent/retriever.py`, `src/agent/verifier.py` |
| R3 | **Stops Where Rule Is Silent** | When no approved company rule covers a scenario (e.g., foreign-currency emergency customs duty waiver without contract addendum, or overseas remote-work sabbatical), the agent **refuses to guess**, emits `ESCALATED_RULE_SILENT`, cites which documents were searched, and routes to a Senior Approver. | `src/agent/engine.py` |
| R4 | **Human Approval Gate** | Zero direct ERP mutations by the agent. Every write action (`POST_INVOICE_TO_LEDGER`, `PLACE_DISCREPANCY_HOLD`, `CREATE_REORDER_PO`, `APPROVE_HR_REQUEST`) enters an idempotent `PENDING_APPROVAL` queue showing before/after state diff. Only an authenticated/named human sign-off commits the ERP transaction. | `src/erp/approvals.py` |
| R5 | **Immutable Audit Trail** | Every read, retrieval, citation, escalation, proposal, approval/rejection signature, and ERP ledger mutation is recorded in an append-only SHA-256 hash-chained audit table (`prev_hash -> entry_hash`) with live integrity verification. | `src/erp/audit.py` |
| R6 | **Synthetic Data Only** | 100% synthetic UAE companies, TRNs, POs, Goods Receipts, Invoices, Inventory SKUs, HR requests, and Markdown SOP documents — zero real personal or client data. | `data/policies/*.md`, `data/seed_synthetic.py` |
| R7 | **Tests & AI Evaluations** | Automated `pytest` unit + API integration suite PLUS a reproducible AI evaluation runner (`evals/run_evals.py`) measuring citation precision, rule-silence recall, error detection rate, and zero unapproved ERP writes. | `tests/`, `evals/run_evals.py` |
| R8 | **Four Business Impact Numbers** | Live telemetry tracking Myndrex's four engagement metrics on the synthetic workload: **(1) Time per case**, **(2) Errors caught**, **(3) Items cleared**, and **(4) Hours returned** (with transparent calculation formulas). | `src/erp/metrics.py`, Web UI |
| R9 | **One-Command Local & Offline Run** | Zero-friction local startup (`./run.sh`) with zero external network/CDN requirement so the live office demo runs reliably even without internet access. | `run.sh`, `README.md`, `.env.example` |
| R10 | **Executive Presentation & Backup** | Crisp slide deck, step-by-step `docs/DEMO_SCRIPT.md`, screenshots, and offline backup walkthrough ready for Friday 10:00 AM. | `presentation/`, `docs/DEMO_SCRIPT.md` |

---

## 3. Flagged Ambiguities & Engineering Decisions

1. **Written domain prompt still pending via WhatsApp:**
   - *Mitigation:* Built a **domain-agnostic Agent + Policy RAG + Approval + Hash-Chained Audit kernel** paired with two concrete UAE ERP workflows (**Procurement/Finance 3-Way Invoice Match** + **HR Policy Desk**). If Myndrex specifies a narrower workflow (e.g., CRM quotation approval or inventory write-off), adding a new SOP file in `data/policies/` and a handler takes `<20 minutes`.
2. **Office Wi-Fi / LLM API key availability during live presentation:**
   - *Mitigation:* Implemented **Dual-Mode Agent Execution**:
     - **Offline Deterministic + Hybrid RAG Mode (Default):** Runs 100% locally in `<100 ms` with deterministic TF-IDF/BM25 clause retrieval, exact rule evaluation, and verified verbatim citations.
     - **Optional Live LLM Mode (`OPENAI_API_KEY` / `AZURE_OPENAI_API_KEY` / `GEMINI_API_KEY`):** Uses LLM reasoning over retrieved clauses while still passing every output through the mandatory **Citation Verifier** and **Human Approval Gate**.
3. **Database portability:**
   - *Mitigation:* Uses SQLite (`data/myndrex_erp.db`) out of the box for instant one-command execution on macOS/Linux, with clean SQL schema compatible with PostgreSQL (`DATABASE_URL`) for production UAE on-prem / UAE cloud deployments.
