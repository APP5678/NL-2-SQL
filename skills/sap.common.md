# SAP Common Rules (Cross-Domain)

## Overview
This file covers entities and join paths that span multiple SAP domains (O2C, P2P, R2R).
Always loaded alongside domain-specific skill files.

---

## Cross-Domain Entities

### Project (`projectdefinition`)
Projects exist across O2C and R2R tables. The join key is `projectdefinition`.

| Table | Domain | `projectdefinition` Type | Notes |
|-------|--------|--------------------------|-------|
| `zvprj_overview` | O2C | TEXT | Project master — names, dates, org data |
| `zvwbs_overview` | O2C | N/A — uses `projectexternalid` (TEXT) instead | WBS elements; join to zvprj_overview via `"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"` |
| `zvquotationdet` | O2C | TEXT | Quotation lines |
| `zv_contract` | O2C | TEXT | Contract lines |
| `zvbillplandet` | O2C | TEXT | Billing plan milestones |
| `zvsdinvdetail` | O2C | TEXT | SD invoices |
| `zv_ar_invc_det` | O2C | TEXT | AR invoices |
| `zgldetailvw` | R2R | **INTEGER** | GL postings — cast or compare carefully |
| `zassest_det_rep` | R2R | **INTEGER** | Asset transactions |
| `zbudgtplnrpt` | R2R | **INTEGER** | Budget plan |

**CRITICAL**: `projectdefinition` is TEXT in O2C tables but INTEGER in R2R tables.
When joining O2C and R2R tables on `projectdefinition`, cast the R2R side:
```sql
"zvprj_overview"."projectdefinition" = "zgldetailvw"."projectdefinition"::TEXT
```

### WBS Element (`wbselement`)
WBS (Work Breakdown Structure) elements appear across all three domains. **Column names and types vary by table — always check before joining.**

| Table | Domain | Column Name | Type | Notes |
|-------|--------|-------------|------|-------|
| `zvwbs_overview` | O2C | `wbselement` | **INTEGER** | Primary key — the authoritative WBS table |
| `zvwbs_overview` | O2C | `wbselementexternalid` | TEXT | Text external ID |
| `zvquotationdet` | O2C | `wbselement` | INT/TEXT | Join key to `zvwbs_overview` |
| `zvsdinvdetail` | O2C | — | — | Has WBS status fields (`wbsuserstatuscode`, `wbsuserstatustext`) but NO `wbselement` join column |
| `zv_ar_invc_det` | O2C | `wbselement` | TEXT | Cast to INT to join `zvwbs_overview` |
| `zv_purch_order` | P2P | `wbselementid` | TEXT | Different column name — cast to INT for join |
| `zvpurreqdet` | P2P | `wbselementid` | TEXT | Different column name — cast to INT for join |
| `zv_goods_receipt` | P2P | `wbselement` | TEXT | Same name as O2C but TEXT — cast to INT for join |
| `zgldetailvw` | R2R | `wbselement` | INT/TEXT | Join directly to `zvwbs_overview.wbselement` |
| `zfaatpvalview` | R2R | `wbselement` | INT/TEXT | Join directly to `zvwbs_overview.wbselement` |
| `zassest_det_rep` | R2R | `wbselement` | INT/TEXT | Join directly to `zvwbs_overview.wbselement` |

**CRITICAL join patterns**:
```sql
-- P2P (PO/PR) → WBS: different column name + cast required
"zv_purch_order"."wbselementid"::INTEGER = "zvwbs_overview"."wbselement"
"zvpurreqdet"."wbselementid"::INTEGER = "zvwbs_overview"."wbselement"

-- P2P GR → WBS: same column name but TEXT cast required
"zv_goods_receipt"."wbselement"::INTEGER = "zvwbs_overview"."wbselement"

-- O2C AR Invoice → WBS: TEXT cast required
"zv_ar_invc_det"."wbselement"::INTEGER = "zvwbs_overview"."wbselement"
```

For WBS-level detail, join through `zvwbs_overview` or `zvquotationdet`.

---

## Cross-Domain Join Paths

### O2C Project + R2R GL (Project revenue vs GL postings)
```sql
-- Project overview to GL detail (mind the type difference)
"zvprj_overview"."projectdefinition" = "zgldetailvw"."projectdefinition"::TEXT

-- SD Invoice to GL (via project)
"zvsdinvdetail"."projectdefinition" = "zgldetailvw"."projectdefinition"::TEXT
```

### O2C + R2R via WBS
```sql
-- WBS overview to GL detail
"zvwbs_overview"."wbselement" = "zgldetailvw"."wbselement"

-- Quotation to GL via WBS
"zvquotationdet"."wbselement" = "zgldetailvw"."wbselement"
```

---

## Shared Column Names Across Domains

These columns appear in tables from multiple domains. They often have the **same name** but may have different types or semantics:

| Column | O2C Tables | P2P Tables | R2R Tables | Notes |
|--------|-----------|-----------|-----------|-------|
| `companycode` | `zv_ar_invc_det`, `zv_pay_coll_sum` | `zv_ap_invc_det`, `zv_ap_payment` | `zgldetailvw`, `zfaatpvalview`, `zassest_det_rep`, `zbudgtplnrpt` | Always TEXT |
| `documentnumber` | `zv_pay_coll_sum` | `zv_ap_payment` | `zgldetailvw`, `zassest_det_rep` | Always TEXT |
| `fiscalyear` | — | — | `zgldetailvw`, `zfaatpvalview`, `zassest_det_rep`, `zbudgavalrpt` | INTEGER in R2R |
| `clearingdocument` | `zv_ar_invc_det` | `zv_ap_invc_det` | — | NULL = unpaid |
| `profitcenter` | — | — | `zgldetailvw`, `zbudgtplnrpt` | TEXT |
| `debitcreditindicator` | `zv_ar_invc_det`, `zv_pay_coll_sum`* | `zmm_invc_det`, `zv_ap_invc_det` | `zgldetailvw`, `zassest_det_rep` | *EXCEPTION: `zv_pay_coll_sum` uses `debitcreditind` (short form), NOT `debitcreditindicator` |

**IMPORTANT**: `zv_pay_coll_sum` uses `debitcreditind` (abbreviated), NOT `debitcreditindicator`. Using the wrong column name will cause a column-not-found error.

---

## When to Use Multiple Domains

Load multiple domain skill files when the question involves:
- **Project financials**: O2C (invoices) + R2R (GL postings) for the same project
- **End-to-end spend**: P2P (purchase orders) + R2R (GL cost postings)
- **Revenue reconciliation**: O2C (SD invoices) + R2R (GL revenue accounts)
- **Budget vs Actual**: R2R (budget tables) + O2C or P2P (actual transaction tables)

---

## General SQL Rules (all domains)

1. **Schema**: Always prefix with `"1WAVDY30JV"` — e.g., `"1WAVDY30JV"."zvsdinvdetail"`
2. **Identifiers**: All table and column names are **lowercase**, always double-quoted
3. **Text search**: Always use `ILIKE '%value%'` (never `=` for descriptive fields)
4. **SAP IDs**: Stored as TEXT — wrap in single quotes: `'10005'`
5. **Safety**: Always include `LIMIT 100` unless user explicitly requests all records
6. **SELECT only**: Never generate DDL or DML statements
