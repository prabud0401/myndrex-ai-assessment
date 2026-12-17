# MYNDREX OpsPilot — AI-Powered UAE ERP Control Plane

**Candidate:** Prabudeva Udayasooriyan · BSc (Hons) Computer Science · Dubai, UAE  
**Target Role:** ERP Software Engineer — Myndrex Artificial Intelligence Developing Services (`myndrex.ai`)  
**Live Azure UAE North Demo (HTTPS):** https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io  
**Links:** [Portfolio](https://prabud0401.github.io/) · [GitHub](https://github.com/prabud0401) · [LinkedIn](https://www.linkedin.com/in/prabudeva-udayasooriyan-1484b7263)

> **"The agents work. Your people lead."**  
> A self-contained, offline-ready UAE ERP vertical slice demonstrating a governed AI agent across **Finance & Procurement (3-Way Invoice Match + 5% UAE VAT/TRN Control)**, **Supply Chain (Inventory Replenishment)**, and **HR Operations (Policy Reimbursements)**.

---

## Core Principles Enforced in Code

| Principle | Architectural Implementation |
|---|---|
| **1. Every line cited to its source** | Every agent finding attaches `[doc_id, clause_id, source_file, line_start..line_end, quote]`. `src/agent/verifier.py` reloads the raw Markdown SOP from disk and verifies the verbatim substring inside the exact line span — blocking any unverified output with `CitationVerificationError`. |
| **2. Stops where the rule is silent** | When no company rule covers a scenario (e.g., EUR split-shipment customs duty waiver without signed addendum, or overseas sabbatical tax equalisation), the agent halts with `ESCALATED_RULE_SILENT`, lists all searched SOPs, creates **zero** proposals/writes, and routes to leadership. |
| **3. Nothing goes out unless a person approved it** | The agent has read-only access to ERP ledgers. Every mutation enters an idempotent `ApprovalProposal` queue (`PENDING_APPROVAL`) with before/after state diff and HTTP `409 Conflict` double-submit protection. Only explicit human sign-off commits to `ledger_entries` or `purchase_orders`. |
| **4. Immutable tamper-evident audit trail** | Every read, retrieval, citation, escalation, approval, and ERP write is recorded in `audit_events` with a genesis-linked **SHA-256 hash chain** (`prev_hash -> entry_hash`), protected at the database layer by SQLite `BEFORE UPDATE` and `BEFORE DELETE` immutability triggers. |
| **5. Synthetic data & UAE data residency** | 100% synthetic UAE suppliers, TRNs, POs, GRNs, SKUs, HR claims, and SOPs. Runs **100% offline** with zero mandatory cloud calls or external CDN assets, and supports optional UAE-region (`uaenorth`) LLM endpoints via `.env`. |

---

## One-Command Quick Start (macOS / Linux)

```bash
./run.sh
```

Then open **`http://127.0.0.1:8000`** in your browser (API OpenAPI docs available at `http://127.0.0.1:8000/docs`).

*(Optional: copy `.env.example` to `.env` to configure `PORT`, `DATABASE_PATH`, or optional LLM keys. Zero API keys are required for full deterministic offline execution.)*

---

## Architecture Overview

```mermaid
flowchart LR
  UI["Executive Web UI\n(Offline-Ready SPA)"] --> API["FastAPI ERP & Agent API\n(Python 3.12)"]
  API --> RET["Hybrid Policy Retriever\n(4 UAE SOPs, 14 Clauses)"]
  RET --> POL[("Policy Vault\ndata/policies/*.md")]
  API --> VER["Deterministic Citation\n& Silence Verifier"]
  VER -->|Covered & Cited| APQ["Idempotent Approval Queue\n(HTTP 409 Double-Submit Guard)"]
  VER -->|Rule Silent| AUD["SHA-256 Hash-Chained\nImmutable Audit Ledger"]
  APQ -->|Human Sign-Off| DB[("ERP Relational DB\nSQLite / PostgreSQL")]
  APQ --> AUD
```

Full architectural design, data model, and API contracts: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Verified Test & AI Evaluation Results (Real Runs)

Run the automated tests and reproducible AI evaluation suite locally:

```bash
uv run --python 3.12 pytest -v
uv run --python 3.12 python evals/run_evals.py
```

**Measured Output (`evals/latest_eval_report.json`):**

| Check / Metric | Measured Result |
|---|---|
| Automated Unit & API Integration Tests (`pytest`) | **17 / 17 passed (100%)** in `0.74s` |
| AI Governance Evaluation Scenarios (`evals/run_evals.py`) | **10 / 10 passed (100.0%)** |
| Line-Level Citation Verifiability (Disk Span Check) | **42 / 42 finding lines (100.0%)** |
| Adversarial Hallucination Quote Injection | **Blocked (`CitationVerificationError`)** |
| Unapproved ERP Ledger / PO Writes | **0 / 10 (Target: 0)** |
| SHA-256 Audit Chain Integrity & Immutability Triggers | **Valid (SQLite + Azure PostgreSQL `BEFORE UPDATE/DELETE` triggers)** |
| Live Azure UAE North Deployment (`rg-myndrex-opspilot-uaenorth`) | **5 / 5 Active:** AI Foundry (`gpt-4.1-mini`), Container Apps (HTTPS), PostgreSQL Flexible Server (B1ms), Key Vault (Managed Identity), Blob Storage + App Insights |

---

## Four Business Impact Numbers (Measured on Synthetic 8-Case Batch)

- **Time per case:** `45.0s` assisted (`<1 ms` agent + `45s` human sign-off) vs `14.6 min` (`877.5s`) documented manual SOP & 3-way match baseline.
- **Errors caught:** `4` compliance/tax/fraud errors blocked before ledger posting (+8.16% PO unit price overcharge, 15-digit UAE TRN mismatch, 8.5% vs 5.0% UAE VAT overcharge, and duplicate invoice submission).
- **Items cleared:** `8 / 8` synthetic cases triaged (`6` routed to human approval queue, `2` safely halted on rule silence).
- **Hours returned:** `1.85 hrs` on the 8-case synthetic batch (**~92.5 hours/month** projected at 400 cases/month using transparent formula `sum(manual_baseline_s - (agent_s + 45s_human_review)) / 3600`).

---

## Repository Structure

```text
├── run.sh                              # One-command local startup
├── pyproject.toml                      # Python 3.12 dependencies (FastAPI, Pydantic, Pytest)
├── .env.example                        # Safe environment template (no secrets)
├── data/policies/                      # 4 line-numbered synthetic UAE SOP documents
│   ├── PROC-SOP-01.md                  # Procurement 3-way match, 2% cap & inventory reorder
│   ├── FIN-VAT-02.md                   # UAE 15-digit TRN, 5% VAT & duplicate invoice control
│   ├── HR-POL-03.md                    # UAE airfare & ergonomic allowances + silent scope
│   └── DOA-MATRIX-04.md                # Delegation of authority & human-in-the-loop charter
├── src/
│   ├── main.py                         # FastAPI REST API + offline UI server
│   ├── db.py                           # SQLite/PostgreSQL schema + audit immutability triggers
│   ├── seed.py                         # 100% synthetic UAE ERP dataset (8 multi-dept cases)
│   ├── models.py                       # Strict Pydantic contracts
│   ├── agent/                          # Policy retriever, Citation Verifier, Governed Engine
│   ├── erp/                            # Idempotent approval gate, SHA-256 audit, 4-number metrics
│   └── static/                         # Zero-CDN offline Executive Web UI
├── tests/test_erp_agent.py             # 16 unit + API integration tests
├── evals/run_evals.py                  # 10-scenario AI governance evaluation harness
├── docs/
│   ├── ARCHITECTURE.md                 # System design, Mermaid diagrams, data model, trade-offs
│   └── DEMO_SCRIPT.md                  # Step-by-step 6-minute live demo script
└── presentation/                       # Executive slide deck & offline backup screenshots
```

---

## Limitations & Production Next Steps

1. **Identity & RBAC:** Current demo uses selectable actor/approver roles; production deployment integrates Azure Entra ID (OIDC/SSO + MFA) and PostgreSQL Row-Level Security (RLS).
2. **Document Ingestion:** Policy SOPs are clean Markdown; production adds Azure AI Document Intelligence OCR with bounding-box citations for scanned Arabic/English supplier PDFs.
3. **Beside-ERP Connectors:** Adapter interfaces ready to connect alongside SAP OData, Odoo XML-RPC, Oracle Fusion, or Salesforce REST APIs while keeping all data resident in UAE cloud (`uaenorth`) or client on-prem servers.
