# PROC-SOP-01: UAE Procurement, 3-Way Match & Inventory Replenishment Policy
**Effective Date:** 01 January 2026 | **Jurisdiction:** Dubai, United Arab Emirates | **Classification:** Synthetic Internal SOP

## [PROC-SOP-01 §1.1] Approved Vendor & Status Requirement
Only vendors holding `APPROVED` master status in the ERP vendor registry may have invoices posted or reorder purchase orders issued. Invoices from `SUSPENDED` or unlisted suppliers must be placed on compliance hold pending Procurement Lead review.

## [PROC-SOP-01 §2.1] Mandatory 3-Way Match Rule
Every goods-related vendor invoice in `AED` must match both an approved Purchase Order (`purchase_orders`) and an inspected Goods Receipt Note (`goods_receipts`). The billed quantity must not exceed the net accepted quantity (`received_qty - damaged_qty`) recorded on the Goods Receipt Note.

## [PROC-SOP-01 §2.2] Unit Price Variance Tolerance (2.0% Cap)
Vendor invoice unit prices in `AED` may exceed the Purchase Order agreed unit price by at most `2.0%` (`0.02`) to absorb minor local freight rounding. Any invoice with a unit price variance strictly greater than `2.0%` must NOT be posted to the General Ledger and must be routed as `PLACE_DISCREPANCY_HOLD` for human sign-off.

## [PROC-SOP-01 §3.1] Inventory Reorder Point Trigger
When an active warehouse SKU's `on_hand_qty` falls to or below its `reorder_point_qty`, the ERP agent may draft a replenishment Purchase Order proposal in `AED` for `2 * reorder_point_qty` units using the primary `APPROVED` vendor's catalogue unit cost, subject to mandatory human approval before PO creation.

## [PROC-SOP-01 §4.1] Domestic AED Scope & Foreign-Currency Limitation
This SOP governs domestic `AED`-denominated purchase orders and standard UAE Mainland or Free Zone deliveries only. This SOP contains NO approved rule for foreign-currency (`EUR`, `USD`, `GBP`) split-shipment customs duty waivers or uncontracted emergency demurrage surcharges; where a claim involves foreign-currency duty waivers without a signed contract addendum, the rule is silent and the agent must stop and escalate to the CFO / Legal Counsel.
