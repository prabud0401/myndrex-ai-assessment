# Architecture Specification — MYNDREX OpsPilot (AI-Powered UAE ERP Control Plane)

## 1. Problem & Scope

UAE mid-market and enterprise operations teams (Finance, Procurement, Inventory, and HR) spend hours manually cross-checking incoming **vendor invoices, goods receipts, purchase orders, stock levels, and employee policy requests** against multi-page company Standard Operating Procedures (SOPs) and UAE 5% VAT rules.

Generic LLM chatbots fail in ERP environments because they:
1. Hallucinate policy thresholds without citing exact clauses,
2. Guess when company policy is silent on an edge case,
3. Mutate financial or HR records without human sign-off or idempotency protection, and
4. Leave no verifiable audit trail of what was read, cited, and signed.

**MYNDREX OpsPilot** solves this as an **AI-native ERP vertical slice** built in Python (FastAPI + SQLite/PostgreSQL + Hybrid Document Retrieval + Executive Web UI) enforcing five non-negotiable architectural invariants:
- **Every line cited to its source** (verified against the underlying SOP markdown & ERP records).
- **Stops where the rule is silent** (explicit `ESCALATED_RULE_SILENT` state instead of guessing).
- **Nothing goes out unless a person approved it** (idempotent `ApprovalProposal` gate before any ledger, stock, or HR write).
- **Tamper-evident immutable audit trail** (append-only SHA-256 hash chain recording who asked, what was read, what was cited, and who signed).
- **100% synthetic UAE data & offline-ready execution** (zero external CDN or mandatory cloud dependency).

---

## 2. System Architecture

```mermaid
flowchart LR
  subgraph Client["Executive Web UI (Offline-Ready SPA)"]
    DASH["4-Metric Impact Bar\n(Time, Errors, Cleared, Hours)"]
    WORK["ERP Operations Inbox\n(Finance / Procurement / HR)"]
    CITE["Cited Agent Brief\n& Clause Inspector"]
    GATE["Human Approval Queue\n(Approve & Sign / Reject)"]
    AUDUI["SHA-256 Audit Ledger\n& Chain Verifier"]
  end

  subgraph API["FastAPI ERP & Agent Backend (Python 3.12)"]
    REST["REST API Routers\n(/api/cases, /api/agent,\n/api/approvals, /api/audit)"]
    ENG["Governed Agent Engine\n(Deterministic + Optional LLM)"]
    RET["Hybrid Policy Retriever\n(Clause Index + Exact Line Spans)"]
    VER["Citation & Silence Verifier\n(Substring + Line-Range Guard)"]
    APP["Idempotent Approval Service\n(Double-Submit Lock)"]
    AUDSVC["Append-Only Audit Service\n(SHA-256 prev_hash -> entry_hash)"]
  end

  subgraph Storage["Local UAE-Resident Persistence"]
    POL[("Policy Vault\ndata/policies/*.md")]
    DB[("ERP Relational DB\nSQLite / PostgreSQL")]
  end

  WORK --> REST
  REST --> ENG
  ENG --> RET
  RET --> POL
  ENG --> DB
  ENG --> VER
  VER -->|Rule Found & Citations Verified| APP
  VER -->|Rule Silent / Uncovered Edge Case| AUDSVC
  APP --> GATE
  GATE -->|Human Sign-Off| APP
  APP -->|Commit ERP Transaction| DB
  APP --> AUDSVC
  AUDSVC --> DB
  DB --> DASH
  DB --> CITE
  DB --> AUDUI
```

---

## 3. Agent Decision & Governance Flow

```mermaid
sequenceDiagram
  participant Op as Operations User
  participant API as FastAPI Backend
  participant Ret as Policy Retriever
  participant Ver as Citation & Silence Verifier
  participant Q as Approval Queue
  participant App as Human Approver
  participant DB as ERP Ledger & Audit Chain

  Op->>API: POST /api/cases/{case_id}/evaluate (actor)
  API->>DB: Append AuditEvent(CASE_EVALUATION_STARTED)
  API->>DB: Read ERP records (PO, GRN, Vendor TRN, Stock, HR Balance)
  API->>Ret: Retrieve matching SOP clauses with file + line spans
  API->>Ver: Evaluate rules + verify every line has verbatim source quote
  alt Policy is silent on scenario
    Ver-->>API: Status = ESCALATED_RULE_SILENT (lists searched docs & rule gap)
    API->>DB: Update case -> ESCALATED_RULE_SILENT (zero ERP mutation)
    API->>DB: Append AuditEvent(RULE_SILENCE_ESCALATED)
  else Policy covers scenario (Pass or Compliance Error Caught)
    Ver-->>API: Verified Cited Findings + Proposed ERP Action
    API->>Q: Create ApprovalProposal(PENDING_APPROVAL, idempotency_key)
    API->>DB: Append AuditEvent(PROPOSAL_CREATED)
    App->>API: POST /api/approvals/{proposal_id}/decide (APPROVE/REJECT, signer)
    API->>DB: Commit ERP Ledger / Invoice / HR / Stock update atomically
    API->>DB: Append AuditEvent(HUMAN_DECISION_RECORDED + ERP_COMMITTED)
  end
```

---

## 4. Relational Data Model

All tables are managed in `src/db.py` (SQLite default at `data/myndrex_erp.db`; swappable to PostgreSQL via `DATABASE_URL`):

1. **`vendors`** — `id`, `code`, `name`, `trn` (15-digit UAE Tax Registration Number), `status` (`APPROVED`, `SUSPENDED`), `currency`, `payment_terms_days`.
2. **`inventory_items`** — `sku`, `name`, `category`, `unit_cost_aed`, `on_hand_qty`, `reorder_point_qty`, `warehouse_location`.
3. **`purchase_orders`** — `po_number`, `vendor_id`, `department`, `ordered_qty`, `sku`, `agreed_unit_price_aed`, `subtotal_aed`, `vat_aed`, `total_aed`, `status`.
4. **`goods_receipts`** — `grn_number`, `po_number`, `received_qty`, `damaged_qty`, `received_date`, `inspected_by`.
5. **`erp_cases`** — Unified operational work items across departments:
   - `case_id`, `case_type` (`VENDOR_INVOICE`, `HR_POLICY_REQUEST`, `INVENTORY_REORDER`), `department` (`Finance & Procurement`, `HR & Operations`, `Supply Chain`), `title`, `submitted_by`, `amount_aed`, `vat_aed`, `currency`, `payload_json` (invoice lines, PO ref, TRN, or HR request fields), `status` (`OPEN`, `PENDING_APPROVAL`, `APPROVED_POSTED`, `HOLD_FLAGGED`, `REJECTED`, `ESCALATED_RULE_SILENT`), `manual_baseline_seconds`, `processing_ms`, `errors_caught_count`, `created_at`, `updated_at`.
6. **`ledger_entries`** — Committed financial / operational postings created **only** after human approval (`entry_id`, `case_id`, `proposal_id`, `entry_type`, `account_code`, `amount_aed`, `vat_aed`, `narration`, `approved_by`, `posted_at`).
7. **`agent_runs`** — Complete structured record of each agent evaluation (`run_id`, `case_id`, `requested_by`, `mode`, `outcome`, `summary`, `findings_json`, `citations_json`, `searched_docs_json`, `rule_gap_reason`, `duration_ms`, `created_at`).
8. **`approval_proposals`** — Human-in-the-loop gate (`proposal_id`, `case_id`, `run_id`, `proposed_action`, `before_state_json`, `after_state_json`, `errors_caught_json`, `status`, `idempotency_key`, `decided_by`, `decided_role`, `decision_note`, `decided_at`, `created_at`).
9. **`audit_events`** — Immutable append-only log (`seq`, `event_id`, `timestamp`, `actor`, `actor_role`, `event_type`, `case_id`, `run_id`, `proposal_id`, `records_read_json`, `citations_json`, `payload_json`, `prev_hash`, `entry_hash`).

---

## 5. REST API Contract

| Method & Path | Purpose |
|---|---|
| `GET /api/health` | Health check, execution mode (`deterministic` / `llm_assisted`), DB & policy index status |
| `GET /api/dashboard` | Myndrex's 4 numbers (*time per case, errors caught, items cleared, hours returned*) + department breakdown + ERP state counts |
| `GET /api/policies` | List indexed company SOP documents and exact line-numbered clauses |
| `GET /api/erp/snapshot` | Live view of ERP tables (`vendors`, `purchase_orders`, `goods_receipts`, `inventory_items`, `ledger_entries`) |
| `GET /api/cases` | List all operational cases (filterable by `status` and `department`) |
| `GET /api/cases/{case_id}` | Full case detail including linked ERP records, latest agent run, citations, and pending/decided approval proposal |
| `POST /api/cases` | Submit a new synthetic operational case (invoice, HR request, or custom edge case during live Q&A) |
| `POST /api/cases/{case_id}/evaluate` | Run the Governed AI Agent on a case (retrieves SOPs, verifies citations, routes to Approval Queue or Rule-Silent Escalation) |
| `POST /api/cases/evaluate-all` | Batch-evaluate all open synthetic cases to populate live dashboard telemetry |
| `GET /api/approvals` | List pending and historical human approval proposals |
| `POST /api/approvals/{proposal_id}/decide` | Human `APPROVE` or `REJECT` with signer name, role, note, and double-submit protection |
| `GET /api/audit` | List append-only audit trail entries with full provenance |
| `GET /api/audit/verify` | Recompute every SHA-256 link (`prev_hash -> entry_hash`) to verify zero tampering |
| `POST /api/demo/reset` | Reset database cleanly back to initial synthetic seed state for repeatable live demos |

---

## 6. How Each Myndrex Principle Is Enforced in Code

1. **Every Line Cited to Its Source (`src/agent/verifier.py`):**
   - Policy files in `data/policies/*.md` are parsed with exact 1-based line numbers (`line_start`, `line_end`) and clause IDs.
   - Every finding line produced by the agent must attach at least one `Citation(doc_id, clause_id, source_file, line_start, line_end, quote)`.
   - `verify_citations()` reloads the raw file from disk and asserts `quote in raw_lines[line_start:line_end]`. Any unverified quote raises a `CitationVerificationError` and blocks proposal creation.
2. **Stops Where the Rule Is Silent (`src/agent/engine.py`):**
   - Explicit coverage checks test whether retrieved SOP clauses govern the case's currency, contract exception type, request category, and delegation tier.
   - When no clause authorizes or forbids the specific scenario (e.g., *EUR split-shipment customs duty waiver without signed addendum* or *overseas remote work sabbatical*), the engine immediately halts, emits `ESCALATED_RULE_SILENT`, records every document searched, and creates **zero** approval proposals or ERP writes.
3. **Human Approval Gate & Idempotency (`src/erp/approvals.py`):**
   - The agent module has **read-only** access to ERP master/transactional tables.
   - Only `decide_approval()` inside a single database transaction can transition `ApprovalProposal.status` from `PENDING_APPROVAL` to `APPROVED` or `REJECTED` and write to `ledger_entries` / `inventory_items` / `erp_cases`.
   - Re-submitting an already-decided proposal returns HTTP `409 Conflict` (double-submit protection).
4. **Immutable Audit Trail (`src/erp/audit.py`):**
   - Every event computes `SHA-256(canonical_json(seq, timestamp, actor, event_type, case_id, records_read, citations, payload, prev_hash))`.
   - No `UPDATE` or `DELETE` endpoint exists on `audit_events`, and SQLite triggers explicitly block `UPDATE` and `DELETE` on `audit_events` at the database layer.

---

## 7. Must-Have Core vs. Scope Cuts (18-Hour Discipline)

### Must-Have Core (In Scope & Built)
- Multi-department synthetic UAE ERP dataset (8 realistic cases covering clean 3-way match, VAT/TRN error, PO price over-tolerance error, duplicate invoice fraud catch, clean HR annual travel claim, low-stock reorder, and 2 rule-silent edge cases).
- Line-numbered Markdown Policy Vault (`PROC-SOP-01`, `FIN-VAT-02`, `HR-POL-03`, `DOA-MATRIX-04`) + deterministic Hybrid Retriever + Citation Verifier.
- Human Approval Queue with before/after diff, signer attribution, and HTTP 409 double-submit protection.
- Database-enforced append-only SHA-256 Audit Ledger + live Integrity Verifier.
- Live Executive Web UI (offline-capable, zero Node build dependency) displaying Myndrex's 4 engagement metrics, interactive case evaluation, clickable source-line citations, one-click human sign-off, custom case creator for Q&A, and demo reset.
- Automated `pytest` suite + reproducible `evals/run_evals.py` scorecard.

### Explicit Scope Cuts (Documented for "Next Steps" Slide)
- Multi-tenant SSO / OAuth2 (replaced by explicit actor/role selection in UI + documented Azure Entra ID / OIDC production design).
- External OCR / PDF layout parsing (SOPs are clean line-numbered Markdown; production integration path uses Azure AI Document Intelligence as used in prior hotel-group production systems).
- External ERP connectors (Odoo XML-RPC / SAP OData / Salesforce REST adapter interfaces documented for "Beside ERP" deployment).

---

## 8. Security & UAE Data Residency

- **Zero data egress by default:** Default deterministic engine + SQLite DB + self-contained UI assets run 100% on-device / on-premises with zero outbound network calls.
- **UAE Cloud Ready:** When LLM synthesis is enabled, supports UAE North (`uaenorth`, Dubai) Azure OpenAI endpoints via `.env` variables (`AZURE_OPENAI_ENDPOINT`), never hardcoded or committed.
- **Database immutability:** SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers on `audit_events` enforce `RAISE(ABORT, 'audit_events table is immutable')`.
