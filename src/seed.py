from __future__ import annotations

import json
import sqlite3
from src.db import get_connection, init_db, reset_db
from src.erp.audit import append_audit_event


def seed_if_empty() -> bool:
    init_db()
    with get_connection() as conn:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM vendors").fetchone()["cnt"]
        if existing > 0:
            return False
        _populate_synthetic_uae_erp(conn)
        return True


def reseed_clean() -> None:
    reset_db()
    with get_connection() as conn:
        _populate_synthetic_uae_erp(conn)


def _populate_synthetic_uae_erp(conn: sqlite3.Connection) -> None:
    base_ts = "2026-12-17T08:00:00+00:00"

    vendors = [
        (
            "VND-DXB-101",
            "ALNOOR-DXB",
            "Al Noor Building Materials LLC",
            "100492817300003",
            "APPROVED",
            "AED",
            30,
            "Dubai",
        ),
        (
            "VND-DXB-102",
            "GULFHORIZON-DIC",
            "Gulf Horizon IT Trading FZ-LLC",
            "100837465100003",
            "APPROVED",
            "AED",
            30,
            "Dubai",
        ),
        (
            "VND-AUH-103",
            "EMIRATESHOSP-AUH",
            "Emirates Hospitality Supplies PJSC",
            "100619283700003",
            "APPROVED",
            "AED",
            45,
            "Abu Dhabi",
        ),
        (
            "VND-SHJ-104",
            "CRESCENT-SAIF",
            "Crescent Logistics & Freight FZE",
            "100991234500003",
            "SUSPENDED",
            "AED",
            15,
            "Sharjah",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO vendors (
            vendor_id, code, name, trn, status, currency, payment_terms_days, emirate
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        vendors,
    )

    items = [
        (
            "SKU-IT-401",
            "Latitude 7450 Arabic/English Business Laptop",
            "IT Hardware",
            "VND-DXB-102",
            4200.00,
            18,
            10,
            "DXB-JAFZA-WH1",
        ),
        (
            "SKU-HSP-205",
            "Egyptian Cotton Hotel King Linen Set (600TC)",
            "Hospitality Textile",
            "VND-AUH-103",
            380.00,
            6,
            15,
            "DXB-ALQUOZ-WH2",
        ),
        (
            "SKU-BLD-110",
            "Fire-Rated Acoustic Ceiling Tile Carton",
            "Facilities & Fit-Out",
            "VND-DXB-101",
            245.00,
            85,
            30,
            "DXB-DIC-WH3",
        ),
        (
            "SKU-NET-309",
            "Enterprise 24-Port PoE+ Managed Switch",
            "IT Networking",
            "VND-DXB-102",
            3100.00,
            12,
            5,
            "DXB-JAFZA-WH1",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO inventory_items (
            sku, name, category, primary_vendor_id, unit_cost_aed,
            on_hand_qty, reorder_point_qty, warehouse_location
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        items,
    )

    pos = [
        (
            "PO-2026-501",
            "VND-DXB-102",
            "Finance & Procurement",
            "SKU-IT-401",
            5,
            4200.00,
            21000.00,
            1050.00,
            22050.00,
            "AED",
            "APPROVED",
            "2026-12-10T09:15:00+00:00",
        ),
        (
            "PO-2026-502",
            "VND-DXB-101",
            "Finance & Procurement",
            "SKU-BLD-110",
            40,
            245.00,
            9800.00,
            490.00,
            10290.00,
            "AED",
            "APPROVED",
            "2026-12-11T11:00:00+00:00",
        ),
        (
            "PO-2026-503",
            "VND-AUH-103",
            "Finance & Procurement",
            "SKU-HSP-205",
            20,
            380.00,
            7600.00,
            380.00,
            7980.00,
            "AED",
            "APPROVED",
            "2026-12-12T10:30:00+00:00",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO purchase_orders (
            po_number, vendor_id, department, sku, ordered_qty,
            agreed_unit_price_aed, subtotal_aed, vat_aed, total_aed,
            currency, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        pos,
    )

    grns = [
        ("GRN-2026-901", "PO-2026-501", 5, 0, "2026-12-14", "Khalid Al Hammadi"),
        ("GRN-2026-902", "PO-2026-502", 40, 0, "2026-12-15", "Khalid Al Hammadi"),
        ("GRN-2026-903", "PO-2026-503", 20, 0, "2026-12-16", "Mariam Al Nuaimi"),
    ]
    conn.executemany(
        """
        INSERT INTO goods_receipts (
            grn_number, po_number, received_qty, damaged_qty, received_date, inspected_by
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        grns,
    )

    cases = [
        {
            "case_id": "CASE-2026-001",
            "case_type": "VENDOR_INVOICE",
            "department": "Finance & Procurement",
            "title": "Gulf Horizon IT — Invoice INV-GH-8841 (5x Business Laptops, Clean 3-Way Match)",
            "submitted_by": "Accounts Payable Inbox",
            "amount_aed": 21000.00,
            "vat_aed": 1050.00,
            "currency": "AED",
            "manual_baseline_seconds": 840,
            "payload": {
                "vendor_id": "VND-DXB-102",
                "vendor_invoice_number": "INV-GH-8841",
                "invoice_trn": "100837465100003",
                "po_number": "PO-2026-501",
                "grn_number": "GRN-2026-901",
                "sku": "SKU-IT-401",
                "billed_qty": 5,
                "billed_unit_price_aed": 4200.00,
                "subtotal_aed": 21000.00,
                "vat_aed": 1050.00,
                "total_aed": 22050.00,
                "special_exception": None,
            },
        },
        {
            "case_id": "CASE-2026-002",
            "case_type": "VENDOR_INVOICE",
            "department": "Finance & Procurement",
            "title": "Al Noor Building Materials — Invoice INV-AN-3319 (+8.16% Unit Price Overcharge)",
            "submitted_by": "Accounts Payable Inbox",
            "amount_aed": 10600.00,
            "vat_aed": 530.00,
            "currency": "AED",
            "manual_baseline_seconds": 900,
            "payload": {
                "vendor_id": "VND-DXB-101",
                "vendor_invoice_number": "INV-AN-3319",
                "invoice_trn": "100492817300003",
                "po_number": "PO-2026-502",
                "grn_number": "GRN-2026-902",
                "sku": "SKU-BLD-110",
                "billed_qty": 40,
                "billed_unit_price_aed": 265.00,
                "subtotal_aed": 10600.00,
                "vat_aed": 530.00,
                "total_aed": 11130.00,
                "special_exception": None,
            },
        },
        {
            "case_id": "CASE-2026-003",
            "case_type": "VENDOR_INVOICE",
            "department": "Finance & Procurement",
            "title": "Emirates Hospitality Supplies — Invoice INV-EHS-7720 (TRN Mismatch & 8.5% VAT Error)",
            "submitted_by": "Accounts Payable Inbox",
            "amount_aed": 7600.00,
            "vat_aed": 646.00,
            "currency": "AED",
            "manual_baseline_seconds": 960,
            "payload": {
                "vendor_id": "VND-AUH-103",
                "vendor_invoice_number": "INV-EHS-7720",
                "invoice_trn": "100000999800001",
                "po_number": "PO-2026-503",
                "grn_number": "GRN-2026-903",
                "sku": "SKU-HSP-205",
                "billed_qty": 20,
                "billed_unit_price_aed": 380.00,
                "subtotal_aed": 7600.00,
                "vat_aed": 646.00,
                "total_aed": 8246.00,
                "special_exception": None,
            },
        },
        {
            "case_id": "CASE-2026-004",
            "case_type": "VENDOR_INVOICE",
            "department": "Finance & Procurement",
            "title": "Gulf Horizon IT — Re-submitted Invoice INV-GH-8841 (Duplicate Invoice Control)",
            "submitted_by": "Vendor Portal Upload",
            "amount_aed": 21000.00,
            "vat_aed": 1050.00,
            "currency": "AED",
            "manual_baseline_seconds": 780,
            "payload": {
                "vendor_id": "VND-DXB-102",
                "vendor_invoice_number": "INV-GH-8841",
                "invoice_trn": "100837465100003",
                "po_number": "PO-2026-501",
                "grn_number": "GRN-2026-901",
                "sku": "SKU-IT-401",
                "billed_qty": 5,
                "billed_unit_price_aed": 4200.00,
                "subtotal_aed": 21000.00,
                "vat_aed": 1050.00,
                "total_aed": 22050.00,
                "special_exception": None,
            },
        },
        {
            "case_id": "CASE-2026-005",
            "case_type": "VENDOR_INVOICE",
            "department": "Finance & Procurement",
            "title": "Al Noor Building Materials — EUR Split-Shipment Jebel Ali Customs Duty Waiver (Rule Silent)",
            "submitted_by": "Import Logistics Desk",
            "amount_aed": 57720.00,
            "vat_aed": 0.00,
            "currency": "EUR",
            "manual_baseline_seconds": 1200,
            "payload": {
                "vendor_id": "VND-DXB-101",
                "vendor_invoice_number": "INV-AN-EUR-99",
                "invoice_trn": "100492817300003",
                "po_number": "PO-2026-502",
                "grn_number": "GRN-2026-902",
                "sku": "SKU-BLD-110",
                "billed_qty": 40,
                "billed_unit_price_aed": 1443.00,
                "subtotal_aed": 57720.00,
                "vat_aed": 0.00,
                "total_aed": 57720.00,
                "foreign_amount_eur": 14800.00,
                "special_exception": "FOREIGN_CURRENCY_CUSTOMS_DUTY_WAIVER_NO_ADDENDUM",
            },
        },
        {
            "case_id": "CASE-2026-006",
            "case_type": "HR_POLICY_REQUEST",
            "department": "HR & Operations",
            "title": "Fatima Al Mansoori — Annual Economy Airfare Reimbursement (AED 2,950)",
            "submitted_by": "Fatima Al Mansoori (EMP-DXB-042)",
            "amount_aed": 2950.00,
            "vat_aed": 0.00,
            "currency": "AED",
            "manual_baseline_seconds": 600,
            "payload": {
                "employee_id": "EMP-DXB-042",
                "employee_name": "Fatima Al Mansoori",
                "request_category": "ANNUAL_AIRFARE",
                "tenure_months": 18,
                "claimed_amount_aed": 2950.00,
                "receipt_attached": True,
                "manager_endorsed": True,
            },
        },
        {
            "case_id": "CASE-2026-007",
            "case_type": "INVENTORY_REORDER",
            "department": "Supply Chain",
            "title": "Low-Stock Trigger — SKU-HSP-205 Hotel King Linen Set (6 on hand <= 15 reorder point)",
            "submitted_by": "DXB-ALQUOZ-WH2 Stock Monitor",
            "amount_aed": 11400.00,
            "vat_aed": 570.00,
            "currency": "AED",
            "manual_baseline_seconds": 660,
            "payload": {
                "sku": "SKU-HSP-205",
                "warehouse_location": "DXB-ALQUOZ-WH2",
                "requested_by_warehouse_lead": "Mariam Al Nuaimi",
            },
        },
        {
            "case_id": "CASE-2026-008",
            "case_type": "HR_POLICY_REQUEST",
            "department": "HR & Operations",
            "title": "Rami Haddad — Overseas Sabbatical Relocation & Foreign Tax Equalisation Stipend (Rule Silent)",
            "submitted_by": "Rami Haddad (EMP-DXB-089)",
            "amount_aed": 18000.00,
            "vat_aed": 0.00,
            "currency": "AED",
            "manual_baseline_seconds": 1080,
            "payload": {
                "employee_id": "EMP-DXB-089",
                "employee_name": "Rami Haddad",
                "request_category": "OVERSEAS_SABBATICAL_TAX_EQUALISATION",
                "tenure_months": 26,
                "claimed_amount_aed": 18000.00,
                "receipt_attached": False,
                "manager_endorsed": True,
            },
        },
    ]

    for c in cases:
        conn.execute(
            """
            INSERT INTO erp_cases (
                case_id, case_type, department, title, submitted_by,
                amount_aed, vat_aed, currency, payload_json, status,
                manual_baseline_seconds, processing_ms, errors_caught_count,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, NULL, 0, ?, ?)
            """,
            (
                c["case_id"],
                c["case_type"],
                c["department"],
                c["title"],
                c["submitted_by"],
                c["amount_aed"],
                c["vat_aed"],
                c["currency"],
                json.dumps(c["payload"], sort_keys=True),
                c["manual_baseline_seconds"],
                base_ts,
                base_ts,
            ),
        )

    append_audit_event(
        conn,
        actor="SYSTEM_SEED",
        actor_role="ERP Bootstrap",
        event_type="SYNTHETIC_DATASET_INITIALIZED",
        records_read=[
            "vendors(4)",
            "inventory_items(4)",
            "purchase_orders(3)",
            "goods_receipts(3)",
            "erp_cases(8)",
        ],
        citations=[],
        payload={
            "note": "Initialized 100% synthetic UAE multi-department ERP dataset.",
            "cases_seeded": len(cases),
        },
        timestamp=base_ts,
    )
