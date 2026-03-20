# O2C Skill — Table Selection & Reasoning Rules

## 1. WHICH INVOICE TABLE? (most common decision)

| Question signals | Use this table |
|------------------|----------------|
| "revenue", "billed", "invoice amounts", "total invoiced", "invoice count", "largest invoices" | **`zvsdinvdetail`** (DEFAULT) |
| "outstanding", "unpaid", "overdue", "clearing status", "open invoices", "accounts receivable" | **`zv_ar_invc_det`** |
| "payments collected", "received amount", "cash collected", "payment receipts" | **`zv_pay_coll_sum`** |
| "full lifecycle" / comparing invoiced AND collected | `zvsdinvdetail` + `zv_ar_invc_det` + `zv_pay_coll_sum` |

**DEFAULT**: When the user says "invoices" without qualifiers → **`zvsdinvdetail`**

---

## 2. LIFECYCLE QUERY — MANDATORY TABLE SETS

**"Compare invoiced vs collected" / "outstanding balance per project" / "revenue vs payments":**
- ❌ WRONG: select only `zvsdinvdetail` + `zvprj_overview` — this MISSES the payment chain
- ✅ CORE 3 tables: `zvsdinvdetail` + `zv_ar_invc_det` + `zv_pay_coll_sum`
  - `projectdefinition` and `projectdescription` are already on `zvsdinvdetail` — do NOT add `zvprj_overview` just for these
  - Only add `zvprj_overview` if you also need startdate/enddate/userstatuscode/projectprofile
- Join chain: `zvsdinvdetail.invoicenumber` = `zv_ar_invc_det.invoicenumber`
              → `zv_pay_coll_sum.refdocument` = `zv_ar_invc_det.accountinginvoicenumber`
- Payment amount column: `zv_pay_coll_sum.receivedamtbank_dc` — NOT on `zv_ar_invc_det`
- NOTE: "outstanding unpaid invoices by customer" (no project comparison) → `zv_ar_invc_det` ONLY

---

## 3. PROJECT-ONLY QUERIES (no invoice table needed)

Select **`zvprj_overview` ONLY** when question asks ONLY about:
- project names, list of projects, project status, Sales AM / person responsible
- project type (customer/capex/opex), start/end dates, active/completed projects, projects by org

❌ **DO NOT add `zvsdinvdetail`** unless the question also mentions revenue, invoices, or billed amounts.

---

## 4. WBS QUERIES

- WBS elements + status + completion date → `zvwbs_overview` only
- WBS with project description → `zvwbs_overview` + `zvprj_overview`
- WBS → Project join: `"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"`

---

## 5. INTENT → FILTER CODE MAPPING (apply exactly — no variations)

| User says | Exact filter to apply |
|-----------|-----------------------|
| "customer projects" | `"zvprj_overview"."projectprofile" = 'C000002'` |
| "capex projects" | `"zvprj_overview"."projectprofile" = 'C000001'` |
| "opex projects" | `"zvprj_overview"."projectprofile" = 'C000003'` |
| "active projects" | `"zvprj_overview"."userstatuscode" = 'E0010'` |
| "completed projects" | `"zvprj_overview"."userstatuscode" = 'E0018'` |
| "all projects" / "project names" / "end dates of projects" | **NO status filter at all** |

---

## 6. NAMED ENTITY → COLUMN (classify BEFORE writing WHERE clause)

| Entity type | Column | Table |
|-------------|--------|-------|
| Human name (e.g. "Sumit Kumar Chowdhary") | `projectpersonresponsiblename` ILIKE | `zvsdinvdetail` |
| Company/customer name (e.g. "Alibaba Cloud") | `customername` ILIKE | `zvsdinvdetail` |
| Project name (e.g. "Project Phoenix") | `projectdescription` ILIKE | `zvprj_overview` |
| SAP code / status code (e.g. "E0010") | exact `= 'E0010'` | whichever table |

---

## 7. MINIMAL JOIN RULE — COLUMNS ALREADY ON `zvsdinvdetail`

NEVER join `zvprj_overview` just to get: `customername`, `totalinvoiceamountdc`, `invoicedate`, `projectdefinition`, `projectdescription`, `projectpersonresponsiblename`, `projectapplicantname`.

An unnecessary INNER JOIN to `zvprj_overview` silently drops invoice rows without a project match → wrong totals.

---

## 8. AR OUTSTANDING INVOICE PATTERN (critical)

For "top customers by outstanding/unpaid invoices" queries using `zv_ar_invc_det`:
- **Unpaid filter**: `WHERE "clearingdocument" IS NULL` — this is the ONLY correct way to identify open/unpaid AR invoices
- **Paid filter**: `WHERE "clearingdocument" IS NOT NULL` — for cleared/paid invoices
- **Amount column**: `"totalinvoiceamountdc"` — use THIS to sum outstanding amounts. NOT `amountincompanycodecurrency` (that column does NOT exist on this table)
- **NO `debitcreditind`** on `zv_ar_invc_det` — that column is only on `zv_pay_coll_sum`

Example pattern:
```sql
SELECT "customername", COUNT(*) AS open_invoice_count, SUM("totalinvoiceamountdc") AS outstanding
FROM "1WAVDY30JV"."zv_ar_invc_det"
WHERE "clearingdocument" IS NULL AND "customername" IS NOT NULL
GROUP BY "customername"
ORDER BY outstanding DESC LIMIT 10
```

---

## 9. TOP ANTI-PATTERNS

| ❌ Wrong | ✓ Correct |
|----------|-----------|
| `zvsdinvdetail."personresponsiblename"` | `zvsdinvdetail."projectpersonresponsiblename"` |
| `zvsdinvdetail."applicantname"` | `zvsdinvdetail."projectapplicantname"` |
| `zvprj_overview."projectpersonresponsiblename"` | `zvsdinvdetail."projectpersonresponsiblename"` (only on zvsdinvdetail!) |
| Year filter: `EXTRACT(YEAR FROM "documentyear")` on SD invoice | `EXTRACT(YEAR FROM "invoicedate")` (no documentyear on zvsdinvdetail) |
| `zvwbs_overview."projectdefinition"` | `zvwbs_overview."projectexternalid"` |
| `zvwbs_overview."startdate"` or `"enddate"` | `zvwbs_overview."cdd"` (completion due date) |
| `SUM("totalinvoiceamountdc") WHERE "debitcreditindicator"='H'` | `SUM("totalinvoiceamountdc")` — no debitcreditindicator on zvsdinvdetail |
| `zv_ar_invc_det."receivedamtbank_dc"` | `zv_pay_coll_sum."receivedamtbank_dc"` |
| `zv_ar_invc_det."debitcreditind"` filter for unpaid | `zv_ar_invc_det."clearingdocument" IS NULL` |
| `zv_ar_invc_det."amountincompanycodecurrency"` | `zv_ar_invc_det."totalinvoiceamountdc"` |
