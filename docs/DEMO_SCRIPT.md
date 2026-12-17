# Live Demo Script & Code Walkthrough Cheat Sheet — Waha Residences ERP

**Interview:** Friday, 18 December 2026, 12:00 PM Dubai time · **Earth Roastery, Al Quoz 3, Dubai** (30 min demo + code walkthrough + 1 live code change).  
**Primary Live URL (Azure UAE North HTTPS):** `https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io`  
**Zero-Wi-Fi Offline Fallback:** `cd ~/work/myndrex-ai-assessment && ./run.sh` → `http://127.0.0.1:8000`

---

## Part 1: 5 Mandatory Live Demo Scenarios (12 Minutes)

### Scenario 1 — Owner Business Review (2.5 min)
1. Click **Tariq Al Mansoori (Owner)** 1-click demo login (`owner@waharesidences.ae` / `Owner@2026`).
2. Point out the top header badges: **`Azure AI Foundry Live (live-answer-chat)`** + **`Azure PostgreSQL (UAE North)`**.
3. Walk through the **8 live SQL KPI cards** (`9 Buildings · 5,850 Rooms`, `83.6%` occupancy, expected rent vs actual collections, outstanding, expenses, estimated operating profit).
4. In the **Building Performance Comparison Table**, spot the two **`Needs Attention`** buildings (**`BLD-03 Al Waha Oasis` ~68% occ. & high overdue**, **`BLD-08 Al Waha Creek` ~71% occ.**).
5. Click **`Inspect →`** on **`BLD-03 Al Waha Oasis`** → show the **Fast 660-Room Explorer** with Floor chips (`F1..F20`), Status filter, and Server-Side Pagination (zero excessive scrolling).

### Scenario 2 — Tenant Onboarding & Double-Booking Prevention (2.5 min)
1. Click **Switch Role / Sign Out** → 1-click login as **Layla Al Hashimi (Property Manager 1 — BLD-01..03)**.
2. Open **Buildings & Room Explorer** → filter `BLD-01 Al Waha Tower A` by Status = **`Available`**.
3. Click **`Onboard Tenant`** on an available room → submit (`Khalid Al Qasimi`, AED 3,600 rent + initial payment).
4. Show toast confirming lease creation, room status flipping immediately to **`Occupied`**, and dashboard occupancy & collections incrementing live!
5. Mention: both API validation (`src/routers/tenants_router.py`) and PostgreSQL partial unique index (`idx_one_active_lease_per_room`) block double-booking with `HTTP 409 Conflict`.

### Scenario 3 — Outstanding Rental Payment (2 min)
1. Still logged in as **Manager 1**, open **Financials & Collections** → filter `BLD-03 Al Waha Oasis`, Status = **`Overdue Only`**.
2. Click **`Record Payment`** on an overdue invoice → confirm full balance payment.
3. Switch to **Executive Dashboard** (or sign back in as Owner) → show outstanding balance decreased and actual collections & operating profit increased live!

### Scenario 4 — Maintenance Request Lifecycle (2.5 min)
1. Open **Maintenance Operations** → click **`+ New Maintenance Ticket`** on a `BLD-01` room with **`Mark Room 'Under maintenance'`** checked → show room status updating to `Under maintenance`.
2. Click **`Complete & Book Cost`** on that ticket → enter Actual Cost (e.g. `AED 1,850`) → submit.
3. Show that: (a) ticket is `Completed`, (b) `AED 1,850` was automatically booked into **Building Operating Expenses**, and (c) the room was restored to `Available` (or `Occupied` if an active lease exists).

### Scenario 5 — Strict Backend Access Control (RBAC `403`) + AI Assistant (2.5 min)
1. As **Manager 1** (`BLD-01..03`), note the UI only displays 3 buildings.
2. In Terminal (or Swagger `/docs`), prove **backend-enforced RBAC** by calling Manager 2's building (`BLD-04`) directly with Manager 1's JWT token → returns **`HTTP 403 Forbidden`**!
3. Sign back in as **Owner** → show all 9 buildings + demonstrate **Reassign Manager** dropdown on any building + open **AI Business Assistant** and click *"Which buildings are underperforming?"* to show live Azure AI Foundry (`gpt-4.1-mini`) answering strictly from live PostgreSQL aggregates.

---

## Part 2: Code Walkthrough & Live Code Change Cheat Sheet

When Mohammad asks to see the code or make **1 live code change**, jump straight to these exact files:

| Topic / Likely Live Code Change | Exact File & Function |
|---|---|
| **Backend RBAC (`HTTP 403`)** | `src/auth.py` → `assert_building_access()` & `get_accessible_building_ids()` |
| **Double-Booking Prevention (DB + API)** | `src/db.py` (`idx_one_active_lease_per_room`) + `src/routers/tenants_router.py` (`onboard_tenant`) |
| **5,850-Room Performance & Pagination** | `src/routers/buildings_router.py` (`list_building_rooms`) + indexes in `src/db.py` |
| **Dynamic Financial & Profit KPIs** | `src/routers/dashboard_router.py` (`compute_portfolio_summary`) |
| **Maintenance → Expense & Room Restore** | `src/routers/maintenance_router.py` (`create_maintenance_ticket` & `update_maintenance_ticket`) |
| **Alert Thresholds (e.g., change `<75%` or `30d` or `>=25,000`)** | `src/routers/reports_router.py` (`get_operational_alerts`) |
| **Azure AI Foundry + Offline Fallback** | `src/routers/ai_router.py` (`ask_ai_assistant` & `_offline_deterministic_answer`) |
| **Automated Verification (7 Tests)** | `uv run --python 3.12 pytest -v` (`tests/test_waha_erp.py`) |
