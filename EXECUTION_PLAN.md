# Myndrex AI Assessment — 100% Solid Execution Plan

**Role:** ERP Software Engineer — Myndrex Artificial Intelligence Developing Services (`myndrex.ai`, Dubai)
**Deadline:** Friday, 18 December 2026, 10:00 AM Dubai time (in-person office presentation; 18-hour window)
**Schedule Note:** AZ-104 exam on Friday morning is skipped so Friday morning is 100% dedicated to Myndrex AI.

---

## 1. Mac Setup & Clone Both Repos (Do This First)

Your Mac doesn't have the repos cloned yet. Run these commands in Terminal on your Mac to pull both the assessment repo and your shared knowledge base:

```bash
# 1. Create a clean workspace folder
mkdir -p ~/work && cd ~/work

# 2. Authenticate GitHub CLI (if not already logged in)
gh auth status || gh auth login

# 3. Clone the Myndrex AI assessment repo
gh repo clone prabud0401/myndrex-ai-assessment
# (or with git: git clone https://github.com/prabud0401/myndrex-ai-assessment.git)

# 4. Clone your shared knowledge base repo beside it
gh repo clone prabud0401/UAE-JOB
# (or with git: git clone https://github.com/prabud0401/UAE-JOB.git)

# 5. Open ~/work/myndrex-ai-assessment in Cursor / your IDE (or add both folders to your workspace)
cd ~/work/myndrex-ai-assessment
```

**Verify local dev tools on Mac:**
```bash
git --version && gh --version && python3 --version && node -v && npm -v
```

---

## 2. MCPs & Tools to Enable in Your Other AI Service (Cursor / Claude / etc.)

Connect or enable whichever of these are available in the AI tool you use:
- **GitHub (`gh` CLI or GitHub MCP):** Required for committing & pushing both `prabud0401/myndrex-ai-assessment` and `prabud0401/UAE-JOB`.
- **Notion MCP:** Required to keep your live **Job Applications Tracker** (`https://app.notion.com/p/422460e45a4881b8a880c0d5b897085f`) and the **Myndrex AI** row (`https://app.notion.com/p/436460e45a4881dc84b9c9764e119e3c`) updated at every milestone.
  - Also keep the **Projects Database** page **Myndrex AI Assessment** (`https://app.notion.com/p/439460e45a488140bebacb94b0052e84`) updated: tick the milestone checklist and add one short dated line to its Live Progress Log.
- **Gmail MCP (optional, read-only):** Useful for pulling the Myndrex assessment email/attachments directly when it lands (never send emails automatically).
- **Browser / Playwright MCP (optional):** Useful for end-to-end UI testing, taking crisp screenshots for slides, and verifying the live demo.
- **Local Mac tools:** Python 3.11+ (`venv` / `uv`), Node.js/npm, SQLite or PostgreSQL (prefer zero-friction local DB or Docker Compose if needed), QuickTime Player (record a 2-minute offline backup demo video), and Keynote / PowerPoint / Google Slides / Markdown slides.

---

## 3. Step-by-Step 18-Hour Execution Plan

### Phase 0 — Setup & Brief Capture (Now -> +30 min)
1. Clone both repos on your Mac (`~/work/myndrex-ai-assessment` and `~/work/UAE-JOB`).
2. Read `KNOWLEDGE_BASE.md`, `docs/JOB_AND_COMPANY.md`, and `../UAE-JOB/HANDOFF_2026-12-17.md`.
3. Check Gmail (`prabud0401@gmail.com`), Indeed messages, and WhatsApp for the Myndrex assessment brief + Dubai office address.
4. Paste the exact assessment brief into `ASSESSMENT_BRIEF.md` (if it hasn't arrived yet, start scaffolding the core ERP + AI agent skeleton using the default brief in `ASSESSMENT_BRIEF.md`).
5. **Sync checkpoint:** Commit `ASSESSMENT_BRIEF.md` to `myndrex-ai-assessment`.

### Phase 1 — Requirements & Architecture Freeze (+30 min -> +1.5 hrs)
1. Extract every requirement into a checklist: problem statement, required features, stack constraints, input data, deliverables, evaluation criteria, submission method, office address.
2. Freeze a realistic, high-impact architecture in `docs/ARCHITECTURE.md`:
   - Data model + ERP API endpoints
   - AI agent workflow following Myndrex's core principles:
     * **Every line cited to its source**
     * **Agent stops and escalates when the rule is silent**
     * **Human-in-the-loop approval before any write/send/posting**
     * **Full immutable audit log for every action**
     * **Synthetic data only**
   - Define the "must-have" core vs. "nice-to-have" cuts if time gets tight.
3. **Sync checkpoint:** Commit `docs/ARCHITECTURE.md` + run the **Milestone Sync Protocol** (Section 4).

### Phase 2 — Core Vertical Slice Build (+1.5 hrs -> +8 hrs)
1. Build end-to-end in small, runnable, tested increments:
   - Step 2a: Database schema + synthetic seed data + one-command startup (`README.md` + `.env.example`).
   - Step 2b: Core ERP REST API (FastAPI/Python or whatever the brief specifies).
   - Step 2c: AI agent orchestration (citations, rule-silence stop/escalation, approval queue, audit trail).
   - Step 2d: Clean, executive-ready UI showing the workflow, citations, approval click, escalation state, and audit trail.
2. Commit after each working sub-step so you never lose a working state.
3. **Sync checkpoint:** Push working vertical slice + run the **Milestone Sync Protocol** (Section 4).

### Phase 3 — Tests, Evaluations & Hardening (+8 hrs -> +11 hrs)
1. Write unit + API integration tests (happy path, approval gate, rule-silent stop, invalid input, audit trail verification).
2. Add a small, real AI evaluation script (test cases checking citation accuracy, refusal/escalation when rules are missing, and zero unapproved writes). Run it and record **real** pass/fail numbers — never invent metrics.
3. Test a clean run from scratch following your own `README.md` on your Mac.
4. Polish `README.md` (overview, 1-command run steps, architecture diagram, design decisions, test/eval results, limitations & next steps).
5. **Sync checkpoint:** Push tests + evals + README + run the **Milestone Sync Protocol** (Section 4).

### Phase 4 — Presentation & Demo Prep (+11 hrs -> +14 hrs)
1. Build the slide deck following `presentation/PRESENTATION_OUTLINE.md`:
   - Slide flow: **Problem -> Architecture -> Live Demo -> Business Impact -> Quality & Evals -> Why Me (YUMEE ERP / Highgate-Hilton-Viceroy / SMPL) -> Q&A**.
   - Frame business impact concretely: time saved per case, errors caught, items cleared, hours returned.
2. Write the exact step-by-step live demo script in `docs/DEMO_SCRIPT.md`:
   - Demo 1: Happy path with source citations + human approval -> audit log entry.
   - Demo 2: Edge case where rule is silent -> agent safely stops and routes to human.
   - Demo 3: Test & eval run showing reliability.
3. **Offline Backup (CRITICAL):** Record a clean 2–3 minute screen recording (QuickTime) of the full working demo AND save key screenshots in `presentation/` in case office Wi-Fi or API keys act up during the live presentation.
4. Rehearse the 10-minute presentation + 5-minute Q&A out loud once.
5. **Sync checkpoint:** Push presentation + demo script + run the **Milestone Sync Protocol** (Section 4).

### Phase 5 — Final Freeze & Friday Morning Check (Fri 18 Dec, 7:30 AM – 9:30 AM Dubai)
1. Run the app + tests one final time locally on your MacBook.
2. Verify `git status` is clean and all commits are pushed to `prabud0401/myndrex-ai-assessment` and `prabud0401/UAE-JOB`.
3. Confirm the Notion **Myndrex AI** tracker row and the **Myndrex AI Assessment** project page both have final status, repo link, and presentation summary.
4. Charge MacBook to 100%, pack charger + adapter/HDMI dongle, verify the Myndrex Dubai office address and travel time so you arrive 15 minutes early (9:45 AM).

---

## 4. Milestone Sync Protocol (Run After EVERY Major Phase)

Every time a major phase finishes (Phase 1, 2, 3, 4, and Final), update **all four** places (two repos and two Notion pages):

1. **Assessment Repo (`~/work/myndrex-ai-assessment`):**
   ```bash
   cd ~/work/myndrex-ai-assessment
   git status
   git add -A
   git commit -m "Phase X: <what was completed>"
   git push origin main
   ```
   *(Never commit `.env`, API keys, secrets, or ID documents.)*

2. **Shared Knowledge Repo (`~/work/UAE-JOB`):**
   - Update `STATUS.md`, `ACTIVE_WORK.md`, `CHANGELOG.md`, and `HANDOFF_2026-12-17.md` with what was built, decisions made, and current status.
   ```bash
   cd ~/work/UAE-JOB
   git pull --rebase origin main
   git add STATUS.md ACTIVE_WORK.md CHANGELOG.md HANDOFF_2026-12-17.md
   git commit -m "Myndrex assessment: Phase X update"
   git push origin main
   ```
   *(Never force-push. Never commit secrets or new ID documents.)*

3. **Notion (`Job Applications Tracker`):**
   - Tracker URL: `https://app.notion.com/p/422460e45a4881b8a880c0d5b897085f`
   - Myndrex AI row URL: `https://app.notion.com/p/436460e45a4881dc84b9c9764e119e3c`
   - Update the Myndrex AI row's notes with: latest milestone completed, GitHub repo link (`https://github.com/prabud0401/myndrex-ai-assessment`), assessment summary, and presentation readiness.

4. **Notion (`Projects Database` -> Myndrex AI Assessment):**
   - Project page URL: `https://app.notion.com/p/439460e45a488140bebacb94b0052e84`
   - Tick the finished phase in **Milestones Checklist**.
   - Append **one** short line to **Live Progress Log**: `- **<date>, <time> Dubai** - Phase X done: <what>. Next: <next step>.`
   - Update the row properties **Milestone** and **Next action**.
   - Keep it clean: no pasted logs, no long paragraphs, no duplicate entries.

**Keep Notion tidy:** the project page holds the phase-by-phase progress; the Job Applications Tracker row only needs a one-line latest status plus the project page link. Never put secrets or ID numbers in Notion.

