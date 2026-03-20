# P2P Skill — Table Selection & Reasoning Rules

## 1. TABLE PRIMACY: Which Table for What Intent?

| Question signals | PRIMARY table | Key amount column |
|------------------|---------------|-------------------|
| "PO value", "purchase order value", "spend by supplier", "top suppliers by PO" | **`zv_purch_order`** | `netordervalue`, `grossordervalue` |
| "purchase requisitions", "PRs", "PR status", "unraised POs" | **`zvpurreqdet`** | `valuationprice × quantityrequested` |
| "goods received", "deliveries", "GR amount" | **`zv_goods_receipt`** | `amountinlocalcurrency` |
| "MM invoices", "supplier invoices (purchasing)" | **`zmm_invc_det`** | `amount WHERE debitcreditindicator='H'` |
| "AP invoices", "unpaid AP", "outstanding payables" | **`zv_ap_invc_det`** | `totalinvoiceamountdc` |
| "payments to vendors", "AP payments made" | **`zv_ap_payment`** | `receivedamtbank_dc` |

❌ **CRITICAL**: `zmm_invc_det` does NOT have `netordervalue` or `grossordervalue`. Those columns exist ONLY on `zv_purch_order`. A query for "PO value by supplier" MUST use `zv_purch_order`.

---

## 2. LIFECYCLE QUERY PATTERNS

**"Top N suppliers by PO value" with lifecycle breakdown:**
- ❌ WRONG: select `zmm_invc_det` + `zv_ap_payment` only — misses `zv_purch_order` (PO value source)
- ✅ CORRECT: 4 tables using CTE approach (NOT FK joins):
  - `zv_purch_order` (PO value, anchor by `suppliername`)
  - `zv_goods_receipt` (GR amount = `amountinlocalcurrency`, group by `suppliername`)
  - `zmm_invc_det` (MM invoice = `amount WHERE debitcreditindicator = 'H'`, group by `invoicingparty`)
  - `zv_ap_payment` (payment = `receivedamtbank_dc`, group by `vendorname`)
- CRITICAL: These 4 tables do NOT share FK join columns — use SEPARATE CTEs aggregated per supplier, then LEFT JOIN by supplier name. Do NOT try to join them via purchasingdocument or any other FK.
- Pattern: WITH top_suppliers AS (... FROM zv_purch_order LIMIT 5), gr_agg AS (... FROM zv_goods_receipt), ap_agg AS (... FROM zv_ap_payment), then SELECT FROM top_suppliers LEFT JOIN gr_agg ON suppliername LEFT JOIN ap_agg ON vendorname

**"PR to PO conversion" / "which PRs have no PO":**
- PRIMARY: `zvpurreqdet`, LEFT JOIN `zv_purch_order`
- Join: `zvpurreqdet.purchaseorder = zv_purch_order.purchasingdocument`
- Pending (no PO): `WHERE pr."purchaseorder" IS NULL OR pr."purchaseorder" = ''`

---

## 3. DATE FILTER → CORRECT COLUMN

| Table | Year filter |
|-------|-------------|
| `zv_purch_order` | `EXTRACT(YEAR FROM "createdon") = 2024` |
| `zvpurreqdet` | `EXTRACT(YEAR FROM "requisitiondate") = 2024` |
| `zv_goods_receipt` | `EXTRACT(YEAR FROM "postingdate") = 2024` |
| `zmm_invc_det` | `"fiscalyear" = 2024` (integer — no EXTRACT needed) |
| `zv_ap_invc_det` | `EXTRACT(YEAR FROM "invoicedate") = 2024` |
| `zv_ap_payment` | `EXTRACT(YEAR FROM "paidondate") = 2024` |

---

## 4. WBS TYPE MISMATCH — CAST REQUIRED

`zvwbs_overview.wbselement` is INTEGER (authoritative PK). P2P tables use TEXT:
- `zv_purch_order.wbselementid` (TEXT, different column name) → join: `"wbselementid"::INTEGER = "zvwbs_overview"."wbselement"`
- `zvpurreqdet.wbselementid` (TEXT) → same cast
- `zv_goods_receipt.wbselement` (TEXT) → `"wbselement"::INTEGER = "zvwbs_overview"."wbselement"`

---

## 5. TOP ANTI-PATTERNS

| ❌ Wrong | ✓ Correct |
|----------|-----------|
| `zmm_invc_det."netordervalue"` | `zv_purch_order."netordervalue"` |
| `zv_pay_coll_sum."debitcreditindicator"` | `zv_pay_coll_sum."debitcreditind"` (abbreviated) |
| `EXTRACT(YEAR FROM po."documentdate")` for PO year | `EXTRACT(YEAR FROM po."createdon")` |
| GR→WBS without cast | `gr."wbselement"::INTEGER = wbs."wbselement"` |
