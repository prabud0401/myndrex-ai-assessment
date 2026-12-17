from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.seed import reseed_clean


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_waha.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("AZURE_AI_FOUNDRY_API_KEY", raising=False)
    reseed_clean()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_scale_5850_rooms_and_offline_ui(client: TestClient):
    h = client.get("/api/health").json()
    assert h["status"] == "ok"
    assert h["total_buildings"] == 9
    assert h["total_rooms"] == 5850
    assert "live-answer-chat" not in str(h)
    assert client.get("/api/ready").json()["ready"] is True
    assert client.get("/").status_code == 200
    assert "Waha Residences" in client.get("/").text
    assert client.get("/api/auth/demo-accounts").status_code == 200


def test_scenario_1_owner_business_review_and_drilldown(client: TestClient):
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")
    dash = client.get("/api/dashboard", headers=owner_h).json()
    assert dash["kpis"]["total_buildings"] == 9
    assert dash["kpis"]["total_rooms"] == 5850
    assert len(dash["buildings"]) == 9

    # Owner spots underperforming building (BLD-03 Al Waha Oasis <75% occupancy)
    under = [b for b in dash["buildings"] if b["occupancy_pct"] < 75.0]
    assert len(under) >= 2
    target_bld = under[0]["building_id"]

    # Drill into fast paginated room explorer
    rooms = client.get(
        f"/api/buildings/{target_bld}/rooms?floor=1&page=1&page_size=20",
        headers=owner_h,
    ).json()
    assert rooms["building_id"] == target_bld
    assert len(rooms["rooms"]) <= 20
    assert rooms["total_items"] >= 25


def test_scenario_2_tenant_onboarding_and_double_booking_blocked(client: TestClient):
    mgr1_h = _login(client, "manager1@waharesidences.ae", "Manager@2026")
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")

    before_dash = client.get("/api/dashboard", headers=owner_h).json()["kpis"]

    # Manager 1 finds an Available room in BLD-01
    avail = client.get(
        "/api/buildings/BLD-01/rooms?status=Available&page=1&page_size=5",
        headers=mgr1_h,
    ).json()["rooms"]
    assert len(avail) > 0
    room = avail[0]

    payload = {
        "building_id": "BLD-01",
        "room_id": room["room_id"],
        "full_name": "Khalid Al Qasimi",
        "email": "khalid.q@example.ae",
        "phone": "+971 50 778 9912",
        "nationality": "UAE",
        "monthly_rent_aed": 3600.0,
        "payment_frequency": "Monthly",
        "security_deposit_aed": 3600.0,
        "start_date": "2026-12-17",
        "end_date": "2027-12-16",
        "initial_payment_aed": 3600.0,
    }
    res = client.post("/api/tenants/onboard", json=payload, headers=mgr1_h)
    assert res.status_code == 201, res.text
    assert res.json()["room_status"] == "Occupied"
    assert res.json()["invoice_status"] == "Paid"

    # Attempt conflicting double-booking on the same room -> HTTP 409 Conflict
    dup = client.post("/api/tenants/onboard", json=payload, headers=mgr1_h)
    assert dup.status_code == 409

    # Verify Owner dashboard occupancy & collections updated automatically
    after_dash = client.get("/api/dashboard", headers=owner_h).json()["kpis"]
    assert after_dash["occupied_rooms"] == before_dash["occupied_rooms"] + 1
    assert after_dash["actual_collections_aed"] == round(before_dash["actual_collections_aed"] + 3600.0, 2)

    # Verify checkout restores room to Available
    ag_id = res.json()["agreement_id"]
    co = client.post(f"/api/agreements/{ag_id}/checkout", headers=mgr1_h)
    assert co.status_code == 200
    assert co.json()["room_status"] == "Available"


def test_scenario_3_outstanding_rental_payment_updates_dashboard(client: TestClient):
    mgr1_h = _login(client, "manager1@waharesidences.ae", "Manager@2026")
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")

    before_out = client.get("/api/dashboard", headers=owner_h).json()["kpis"]["outstanding_payments_aed"]

    invs = client.get(
        "/api/finance/invoices?building_id=BLD-03&status=Overdue&page=1&page_size=5",
        headers=mgr1_h,
    ).json()["invoices"]
    assert len(invs) > 0
    inv = invs[0]
    bal = inv["balance_aed"]

    pay = client.post(
        f"/api/finance/invoices/{inv['invoice_id']}/payments",
        json={"amount_aed": bal, "payment_method": "Bank Transfer"},
        headers=mgr1_h,
    )
    assert pay.status_code == 201, pay.text
    assert pay.json()["invoice_status"] == "Paid"
    assert pay.json()["remaining_balance_aed"] == 0.0

    after_out = client.get("/api/dashboard", headers=owner_h).json()["kpis"]["outstanding_payments_aed"]
    assert round(before_out - after_out, 2) == round(bal, 2)


def test_scenario_4_maintenance_lifecycle_updates_room_and_expenses(client: TestClient):
    mgr2_h = _login(client, "manager2@waharesidences.ae", "Manager@2026")
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")

    before_exp = client.get("/api/dashboard", headers=owner_h).json()["kpis"]["monthly_expenses_aed"]
    avail_room = client.get(
        "/api/buildings/BLD-04/rooms?status=Available&page=1&page_size=5",
        headers=mgr2_h,
    ).json()["rooms"][0]

    created = client.post(
        "/api/maintenance",
        json={
            "building_id": "BLD-04",
            "room_id": avail_room["room_id"],
            "title": "Chiller valve replacement",
            "description": "Valve leak detected during inspection",
            "assigned_to": "CoolTech Facilities UAE",
            "priority": "Urgent",
            "mark_room_unavailable": True,
            "estimated_cost_aed": 1600.0,
        },
        headers=mgr2_h,
    )
    assert created.status_code == 201, created.text
    assert created.json()["room_status"] == "Under maintenance"
    tid = created.json()["ticket_id"]

    # Complete ticket with actual cost AED 1,850 -> books expense & restores room to Available
    done = client.patch(
        f"/api/maintenance/{tid}",
        json={"status": "Completed", "actual_cost_aed": 1850.0},
        headers=mgr2_h,
    )
    assert done.status_code == 200, done.text
    assert done.json()["restored_room_status"] == "Available"
    assert done.json()["expense_id"] is not None

    after_exp = client.get("/api/dashboard", headers=owner_h).json()["kpis"]["monthly_expenses_aed"]
    assert round(after_exp - before_exp, 2) == 1850.0


def test_scenario_5_strict_backend_rbac_403_and_owner_reassignment(client: TestClient):
    mgr1_h = _login(client, "manager1@waharesidences.ae", "Manager@2026")
    mgr2_h = _login(client, "manager2@waharesidences.ae", "Manager@2026")
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")

    # Unauthenticated request blocked with 401
    assert client.get("/api/dashboard").status_code == 401

    # Manager 1 (BLD-01..03) tries to access Manager 2's building BLD-04 across endpoints -> ALL 403!
    assert client.get("/api/buildings/BLD-04", headers=mgr1_h).status_code == 403
    assert client.get("/api/buildings/BLD-04/rooms", headers=mgr1_h).status_code == 403
    assert client.get("/api/tenants?building_id=BLD-04", headers=mgr1_h).status_code == 403
    assert client.get("/api/finance/invoices?building_id=BLD-04", headers=mgr1_h).status_code == 403
    assert client.get("/api/maintenance?building_id=BLD-04", headers=mgr1_h).status_code == 403
    assert client.patch(
        "/api/buildings/BLD-04/manager",
        json={"manager_id": "USR-MGR-1"},
        headers=mgr1_h,
    ).status_code == 403

    # Owner reassigns BLD-04 to Manager 1 -> Manager 1 now has access, Manager 2 gets 403!
    re = client.patch(
        "/api/buildings/BLD-04/manager",
        json={"manager_id": "USR-MGR-1"},
        headers=owner_h,
    )
    assert re.status_code == 200
    assert client.get("/api/buildings/BLD-04", headers=mgr1_h).status_code == 200
    assert client.get("/api/buildings/BLD-04", headers=mgr2_h).status_code == 403


def test_reports_alerts_and_ai_assistant_rbac_scoping(client: TestClient):
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")
    mgr3_h = _login(client, "manager3@waharesidences.ae", "Manager@2026")

    alerts = client.get("/api/reports/alerts", headers=owner_h).json()
    assert len(alerts["overdue_payments"]) > 0
    assert len(alerts["expiring_agreements"]) > 0
    assert len(alerts["underperforming_buildings"]) >= 2
    assert len(alerts["significant_expenses"]) > 0

    ai_own = client.post(
        "/api/ai/ask",
        json={"question": "Which buildings are underperforming?"},
        headers=owner_h,
    ).json()
    assert ai_own["scope_buildings"] == 9
    assert "Al Waha" in ai_own["answer"]

    ai_m3 = client.post(
        "/api/ai/ask",
        json={"question": "Summarize my revenue and overdue rent"},
        headers=mgr3_h,
    ).json()
    assert ai_m3["scope_buildings"] == 3
    assert "live-answer-chat" not in str(ai_m3)


def test_enterprise_features_search_drawer_partial_pay_aging_csv_audit(client: TestClient):
    owner_h = _login(client, "owner@waharesidences.ae", "Owner@2026")
    mgr1_h = _login(client, "manager1@waharesidences.ae", "Manager@2026")

    # Global command search respects RBAC
    s_m1 = client.get("/api/search?q=0101", headers=mgr1_h).json()
    assert len(s_m1["rooms"]) > 0
    assert all(r["building_id"] in ("BLD-01", "BLD-02", "BLD-03") for r in s_m1["rooms"])

    # Room drawer detail works for permitted room and returns 403 for unassigned building
    r_ok = client.get("/api/buildings/rooms/BLD-01-R0101/detail", headers=mgr1_h)
    assert r_ok.status_code == 200
    assert "room" in r_ok.json() and "invoices" in r_ok.json()
    assert client.get("/api/buildings/rooms/BLD-04-R0101/detail", headers=mgr1_h).status_code == 403

    # Partial payment followed by final payment + checkout with deposit settlement
    inv = client.get("/api/finance/invoices?building_id=BLD-03&status=Overdue&page=1&page_size=5", headers=mgr1_h).json()["invoices"][0]
    half = round(inv["balance_aed"] / 2, 2)
    p1 = client.post(f"/api/finance/invoices/{inv['invoice_id']}/payments", json={"amount_aed": half}, headers=mgr1_h)
    assert p1.status_code == 201 and p1.json()["invoice_status"] == "Partial"
    p2 = client.post(f"/api/finance/invoices/{inv['invoice_id']}/payments", json={"amount_aed": round(inv["balance_aed"] - half, 2)}, headers=mgr1_h)
    assert p2.status_code == 201 and p2.json()["invoice_status"] == "Paid"

    # Overdue aging & CSV export
    aging = client.get("/api/finance/aging", headers=owner_h).json()
    assert len(aging["aging_buckets"]) == 3
    assert len(aging["expenses_by_category"]) >= 4
    csv_res = client.get("/api/finance/export/overdue.csv", headers=owner_h)
    assert csv_res.status_code == 200 and "Invoice ID" in csv_res.text

    # Audit trail records mutations
    aud = client.get("/api/audit", headers=owner_h).json()["logs"]
    actions = {l["action"] for l in aud}
    assert "RENT_PAYMENT_RECORDED" in actions
