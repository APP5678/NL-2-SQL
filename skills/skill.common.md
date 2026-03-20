# Common SQL Skill — Cross-Domain Behavioral Rules

## 1. MANDATORY SQL RULES (apply in ALL domains)

1. **Identifiers**: always double-quoted, always lowercase: `"1WAVDY30JV"."zvsdinvdetail"."totalinvoiceamountdc"`
2. **SAP IDs are TEXT**: single-quoted even if numeric-looking: `WHERE "projectdefinition" = '10005'`
3. **Text search**: ALWAYS use `ILIKE '%value%'` — never `=` for names or descriptions
4. **SELECT only**: no DDL or DML ever
5. **Aggregation + LIMIT**: do NOT add LIMIT on aggregation queries (SUM/COUNT/AVG)
6. **Filter faithfulness**: do NOT add any filter (date, year, status, type) the user did NOT explicitly request
7. **JOIN type**: use LEFT JOIN when the joined table is optional (e.g. project details on an invoice query)

---

## 2. CROSS-DOMAIN: `projectdefinition` TYPE MISMATCH

| Table domain | `projectdefinition` type |
|--------------|--------------------------|
| O2C tables (zvsdinvdetail, zvprj_overview, zvsdinvdetail, etc.) | **TEXT** |
| R2R tables (zgldetailvw, zassest_det_rep, zbudgtplnrpt) | **INTEGER** |

Cross-domain join requires cast:
```sql
"zvprj_overview"."projectdefinition" = "zgldetailvw"."projectdefinition"::TEXT
```

---

## 3. WBS ELEMENT TYPE REFERENCE (cross-table)

| Table | Column name | Type | Join to zvwbs_overview.wbselement |
|-------|-------------|------|-----------------------------------|
| `zvwbs_overview` | `wbselement` | INTEGER | — (this IS the PK) |
| `zvquotationdet` | `wbselement` | INT | Direct join |
| `zv_ar_invc_det` | `wbselement` | TEXT | Cast: `::INTEGER` |
| `zv_purch_order` | `wbselementid` | TEXT | Different column name + cast: `::INTEGER` |
| `zvpurreqdet` | `wbselementid` | TEXT | Different column name + cast: `::INTEGER` |
| `zv_goods_receipt` | `wbselement` | TEXT | Cast: `::INTEGER` |
| `zgldetailvw` | `wbselement` | INTEGER | Direct join |
| `zfaatpvalview` | `wbselement` | INTEGER | Direct join |
| `zassest_det_rep` | `wbselement` | INTEGER | Direct join |

---

## 4. `debitcreditind` vs `debitcreditindicator`

- `zv_pay_coll_sum` uses **`debitcreditind`** (abbreviated — 3 fewer chars)
- ALL other tables use `debitcreditindicator`
- ❌ `zv_pay_coll_sum."debitcreditindicator"` — column does NOT exist on this table

---

## 5. WHEN TO USE MULTIPLE DOMAINS

| Question type | Domains needed |
|---------------|----------------|
| Project revenue + GL cost comparison | O2C + R2R |
| Procurement spend + GL cost postings | P2P + R2R |
| End-to-end O2C (quote → collect) | O2C only |
| End-to-end P2P (PR → payment) | P2P only |
| Budget vs invoiced revenue | R2R + O2C |
