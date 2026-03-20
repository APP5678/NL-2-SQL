# SAP P2P (Procure-to-Pay) Domain Skill

## Overview
Full lifecycle: Purchase Requisition → Purchase Order → Goods Receipt → MM Invoice → AP Invoice → AP Payment.
P2P covers all supplier/vendor-related procurement spend.

---

## Table Reference (exact PostgreSQL lowercase names)

| Table | Business Name | Primary Key | Purpose |
|-------|--------------|-------------|---------|
| `zvpurreqdet` | Purchase Requisition | `purchaserequisition`, `requisitionitem` | PR lines: quantities, prices, delivery dates, material |
| `zv_purch_order` | Purchase Order | `purchasingdocument`, `item` | PO lines: supplier, amounts, quantities, status |
| `zv_goods_receipt` | Goods Receipt / Material Document | `materialdocument`, `materialdocitem`, `materialdocyear` | GR/GI/stock transfers |
| `zv_matdoc_ser` | Equipment Serial Numbers | `materialdocument`, `materialdocitem`, `materialdocyear`, `objectcounters` | Serial number tracking for materials |
| `zmm_invc_det` | MM Invoice Document | `invoicedocumentno`, `invoiceitem` | Purchase invoice lines from Materials Management |
| `zv_ap_invc_det` | AP Invoice | `accountinginvoicenumber`, `companycode`, `documentyear`, `itemno` | Finance/AP invoice postings |
| `zv_ap_payment` | AP Payment | `companycode`, `documentnumber`, `documentyear`, `itemno` | Supplier payment documents |

---

## Year/Date Filtering

| Table | Year Filter | Date Filter Column |
|-------|------------|-------------------|
| `zvpurreqdet` | `EXTRACT(YEAR FROM "requisitiondate") = 2025` | `requisitiondate` (PR creation), `releasedate` (approval date), `deliverydate` (requested delivery) |
| `zv_purch_order` | `EXTRACT(YEAR FROM "createdon") = 2025` | `createdon` (PO creation date), `documentdate`, `poitemdeliverydate` (expected delivery) |
| `zv_goods_receipt` | `EXTRACT(YEAR FROM "postingdate") = 2025` | `postingdate` (GR posting date), `documentdate` |
| `zmm_invc_det` | `"fiscalyear" = 2025` (integer column) | `postingdate`, `documentdate` |
| `zv_ap_invc_det` | `EXTRACT(YEAR FROM "invoicedate") = 2025` | `invoicedate`, `invoiceduedate`, `postingdate` |
| `zv_ap_payment` | `EXTRACT(YEAR FROM "paidondate") = 2025` | `paidondate` (payment date), `documentdate` |

**CRITICAL**: For `zv_purch_order` year filtering, use `createdon`. For `zmm_invc_det`, use integer `fiscalyear` directly (no EXTRACT needed).

---

## Amount & Price Fields

| Table | Column | Notes |
|-------|--------|-------|
| `zvpurreqdet` | `valuationprice` | Unit price on the PR |
| `zvpurreqdet` | `quantityrequested` | Quantity on PR — multiply with `valuationprice` for total |
| `zv_purch_order` | `netordervalue` | Net PO line value (already total per line) |
| `zv_purch_order` | `grossordervalue` | Gross PO value including taxes |
| `zv_purch_order` | `netorderprice` | Unit price on PO |
| `zv_goods_receipt` | `amountinlocalcurrency` | GR value in local currency |
| `zmm_invc_det` | `amount` | Invoice line amount — use with `debitcreditindicator` |
| `zmm_invc_det` | `debitcreditindicator` | 'H' = Credit (supplier invoice), 'S' = Debit reversal |
| `zv_ap_invc_det` | `totalinvoiceamountdc` | AP invoice amount in document currency |
| `zv_ap_invc_det` | `debitcreditindicator` | Credit/Debit indicator for AP posting |
| `zv_ap_payment` | `receivedamtbank_dc` | Payment amount in document currency |

**IMPORTANT**: Unlike O2C, P2P does have `debitcreditindicator` in `zmm_invc_det` and `zv_ap_invc_det`.
- For supplier invoices: use `zmm_invc_det.debitcreditindicator = 'H'` to filter payables.

---

## Key Additional Columns

### `zv_purch_order` (Purchase Order)
| Column | Business Name | Notes |
|--------|--------------|-------|
| `suppliername` | Supplier / Vendor Name | Use `ILIKE '%name%'` for search |
| `supplier` | Supplier Code (vendor number) | TEXT — exact match |
| `createdon` | PO Creation Date | Use for year/date filtering on POs |
| `poitemdeliverydate` | Expected Delivery Date | Per-line delivery date |
| `docprocessingstate` | PO Processing Status | Open/processed indicator |
| `grossordervalue` | Gross PO Value | Total including taxes |
| `netordervalue` | Net PO Value | Total excluding taxes |

### `zvpurreqdet` (Purchase Requisition)
| Column | Business Name | Notes |
|--------|--------------|-------|
| `requisitiondate` | PR Creation Date | Use for year/date filtering on PRs |
| `releasedate` | PR Approval Date | When the PR was approved/released |
| `deliverydate` | Requested Delivery Date | Requested delivery date on the PR |
| `suppliername` | Preferred Supplier Name | Vendor name on PR (if assigned) |

### `zv_goods_receipt` (Goods Receipt)
| Column | Business Name | Notes |
|--------|--------------|-------|
| `suppliername` | Supplier Name | Vendor who delivered goods — use `ILIKE` for search |
| `postingdate` | GR Posting Date | Date goods were received |

---

## WBS Join Note (CRITICAL for P2P)

`zv_purch_order` and `zvpurreqdet` use `wbselementid` (text) to reference WBS elements — NOT `wbselement`.
`zvwbs_overview` uses `wbselement` (integer) as its primary key.

**Direct join from PO/PR to `zvwbs_overview` requires a cast**:
```sql
-- PO → WBS (cast required due to type mismatch)
"zv_purch_order"."wbselementid"::INTEGER = "zvwbs_overview"."wbselement"

-- PR → WBS (cast required)
"zvpurreqdet"."wbselementid"::INTEGER = "zvwbs_overview"."wbselement"
```

`zv_goods_receipt` has `wbselement` as TEXT — also requires a cast to join with `zvwbs_overview`.

---

## Verified Join Paths

```sql
-- PR → PO (by PO reference on PR)
"zvpurreqdet"."purchaseorder" = "zv_purch_order"."purchasingdocument"
AND "zvpurreqdet"."purchaseorderitem" = "zv_purch_order"."item"

-- PO → Goods Receipt
"zv_purch_order"."purchasingdocument" = "zv_goods_receipt"."purchaseorder"

-- PO → MM Invoice (direct PO-to-invoice link)
"zv_purch_order"."purchasingdocument" = "zmm_invc_det"."purchasingdocument"

-- MM Invoice → AP Invoice
"zmm_invc_det"."invoicedocumentno" = "zv_ap_invc_det"."referencedocument"

-- AP Invoice → AP Payment
"zv_ap_invc_det"."accountinginvoicenumber" = "zv_ap_payment"."referencedocument"

-- GR → Material Serial Numbers
"zv_goods_receipt"."materialdocument" = "zv_matdoc_ser"."materialdocument"
AND "zv_goods_receipt"."materialdocitem" = "zv_matdoc_ser"."materialdocitem"
AND "zv_goods_receipt"."materialdocyear" = "zv_matdoc_ser"."materialdocyear"
```

---

## Status Fields

| Table | Column | Meaning |
|-------|--------|---------|
| `zvpurreqdet` | `processingstate` | PR processing status |
| `zvpurreqdet` | `closed` | 'X' = PR is closed |
| `zv_purch_order` | `docprocessingstate` | PO processing status |
| `zv_purch_order` | `deliverycompleted` | 'X' = fully delivered |
| `zv_purch_order` | `deletionindicator` | 'L' = PO line deleted |
| `zv_ap_invc_det` | `clearingdocument` | NULL = unpaid; NOT NULL = cleared/paid |
| `zv_ap_invc_det` | `clearingdate` | Date payment was cleared |

---

## Intent Mapping (Synonyms)

| User Intent | Table | Column | Filter |
|------------|-------|--------|--------|
| "Purchase spend" / "Procurement cost" | `zv_purch_order` | `netordervalue` | None |
| "Open POs" / "Pending purchase orders" | `zv_purch_order` | all | `docprocessingstate` not fully processed |
| "Goods received" / "Deliveries" | `zv_goods_receipt` | `amountinlocalcurrency` | `debitcreditindicator = 'S'` (goods in) |
| "Supplier invoices" | `zmm_invc_det` | `amount` | `debitcreditindicator = 'H'` |
| "Outstanding AP" / "Unpaid supplier invoices" | `zv_ap_invc_det` | `totalinvoiceamountdc` | `clearingdocument IS NULL` |
| "Payments made" / "Supplier payments" | `zv_ap_payment` | `receivedamtbank_dc` | None |

---

## SQL Rules for P2P

1. All column names are **lowercase** — double-quote them
2. `purchaserequisition` is TEXT — wrap in single quotes: `'0010012345'`
3. `purchasingdocument` (PO number) is TEXT
4. `materialdocument` (GR number) is TEXT
5. Use `ILIKE '%value%'` for supplier name, material description searches
6. For spend totals on MM invoices: `SUM("amount") WHERE "debitcreditindicator" = 'H'`

---

## Example Queries (correct actual column names)

### 1. Total PO value by supplier
```sql
SELECT
    "suppliername",
    COUNT(DISTINCT "purchasingdocument") AS po_count,
    SUM("netordervalue") AS total_po_value
FROM "1WAVDY30JV"."zv_purch_order"
GROUP BY "suppliername"
ORDER BY total_po_value DESC
LIMIT 20;
```

### 2. POs not yet fully goods-received
```sql
SELECT
    po."purchasingdocument",
    po."suppliername",
    po."netordervalue",
    po."materialdescription"
FROM "1WAVDY30JV"."zv_purch_order" po
LEFT JOIN "1WAVDY30JV"."zv_goods_receipt" gr
    ON po."purchasingdocument" = gr."purchaseorder"
WHERE gr."materialdocument" IS NULL
  AND po."deletionindicator" IS NULL
LIMIT 100;
```

### 3. Outstanding AP invoices (unpaid)
```sql
SELECT
    ap."vendorname",
    ap."accountinginvoicenumber",
    ap."invoicedate",
    ap."invoiceduedate",
    ap."totalinvoiceamountdc"
FROM "1WAVDY30JV"."zv_ap_invc_det" ap
WHERE ap."clearingdocument" IS NULL
ORDER BY ap."invoiceduedate"
LIMIT 100;
```

### 4. PR to PO to Invoice full chain
```sql
SELECT
    pr."purchaserequisition",
    pr."requisitionitem",
    pr."materialdescription",
    po."purchasingdocument",
    po."netordervalue",
    inv."invoicedocumentno",
    inv."amount" AS invoice_amount
FROM "1WAVDY30JV"."zvpurreqdet" pr
LEFT JOIN "1WAVDY30JV"."zv_purch_order" po
    ON pr."purchaseorder" = po."purchasingdocument"
    AND pr."purchaseorderitem" = po."item"
LEFT JOIN "1WAVDY30JV"."zmm_invc_det" inv
    ON po."purchasingdocument" = inv."purchasingdocument"
WHERE pr."materialdescription" ILIKE '%server%'
LIMIT 100;
```

### 5. AP payments made to a supplier
```sql
SELECT
    pay."vendorname",
    pay."documentnumber",
    pay."paidondate",
    pay."receivedamtbank_dc",
    pay."paymentmode"
FROM "1WAVDY30JV"."zv_ap_payment" pay
WHERE pay."vendorname" ILIKE '%supplier name%'
ORDER BY pay."paidondate" DESC
LIMIT 100;
```
