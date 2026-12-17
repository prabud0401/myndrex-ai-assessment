# Live Demo Script & Q&A Playbook — MYNDREX OpsPilot

**Target Timing:** 10 minutes total (3.5 min slides + 6 min live demo + 0.5 min close), followed by 5–10 min Q&A.  
**Live Azure UAE North HTTPS URL (Primary):** `https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io` (Azure Container Apps + Azure AI Foundry `gpt-4.1-mini` + Azure PostgreSQL Flexible Server + Key Vault Managed Identity + Blob Storage + App Insights — all in `uaenorth`, Dubai).  
**Zero-Wi-Fi Local Fallback URL:** `http://127.0.0.1:8000` (started via `./run.sh` — switches automatically to `Offline Deterministic Fallback` on SQLite).  
**Slide Deck:** Open `presentation/MYNDREX_OpsPilot_Deck.html` in Chrome/Safari full screen (arrow keys navigate; Print -> Save as PDF for backup).

---

## Pre-Flight Checklist (9:30 AM Friday Before Walking Into Myndrex)

- [ ] Run `./run.sh` in Terminal (`~/work/myndrex-ai-assessment`) and verify `http://127.0.0.1:8000` loads cleanly.
- [ ] Click **Reset Demo** in the top-right header so all 8 synthetic cases start in clean `OPEN` state.
- [ ] Open two browser tabs side by side:
  - Tab 1: `presentation/MYNDREX_OpsPilot_Deck.html` (Slides 1–10)
  - Tab 2: `http://127.0.0.1:8000` (Live MYNDREX OpsPilot app)
- [ ] Open one Terminal tab ready to run `uv run --python 3.12 pytest -v && uv run --python 3.12 python evals/run_evals.py`.
- [ ] Turn on Mac **Do Not Disturb** (no WhatsApp/Slack/email popups on projector!).
- [ ] Keep 2-minute QuickTime backup video + PDF export of the slide deck on Desktop and USB drive.

---

## 6-Minute Live Demo Walkthrough (Exact Clicks & Talking Points)

### Step 1 — Context & Clean State (30 sec)
- Show the top header and the **4 Engagement Metrics** bar (*Time Per Case, Errors Caught, Items Cleared, Hours Returned*).
- Say: *"This is MYNDREX OpsPilot running 100% locally on synthetic UAE data — 4 UAE vendors with 15-digit TRNs, POs, Goods Receipts, warehouse SKUs, and 4 line-numbered SOP policy files. Right now, zero ledger entries exist."*

### Step 2 — Happy Path + Verbatim Citations + Human Approval Gate (2 min)
1. Select **`CASE-2026-001`** (*Gulf Horizon IT — Invoice INV-GH-8841, AED 22,050 incl. 5% VAT*).
2. Click **`Run Cited AI Agent`**.
3. Point out:
   - Sub-millisecond evaluation + **8 verified verbatim citations**.
   - Click any blue citation link (e.g. `[FIN-VAT-02 §1.2] data/policies/FIN-VAT-02.md : L10-L10`) — the UI jumps straight into **Company Policy Vault** and highlights the exact line in yellow!
   - Switch back to **Operations Workbench** and show the **Before / After ERP State Diff**.
   - Click **ERP Ledger & Master Tables** briefly to prove **`ledger_entries` still has 0 rows** — *"The agent never writes to the ledger."*
4. Back in **Operations Workbench**, click **`Approve & Sign (Commit to ERP)`** as *Sarah Al Maktoum (Finance Controller)*.
5. Show the toast (`Committed to ledger_entries`), then click **`Test Double-Submit Guard (Expect HTTP 409)`** to show idempotency blocking double-postings (connect directly to your **SMPL** experience!).

### Step 3 — Compliance & Fraud Errors Caught Across Batch (1 min)
1. Click **`Evaluate All Open Cases`** in the top header.
2. Point to the top 4-card metrics bar jumping live:
   - **Time Per Case:** `45.0s vs 14.6m`
   - **Errors Caught:** `4`
   - **Hours Returned:** `1.85 hrs` on 8 cases (`~92.5 hrs/mo` @ 400 cases)
3. Briefly click **`CASE-2026-002`** (+8.16% PO price overcharge > 2% cap), **`CASE-2026-003`** (15-digit TRN mismatch + 8.5% VAT overcharge), and **`CASE-2026-004`** (duplicate invoice `INV-GH-8841` blocked).

### Step 4 — Rule-Silent Safe Stop (1 min 15 sec)
1. Click **`CASE-2026-005`** (*Al Noor Building Materials — EUR Split-Shipment Jebel Ali Customs Duty Waiver*).
2. Highlight the amber **SAFE STOP — POLICY IS SILENT** banner:
   - Shows exact `Rule Gap Detected`, lists all **4 SOP documents searched**, displays **`ZERO WRITES PERFORMED`**, and routes to **CFO / Legal Counsel**.
   - Mention **`CASE-2026-008`** (*HR Overseas Sabbatical Tax Equalisation*) does the exact same safe stop for HR Director.
3. Say: *"Instead of guessing or inventing a waiver rule, the agent halts cleanly and hands the file to leadership."*

### Step 5 — Tamper-Evident SHA-256 Audit Trail & Tests (1 min 15 sec)
1. Click **SHA-256 Audit Ledger** tab -> click **`Verify SHA-256 Audit Chain`** in the header -> show genesis-linked `prev_hash -> entry_hash`, actor, records read, and citations. Mention SQLite `BEFORE UPDATE` / `BEFORE DELETE` immutability triggers.
2. Switch to Terminal for 15 seconds and run:
   ```bash
   uv run --python 3.12 pytest -v && uv run --python 3.12 python evals/run_evals.py
   ```
   Show **`16/16 passed`** and **`10/10 evals passed (42/42 lines verified, hallucination blocked, 0 unapproved writes)`**.

### Step 6 — Optional Live Q&A Power Move (On Request)
- If they ask *"Is this hardcoded?"*, click **`+ Live Q&A Case Builder`**, load a preset (or type their custom invoice/exception), submit, and run the Cited AI Agent live!

---

## Tough Q&A Preparation (Mapped to Your Real Experience)

1. **Q: How do you prevent LLM hallucinations if you connect GPT-4o / Azure OpenAI / Gemini in production?**
   - *A:* *"Never trust the prompt alone. Here, `src/agent/verifier.py` enforces deterministic post-generation verification: every finding line must attach a verbatim quote and line span that literally exists in the source file on disk, or `CitationVerificationError` blocks it before reaching the user. In production with Azure OpenAI + Azure AI Document Intelligence — which I built at BlueOceanSP for Highgate, Hilton, and Viceroy — we pair structured JSON schemas with deterministic citation span verification."*
2. **Q: How would this connect to an existing ERP like Odoo, SAP, or Salesforce?**
   - *A:* *"We keep the governance kernel (Policy Retriever, Citation Verifier, Approval Queue, Audit Ledger) decoupled behind typed ERP adapters — matching Myndrex's 'Beside ERP' model. Read adapters pull POs/GRNs/TRNs via Odoo XML-RPC, SAP OData, or Salesforce REST, and the write adapter ONLY fires inside `decide_proposal()` after human approval."*
3. **Q: How is data kept secure and resident inside the UAE?**
   - *A:* *"By default this runs 100% locally with zero outbound network calls. In production we deploy inside UAE North (`uaenorth`, Dubai) or the client's on-prem VPC, enforce Azure Entra ID SSO + MFA, PostgreSQL Row-Level Security (which I implemented in YUMEE's ERP), and database-enforced append-only audit triggers."*
4. **Q: Which AI coding tools did you use, and how did you verify the output?**
   - *A:* *"Since you allowed any tool, I used an AI coding assistant as a pair programmer while I directed the architecture, wrote the domain invariants (5% UAE VAT, 2% PO tolerance, rule-silence stops, SQLite immutability triggers), reviewed every file, and validated everything with 16 automated tests and a 10-scenario governance eval suite."*
5. **Q: Why should we hire you for ERP Software Engineer?**
   - *A:* *"Because I've already shipped both halves of Myndrex's mission: I built a full ERP end-to-end for YUMEE (storefront, admin, materials, stock deduction, POS, audit logging in FastAPI + PostgreSQL + React), built production multi-department AI document extraction systems for Highgate, Hilton, and Viceroy, built human-approved AI workflows in SMPL, and tested at scale in NexaBloom (1,500+ automated tests). I'm in Dubai on a Job Seeker Visa and can join immediately."*

## If Something Breaks During Live Demo
- Do not panic or apologize at length. Open the 2-minute QuickTime backup recording (or PDF slides), narrate calmly what each screen demonstrates, and offer to walk through the Python code in `src/agent/verifier.py` and `src/erp/approvals.py`.
