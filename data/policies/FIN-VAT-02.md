# FIN-VAT-02: UAE Finance, 5% Value Added Tax (VAT) & Invoice Control Policy
**Effective Date:** 01 January 2026 | **Jurisdiction:** United Arab Emirates (FTA Compliance) | **Classification:** Synthetic Internal SOP

## [FIN-VAT-02 §1.1] Valid 15-Digit UAE Tax Registration Number (TRN)
Every taxable domestic supplier invoice must carry a valid 15-digit numeric UAE Tax Registration Number (`TRN`) beginning with `100` that matches the supplier's master record in `vendors.trn` exactly. Any missing, malformed, or mismatched TRN constitutes a tax compliance error and requires `PLACE_DISCREPANCY_HOLD`.

## [FIN-VAT-02 §1.2] Standard 5.0% UAE VAT Calculation Check
Standard-rated UAE domestic supplies must apply `5.0%` VAT on the net `AED` subtotal, within an arithmetic rounding tolerance of `AED 1.00`. If billed VAT deviates from `5.0%` of the invoice subtotal by more than `AED 1.00`, the invoice must be flagged as a VAT calculation error and placed on `PLACE_DISCREPANCY_HOLD`.

## [FIN-VAT-02 §2.1] Duplicate Invoice Prevention Control
No two vendor invoices from the same supplier may share the same `vendor_invoice_number` once open, approved, or posted in the ERP. If a duplicate `vendor_invoice_number` is detected for the same `vendor_id`, the agent must block ledger posting and propose `REJECT_DUPLICATE_INVOICE` for Finance Controller sign-off.
