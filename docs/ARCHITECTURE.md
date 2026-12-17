# Architecture — Waha Residences Property Management ERP

## 1. Design Philosophy
Built for clarity, high-scale performance (**9 buildings · 5,850 synthetic rooms**), strict backend authorization, and zero-friction live modification during code walkthroughs.

## 2. Module Layout (`src/`)
| File | Responsibility |
|---|---|
| `src/main.py` | FastAPI app wiring, lifespan DB init/seed, `/api/health`, Owner-only `/api/demo/reset` |
| `src/db.py` | Dual PostgreSQL (`DATABASE_URL` + `COPY` bulk insert) & SQLite (`WAL`) adapter + schema + indexes |
| `src/auth.py` | PBKDF2-SHA256 password hashing, HS256 JWT tokens, `get_current_user`, `require_owner`, `assert_building_access` (`HTTP 403`) |
| `src/seed.py` | Deterministic bulk seed for 9 buildings (620–680 rooms each = 5,850 rooms), ~4,889 tenants/agreements/invoices, expenses, maintenance |
| `src/routers/dashboard_router.py` | Dynamic SQL portfolio KPIs & 9-building performance comparison |
| `src/routers/buildings_router.py` | Building overview, Owner manager reassignment, indexed server-side paginated Room Explorer |
| `src/routers/tenants_router.py` | Atomic tenant onboarding (double-booking guard `HTTP 409`), lease renewal, checkout |
| `src/routers/finance_router.py` | Financial summary, paginated invoices, live payment recording, building expenses |
| `src/routers/maintenance_router.py` | Ticket creation (`Under maintenance` room lock) & completion (books operating expense + restores room) |
| `src/routers/reports_router.py` | 6 operational alert feeds scoped to accessible buildings |
| `src/routers/ai_router.py` | RBAC-scoped Azure AI Foundry (`gpt-4.1-mini`) executive assistant + offline deterministic fallback |

## 3. Data Integrity & Scale Safeguards
1. **Preventing Double-Booking at Both Layers:**
   - **API transaction check:** `POST /api/tenants/onboard` verifies `room.status == 'Available'` and checks `rental_agreements` for any `Active` lease before inserting (`HTTP 409 Conflict`).
   - **Database engine guarantee:** `CREATE UNIQUE INDEX idx_one_active_lease_per_room ON rental_agreements(room_id) WHERE status = 'Active'` enforces uniqueness in both PostgreSQL and SQLite even under concurrent requests.
2. **Performance at 5,850 Rooms:**
   - Composite B-Tree indexes (`idx_rooms_bld_floor_status`, `idx_agreements_bld_status`, `idx_invoices_bld_status`) keep server-side paginated room queries and 9-building SQL aggregations fast (`<20 ms`).
   - PostgreSQL `COPY ... FROM STDIN` (`bulk_insert`) seeds all 5,850 rooms + ~15,000 related rows in seconds.
3. **Strict Backend RBAC:**
   - Every single data route resolves accessible buildings from `user_id` + `role` inside the verified JWT. Property Managers requesting any unassigned `building_id` (via UI or direct `curl`) receive `HTTP 403 Forbidden`.
