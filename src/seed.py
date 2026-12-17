from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

from src.auth import hash_password
from src.db import DBConnection, get_connection, init_db, reset_db

CURRENT_BILLING_MONTH = "2026-12"
TODAY = date(2026, 12, 17)

DEMO_USERS = [
    ("USR-OWNER", "Tariq Al Mansoori", "owner@waharesidences.ae", "Owner@2026", "Owner", "+971 50 100 0001"),
    ("USR-MGR-1", "Layla Al Hashimi", "manager1@waharesidences.ae", "Manager@2026", "PropertyManager", "+971 50 200 0101"),
    ("USR-MGR-2", "Omar Al Suwaidi", "manager2@waharesidences.ae", "Manager@2026", "PropertyManager", "+971 50 200 0202"),
    ("USR-MGR-3", "Nadia Al Ketbi", "manager3@waharesidences.ae", "Manager@2026", "PropertyManager", "+971 50 200 0303"),
]

# 9 buildings, 620–680 rooms each -> 5,850 synthetic rooms total!
# Occupancy & overdue rates vary intentionally so Executive Dashboard & Alerts spotlight real operational differences.
BUILDINGS_SPEC = [
    # id, code, name, district, floors, rooms, manager, occ_rate, overdue_rate, base_rent
    ("BLD-01", "WAHA-01", "Al Waha Tower A", "Al Quoz", 20, 650, "USR-MGR-1", 0.91, 0.04, 3400),
    ("BLD-02", "WAHA-02", "Al Waha Tower B", "Al Quoz", 20, 640, "USR-MGR-1", 0.86, 0.06, 3300),
    ("BLD-03", "WAHA-03", "Al Waha Oasis", "Jebel Ali", 20, 660, "USR-MGR-1", 0.68, 0.16, 2900),     # Underperforming + High overdue
    ("BLD-04", "WAHA-04", "Al Waha Palms", "Al Barsha", 20, 630, "USR-MGR-2", 0.88, 0.05, 3600),
    ("BLD-05", "WAHA-05", "Al Waha Marina", "Discovery Gardens", 20, 680, "USR-MGR-2", 0.93, 0.03, 3900),
    ("BLD-06", "WAHA-06", "Al Waha Courtyard", "DIP", 20, 620, "USR-MGR-2", 0.78, 0.14, 3000),       # Elevated overdue
    ("BLD-07", "WAHA-07", "Al Waha Horizon", "Dubai Silicon Oasis", 20, 670, "USR-MGR-3", 0.85, 0.05, 3500),
    ("BLD-08", "WAHA-08", "Al Waha Creek", "Al Nahda", 20, 640, "USR-MGR-3", 0.71, 0.15, 2850),      # Underperforming + High maintenance
    ("BLD-09", "WAHA-09", "Al Waha Gardens", "JVC", 20, 660, "USR-MGR-3", 0.89, 0.04, 3700),
]

FIRST_NAMES = [
    "Ahmed", "Fatima", "Ravi", "Priya", "Hassan", "Mariam", "Daniel", "Sofia",
    "Bilal", "Aisha", "Arjun", "Elena", "Yousef", "Noor", "Karthik", "Lina",
    "Samir", "Maya", "Tariq", "Zainab", "Rohan", "Hannah", "Imran", "Leila",
]
LAST_NAMES = [
    "Al Mazrouei", "Al Nuaimi", "Sharma", "Menon", "Khan", "Al Shamsi", "Fernandes", "Petrova",
    "Siddiqui", "Al Falasi", "Nair", "Al Hammadi", "Haddad", "Rahman", "D'Souza", "Al Blooshi",
]
NATIONALITIES = ["UAE", "India", "Pakistan", "Philippines", "Egypt", "Jordan", "UK", "Sri Lanka", "Lebanon"]
MAINT_TEMPLATES = [
    ("Chiller AC cooling loss", "HVAC / AC", "CoolTech Facilities UAE", "Urgent", 1850),
    ("Bathroom water heater replacement", "Plumbing", "Gulf Plumbing Crew", "High", 920),
    ("Main door smart-lock calibration", "Electrical & Access", "Waha Facilities Team A", "Medium", 480),
    ("Kitchen exhaust fan motor repair", "Appliances", "Waha Facilities Team B", "Low", 350),
    ("Balcony glass seal & leak proofing", "Civil & Fit-out", "Al Noor Maintenance LLC", "High", 1450),
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def seed_if_empty() -> bool:
    init_db()
    with get_connection() as conn:
        cnt = conn.execute("SELECT COUNT(*) AS cnt FROM buildings").fetchone()["cnt"]
        if cnt > 0:
            return False
        _populate_waha_portfolio(conn)
        return True


def reseed_clean() -> None:
    reset_db()
    with get_connection() as conn:
        _populate_waha_portfolio(conn)


def _populate_waha_portfolio(conn: DBConnection) -> None:
    rng = random.Random(20261217)
    now_iso = utc_now_iso()

    # 1. Users
    user_rows = [
        (uid, name, email, hash_password(pwd), role, phone, now_iso)
        for uid, name, email, pwd, role, phone in DEMO_USERS
    ]
    conn.bulk_insert(
        "users",
        ("user_id", "full_name", "email", "password_hash", "role", "phone", "created_at"),
        user_rows,
    )

    # 2. Buildings
    bld_rows = [
        (bid, code, name, dist, floors, total_r, mgr, now_iso)
        for bid, code, name, dist, floors, total_r, mgr, _, _, _ in BUILDINGS_SPEC
    ]
    conn.bulk_insert(
        "buildings",
        ("building_id", "code", "name", "district", "floors_count", "total_rooms", "manager_id", "created_at"),
        bld_rows,
    )

    room_rows: list[tuple] = []
    tenant_rows: list[tuple] = []
    agreement_rows: list[tuple] = []
    invoice_rows: list[tuple] = []
    payment_rows: list[tuple] = []
    expense_rows: list[tuple] = []
    maint_rows: list[tuple] = []

    tenant_seq = 1
    agreement_seq = 1
    invoice_seq = 1
    payment_seq = 1
    expense_seq = 1
    ticket_seq = 1

    for bid, code, bname, _, floors, total_r, mgr_id, occ_rate, overdue_rate, base_rent in BUILDINGS_SPEC:
        per_floor = total_r // floors
        remainder = total_r % floors
        bld_num = int(bid.split("-")[1])

        maint_budget_rooms: list[tuple[str, str]] = []

        for floor in range(1, floors + 1):
            count_on_floor = per_floor + (1 if floor <= remainder else 0)
            for idx in range(1, count_on_floor + 1):
                room_num = f"{floor:02d}{idx:02d}"
                room_id = f"{bid}-R{room_num}"

                r_pick = (floor + idx) % 10
                if r_pick < 5:
                    rtype, rent = "Studio", float(base_rent)
                elif r_pick < 8:
                    rtype, rent = "1BR", float(base_rent + 750)
                else:
                    rtype, rent = "2BR", float(base_rent + 1450)

                roll = rng.random()
                if roll < occ_rate:
                    status = "Occupied"
                elif roll < occ_rate + 0.025:
                    status = "Reserved"
                elif roll < occ_rate + 0.042:
                    status = "Under maintenance"
                else:
                    status = "Available"

                room_rows.append((room_id, bid, room_num, floor, rtype, rent, status))

                if status == "Under maintenance" and len(maint_budget_rooms) < 4:
                    maint_budget_rooms.append((room_id, room_num))

                if status == "Occupied":
                    t_id = f"TNT-{tenant_seq:05d}"
                    ag_id = f"AGR-{agreement_seq:05d}"
                    inv_id = f"INV-{invoice_seq:05d}"
                    fn = FIRST_NAMES[(tenant_seq * 7 + bld_num) % len(FIRST_NAMES)]
                    ln = LAST_NAMES[(tenant_seq * 5 + floor) % len(LAST_NAMES)]
                    full_name = f"{fn} {ln}"
                    email = f"{fn.lower()}.{ln.lower().replace(' ', '').replace(chr(39), '')}.{tenant_seq}@example.ae"
                    phone = f"+971 5{(tenant_seq % 6) + 0} {100 + (tenant_seq % 899):03d} {1000 + (tenant_seq * 13 % 8999):04d}"
                    nat = NATIONALITIES[tenant_seq % len(NATIONALITIES)]
                    id_ref = f"SYN-UAE-{20260000 + tenant_seq}"

                    tenant_rows.append((t_id, full_name, email, phone, nat, id_ref, now_iso))

                    # ~1.5% of agreements expire in next 30 days for actionable Alerts
                    if tenant_seq % 70 == 0:
                        days_left = 5 + (tenant_seq % 23)
                        end_dt = TODAY + timedelta(days=days_left)
                        start_dt = end_dt - timedelta(days=365)
                    else:
                        days_left = 45 + (tenant_seq % 290)
                        end_dt = TODAY + timedelta(days=days_left)
                        start_dt = end_dt - timedelta(days=365)

                    freq = "Monthly" if tenant_seq % 3 != 0 else "Quarterly"
                    deposit = round(rent * 1.0, 2)
                    agreement_rows.append(
                        (
                            ag_id,
                            bid,
                            room_id,
                            t_id,
                            rent,
                            freq,
                            deposit,
                            start_dt.isoformat(),
                            end_dt.isoformat(),
                            "Active",
                            now_iso,
                        )
                    )

                    # Current month rent invoice status
                    p_roll = rng.random()
                    if p_roll < overdue_rate:
                        inv_status = "Overdue"
                        paid_amt = 0.0
                        due_dt = (TODAY - timedelta(days=4 + (tenant_seq % 12))).isoformat()
                    elif p_roll < overdue_rate + 0.04:
                        inv_status = "Partial"
                        paid_amt = round(rent * 0.5, 2)
                        due_dt = (TODAY - timedelta(days=2)).isoformat()
                    elif p_roll < overdue_rate + 0.07:
                        inv_status = "Pending"
                        paid_amt = 0.0
                        due_dt = (TODAY + timedelta(days=5)).isoformat()
                    else:
                        inv_status = "Paid"
                        paid_amt = rent
                        due_dt = "2026-12-05"

                    invoice_rows.append(
                        (
                            inv_id,
                            ag_id,
                            bid,
                            room_id,
                            t_id,
                            CURRENT_BILLING_MONTH,
                            due_dt,
                            rent,
                            paid_amt,
                            inv_status,
                            now_iso,
                        )
                    )

                    if paid_amt > 0:
                        pay_id = f"PAY-{payment_seq:05d}"
                        method = "Bank Transfer" if payment_seq % 2 == 0 else "PDC Cheque"
                        payment_rows.append(
                            (
                                pay_id,
                                inv_id,
                                bid,
                                t_id,
                                paid_amt,
                                method,
                                f"REF-{CURRENT_BILLING_MONTH}-{payment_seq:05d}",
                                mgr_id,
                                "2026-12-04T10:15:00+00:00",
                            )
                        )
                        payment_seq += 1

                    tenant_seq += 1
                    agreement_seq += 1
                    invoice_seq += 1

        # Monthly operating expenses per building (realistic UAE residential tower costs)
        opex_items = [
            ("Utilities (DEWA & Chiller)", f"{bname} — Dec 2026 DEWA electricity, water & district cooling", round(total_r * 195.0, 2), "2026-12-08"),
            ("Security & Concierge", f"{bname} — 24/7 SIRA-licensed building security contract", 42500.0, "2026-12-03"),
            ("Cleaning & Waste Management", f"{bname} — Common area housekeeping & pest control", 28500.0, "2026-12-06"),
            ("Elevator & Fire Safety AMC", f"{bname} — Monthly lift & Civil Defence compliance AMC", 19800.0, "2026-12-10"),
        ]
        if bid in ("BLD-03", "BLD-08"):
            opex_items.append(
                ("Major HVAC Overhaul", f"{bname} — Emergency chiller pump & VFD replacement", 68400.0, "2026-12-12")
            )
        for cat, desc, amt, dt in opex_items:
            expense_rows.append(
                (f"EXP-{expense_seq:05d}", bid, cat, desc, amt, dt, None, mgr_id, now_iso)
            )
            expense_seq += 1

        # Maintenance requests per building (mix of Open, In Progress, Completed)
        for m_idx, (m_room_id, m_room_num) in enumerate(maint_budget_rooms):
            title, cat, team, prio, est_cost = MAINT_TEMPLATES[(bld_num + m_idx) % len(MAINT_TEMPLATES)]
            t_status = "Open" if m_idx < 2 else "In Progress"
            maint_rows.append(
                (
                    f"MNT-{ticket_seq:04d}",
                    bid,
                    m_room_id,
                    f"{title} (Room {m_room_num})",
                    f"Reported by building inspection in {bname}, Room {m_room_num}.",
                    cat,
                    team,
                    prio,
                    t_status,
                    1,
                    float(est_cost),
                    None,
                    mgr_id,
                    "2026-12-15T09:00:00+00:00",
                    None,
                )
            )
            ticket_seq += 1

        # Add 1 completed maintenance ticket with recorded actual cost + expense link
        comp_room = f"{bid}-R0101"
        comp_tid = f"MNT-{ticket_seq:04d}"
        maint_rows.append(
            (
                comp_tid,
                bid,
                comp_room,
                f"Preventive AC filter & thermostat service (Room 0101)",
                f"Scheduled preventive maintenance completed in {bname}.",
                "HVAC / AC",
                "Waha Facilities Team A",
                "Low",
                "Completed",
                0,
                450.0,
                420.0,
                mgr_id,
                "2026-12-09T08:30:00+00:00",
                "2026-12-10T14:20:00+00:00",
            )
        )
        expense_rows.append(
            (
                f"EXP-{expense_seq:05d}",
                bid,
                "Maintenance",
                f"Completed ticket {comp_tid}: Preventive AC filter & thermostat service",
                420.0,
                "2026-12-10",
                comp_tid,
                mgr_id,
                now_iso,
            )
        )
        ticket_seq += 1
        expense_seq += 1

    conn.bulk_insert(
        "rooms",
        ("room_id", "building_id", "room_number", "floor_number", "room_type", "monthly_rent_aed", "status"),
        room_rows,
    )
    conn.bulk_insert(
        "tenants",
        ("tenant_id", "full_name", "email", "phone", "nationality", "id_reference", "created_at"),
        tenant_rows,
    )
    conn.bulk_insert(
        "rental_agreements",
        (
            "agreement_id", "building_id", "room_id", "tenant_id", "monthly_rent_aed",
            "payment_frequency", "security_deposit_aed", "start_date", "end_date", "status", "created_at",
        ),
        agreement_rows,
    )
    conn.bulk_insert(
        "rent_invoices",
        (
            "invoice_id", "agreement_id", "building_id", "room_id", "tenant_id",
            "billing_month", "due_date", "expected_amount_aed", "paid_amount_aed", "status", "created_at",
        ),
        invoice_rows,
    )
    conn.bulk_insert(
        "payments",
        (
            "payment_id", "invoice_id", "building_id", "tenant_id", "amount_aed",
            "payment_method", "reference_no", "recorded_by", "paid_at",
        ),
        payment_rows,
    )
    conn.bulk_insert(
        "expenses",
        (
            "expense_id", "building_id", "category", "description", "amount_aed",
            "expense_date", "maintenance_id", "recorded_by", "created_at",
        ),
        expense_rows,
    )
    conn.bulk_insert(
        "maintenance_requests",
        (
            "ticket_id", "building_id", "room_id", "title", "description", "category",
            "assigned_to", "priority", "status", "mark_room_unavailable",
            "estimated_cost_aed", "actual_cost_aed", "created_by", "created_at", "completed_at",
        ),
        maint_rows,
    )
