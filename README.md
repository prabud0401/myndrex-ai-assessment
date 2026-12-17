# Waha Residences — Property Management ERP

**Candidate:** Prabudeva Udayasooriyan · BSc (Hons) Computer Science · Dubai, UAE  
**Assessment:** MYNDREX Technical Assessment — ERP Software Engineer  
**Live Azure UAE North Demo (HTTPS):** https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io  
**API OpenAPI Docs:** https://ca-myndrex-opspilot.icyriver-448f5878.uaenorth.azurecontainerapps.io/docs  
**Links:** [Portfolio](https://prabud0401.github.io/) · [GitHub](https://github.com/prabud0401) · [LinkedIn](https://www.linkedin.com/in/prabudeva-udayasooriyan-1484b7263)

> Enterprise Property Management ERP built for **Waha Residences** managing **9 residential buildings** and **5,850 synthetic rooms** (620–680 rooms per building) with **strict backend-enforced RBAC**, real-time SQL financial analytics, conflict-proof tenant onboarding, maintenance cost-to-expense automation, and an **RBAC-scoped Azure AI Foundry Business Assistant** — deployed live in **Azure UAE North (Dubai)** with a 1-command offline local fallback.

---

## Demo Login Credentials (Also 1-Click on Login Screen)

| Role | Name | Email | Password | Permitted Buildings |
|---|---|---|---|---|
| **Business Owner** | Tariq Al Mansoori | `owner@waharesidences.ae` | `Owner@2026` | **All 9 Buildings** (`BLD-01` – `BLD-09`, 5,850 rooms) + Manager Reassignment |
| **Property Manager 1** | Layla Al Hashimi | `manager1@waharesidences.ae` | `Manager@2026` | `BLD-01` Al Waha Tower A, `BLD-02` Al Waha Tower B, `BLD-03` Al Waha Oasis |
| **Property Manager 2** | Omar Al Suwaidi | `manager2@waharesidences.ae` | `Manager@2026` | `BLD-04` Al Waha Palms, `BLD-05` Al Waha Marina, `BLD-06` Al Waha Courtyard |
| **Property Manager 3** | Nadia Al Ketbi | `manager3@waharesidences.ae` | `Manager@2026` | `BLD-07` Al Waha Horizon, `BLD-08` Al Waha Creek, `BLD-09` Al Waha Gardens |

*(Every API endpoint enforces RBAC from the signed JWT bearer token. Attempting to query or mutate another manager's building returns `HTTP 403 Forbidden`.)*

---

## One-Command Local Run (Zero-Wi-Fi Offline Fallback)

```bash
./run.sh
```

Then open **`http://127.0.0.1:8000`** (SQLite bulk-seeds all 9 buildings and 5,850 rooms in `<250 ms` and switches the AI Assistant seamlessly to `Offline Deterministic Fallback`).

Run the automated test suite covering all 5 mandatory scenarios, double-booking prevention, and `HTTP 403` RBAC:

```bash
uv run --python 3.12 pytest -v
```

---

## System Architecture & Database ERD

```mermaid
flowchart LR
  UI["React 19 + TypeScript SPA\n(Tailwind CSS · Recharts · Lucide)"] --> API["FastAPI Modular Backend\n(Python 3.12 · JWT RBAC · Pooled PG)"]
  API --> AUTH["Backend RBAC Guard\nassert_building_access() -> 403"]
  API --> DB[("Azure PostgreSQL (UAE North)\nor Local SQLite\n9 Buildings · 5,850 Rooms + Audit Logs")]
  API --> AI["Azure AI Foundry\n(UAE North)\n+ Offline Analytics Engine"]
  API --> OBS["Azure Application Insights\n+ Key Vault Managed Identity"]
```

## Production UI Screenshots (1440×900)

| Executive Dashboard | Floor Unit Grid & Slide-Over Room Drawer |
|---|---|
| ![Executive Dashboard](docs/screenshots/02-executive-dashboard.png) | ![Floor Grid & Room Drawer](docs/screenshots/03-floor-grid-and-room-drawer.png) |

| Rent Collections & Overdue Aging | Maintenance Kanban Board |
|---|---|
| ![Finance & Overdue Aging](docs/screenshots/04-finance-aging-ledger.png) | ![Maintenance Kanban](docs/screenshots/05-maintenance-kanban.png) |

```mermaid
erDiagram
  users ||--o{ buildings : manages
  buildings ||--o{ rooms : contains
  rooms ||--o{ rental_agreements : leased_via
  tenants ||--o{ rental_agreements : signs
  rental_agreements ||--o{ rent_invoices : bills
  rent_invoices ||--o{ payments : settled_by
  buildings ||--o{ expenses : incurs
  rooms ||--o{ maintenance_requests : requires
  maintenance_requests ||--o| expenses : books_actual_cost
```

Full architectural details & indexing strategy: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Portfolio Scale & 6 Core Functional Modules

- **Scale:** 9 residential buildings (`BLD-01`..`BLD-09`), 620–680 rooms/building = **5,850 synthetic rooms**, ~4,889 active leases, current-month rent invoices, operating expenses, and maintenance tickets.
- **Module A — Executive Dashboard:** Live SQL KPIs (occupancy %, expected rent, collections, outstanding, overdue, expenses, estimated operating profit), building performance comparison table, operational alert strip, and click-through drill-down.
- **Module B — Building & Fast Room Explorer:** All 9 buildings with Owner manager reassignment + indexed server-side paginated room explorer (floor chips `F1..F20`, status filter, room type filter, search — zero excessive scrolling across 680 rooms).
- **Module C — Tenant & Rental Management:** Atomic onboarding (register tenant + verify room `Available` + create agreement + set room `Occupied` + issue invoice + record initial payment), renewals, checkout, and **database-level unique partial index** (`idx_one_active_lease_per_room`) preventing double-booking (`HTTP 409 Conflict`).
- **Module D — Financial Management:** Expected vs actual rent collections, overdue/partial/pending invoice tracking, 1-click payment recording updating Owner dashboard live, and building operating expenses.
- **Module E — Maintenance Management:** Ticket registration, team assignment, priority (`Low`/`Medium`/`High`/`Urgent`), automatic `Under maintenance` room locking, and completion workflow that books actual cost into building operating expenses and restores room availability.
- **Module F — Operational Reports & Alerts:** 6 actionable views (Overdue Payments, Leases Expiring Next 30 Days, Vacant Rooms, Unresolved Maintenance, Underperforming Buildings `<75%` occupancy, Significant Expenses `>= AED 25,000`).
- **Innovation Layer — RBAC-Scoped AI Business Assistant:** Natural-language portfolio Q&A powered by **Azure AI Foundry (`gpt-4.1-mini` in UAE North)** grounded strictly in live DB aggregates for the authenticated user's permitted buildings.

---

## Business Assumptions & Known Limitations

- **Assumptions:** Current billing cycle is modeled on December 2026 (`2026-12`) in AED; operating profit is calculated as `Actual Rent Collections - Building Operating Expenses`; residential rent in the UAE is VAT-exempt (0%).
- **Known Limitations (Scoped for 18-Hour Build):** Single-month invoice history seeded for crisp dashboard readability; JWT secret uses env override (`JWT_SECRET`) rather than full Azure Entra ID SSO; no external payment gateway or Ejari/DLD API integration yet.

---

## ERP / Accounting Integration Path & Production Roadmap

1. **Accounting & ERP Sync:** Typed webhook/adapter layer (`payments` & `expenses` -> GL journal entries) ready to integrate with **MYNDREX ERP**, **Odoo (XML-RPC)**, **SAP OData**, **Zoho Books**, or **QuickBooks**.
2. **UAE Compliance & Identity:** Azure Entra ID (OIDC/SSO + MFA), PostgreSQL Row-Level Security (RLS), Ejari tenancy contract PDF generation, and UAE PDC cheque schedule reminders.
3. **Cloud Operations:** Deployed in **Azure UAE North (`uaenorth`)** with Key Vault Managed Identity, Application Insights OpenTelemetry, and one-command teardown (`infra/teardown.sh`).
