# Live Demo Script & Code Walkthrough Cheat Sheet — Waha Residences ERP

**Interview:** Friday, 18 December 2026, 12:00 PM Dubai time · **Earth Roastery, Al Quoz 3, Dubai** (30 min demo + code walkthrough + 1 live code change).  
**Primary Live URL (Azure UAE North HTTPS):** `https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io`  
**Zero-Wi-Fi Offline Fallback:** `cd ~/work/myndrex-ai-assessment && ./run.sh` → `http://127.0.0.1:8000`

---

## Part 1: 5 Mandatory Live Demo Scenarios (12 Minutes)

### Scenario 1 — Owner Business Review (2.5 min)
1. On the split-screen corporate login page, click **Quick Access** at the bottom → select **Tariq Al Mansoori (Owner)** (`owner@waharesidences.ae` / `Owner@2026`).
2. Walk through the **Executive Dashboard**: 4 primary KPI cards (`5,850 units`, `83.6%` occupancy, Actual Collections, Est. Operating Profit), Recharts **Collections vs. Operating Expenses** & **Occupancy Rate by Building** charts, and the sortable **Building Performance & Profitability** table.
3. Spot **`BLD-03 Al Waha Oasis`** (~68% occ.) and **`BLD-08 Al Waha Creek`** (~71% occ.) highlighted in red → click **`BLD-03`** to drill straight into its **660-Unit Floor Grid & Data Table Explorer**.
4. Press **`⌘K`** (Global Command Search) and type `0101` or a resident name to show `<100ms` cross-portfolio search, opening the right-side **Room Slide-Over Drawer**.

### Scenario 2 — Tenant Onboarding & Double-Booking Prevention (2.5 min)
1. Click **Sign Out** → Quick Access → **Layla Al Hashimi (Property Manager 1 — BLD-01..03)**.
2. Open **Buildings & Rooms** → `BLD-01 Al Waha Tower A` → filter Status = **`Available`** → click any green available unit tile to open the **Room Slide-Over Drawer**.
3. Click **`Onboard Tenant`** → submit lease + initial payment → watch unit tile flip to `Occupied` and dashboard occupancy & collections update live.
4. Mention: both API validation (`src/routers/tenants_router.py`) and PostgreSQL partial unique index (`idx_one_active_lease_per_room`) enforce `HTTP 409 Conflict` against double-booking, and every action logs to **Audit Trail**.

### Scenario 3 — Outstanding Rental Payment & Overdue Aging (2 min)
1. Open **Rent & Collections** → show **Overdue Aging (`0–30`, `31–60`, `60+` days)** chart & **Export Overdue CSV** button.
2. Filter `BLD-03 Al Waha Oasis` / `Overdue Only` → click **`Record Payment`** (supports partial or full payment) → watch balance clear and Owner dashboard update live.

### Scenario 4 — Maintenance Kanban & Cost Rollup (2.5 min)
1. Open **Maintenance** (**Kanban Board** / **Table View** toggle) → click **`New Work Order`** with **`Hold unit Under maintenance`** checked.
2. Click **`Complete`** on the card → enter Actual Cost → show cost automatically posted to **Operating Expenses**, unit restored, and event recorded in **Audit Trail**.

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
