# PostgreSQL Technical Rules for SAP Schema

### 1. Identifier Quoting
- **Schema:** Always use `"1WAVDY30JV"` (double-quoted, as-is).
- **Tables/Columns:** All table and column names are **lowercase** in this schema. Always double-quote them.
  - Correct: `"1WAVDY30JV"."zvsdinvdetail"."totalinvoiceamountdc"`
  - Wrong: `"1WAVDY30JV"."ZVSDINVDETAIL"."TOTALINVOICEAMOUNTDC"` ← do NOT use uppercase
- **Aliases:** Do NOT quote aliases (e.g., `FROM "1WAVDY30JV"."zvsdinvdetail" AS s`).

### 2. Data Type Handling
- **Numeric columns** (`numeric(25,2)`): No cast needed for aggregation — `SUM("totalinvoiceamountdc")` works directly.
- **Text columns that store numbers**: Cast with `::NUMERIC` before aggregation — `SUM("someamount"::NUMERIC)`.
- **Date Handling:** Most date columns are already `date` type. Cast string literals: `'2024-01-01'::date`.

### 3. String Comparisons
- **Always use `ILIKE`** for text filters (not `=`, not `LIKE`).
  - Correct: `"projectdescription" ILIKE '%Phoenix%'`
- **SAP IDs** are stored as `text` even if they look numeric — use single quotes: `'10005'`, not `10005`.

### 4. Revenue
- In `zvsdinvdetail`, use `totalinvoiceamountdc` for revenue. There is **no** `debitcreditindicator` column in this table.
- In `zgldetailvw` (GL Detail), `debitcreditindicator` **does** exist: `'H'` = Credit (revenue/income), `'S'` = Debit (expense).
- In `zv_ar_invc_det`, there is a `debitcredit` column (not `debitcreditindicator`).
- In `zv_pay_coll_sum`, there is a `debitcreditind` column.

### 5. Safety
- Always include `LIMIT 100` unless the user explicitly asks for all records.
- Never generate DDL (CREATE, DROP, ALTER) or DML (INSERT, UPDATE, DELETE) — SELECT only.

### 6. Filter Faithfulness
- **ONLY add WHERE clauses that directly correspond to the user's stated conditions.**
- Do NOT add default date/year filters unless the user explicitly mentions a time period.
- Do NOT copy filters from example queries — examples show structure, not literal filters.
- If the user says "total invoice amount for customer X" with no year mentioned, there should be NO date filter in the SQL.

### 7. Minimal Joins (Correctness)
- **INNER JOINs silently drop rows** where the join key has no match in the other table. This produces WRONG totals.
- Before adding a JOIN, verify that you actually need a column that ONLY exists on the joined table.
- Many columns are denormalized across SAP views. For example, `customername` exists on both `zvsdinvdetail` and `zvprj_overview`. Always prefer the column from the primary table to avoid accidental row exclusion.
