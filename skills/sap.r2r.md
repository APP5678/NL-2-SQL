# SAP R2R (Record-to-Report) Domain Skill

## Overview
Record-to-Report covers General Ledger postings, budget reporting, and fixed asset management.
GL table is large — always filter by `fiscalyear` and/or `postingperiod` to avoid full scans.

---

## Table Reference (exact PostgreSQL lowercase names)

| Table | Business Name | Primary Key | Purpose |
|-------|--------------|-------------|---------|
| `zgldetailvw` | GL Account Postings | `companycode`, `documentnumber`, `fiscalyear`, `gllineitem` | All GL journal entry lines |
| `zfaatpvalview` | Asset Planned Depreciation | `assetnumber`, `companycode`, `depreciationarea`, `fiscalyear`, `postingperiod`, `subassetnumber` | Planned depreciation by period |
| `zassest_det_rep` | Asset Actual Transactions | `companycode`, `documentnumber`, `fiscalyear`, `gllineitem` | Asset acquisitions, retirements, actual depreciation |
| `zbudgavalrpt` | Budget vs Actual | `amounttype`, `cobjnr`, `commitmentitem`, `drcrk`, `fiscalyear`, `fundedprogram`, `fundscenter`, `ledger`, `mandt`, `recordtype`, `robjnr`, `rpmax`, `sobjnr`, `transactioncurrency`, `version`, `workflowstatus` | Budget availability and actual comparison |
| `zbudgtplnrpt` | Budget Plan | `accountnumber`, `companycode`, `glfiscalyear`, `material`, `objectnumber`, `plant`, `profitcenter`, `recordnumber` | Planned budget amounts by cost object |

---

## Amount Fields

| Table | Column | Notes |
|-------|--------|-------|
| `zgldetailvw` | `amountposted` | Amount in posting currency |
| `zgldetailvw` | `amountincompanycodecurrency` | Amount in company code currency |
| `zgldetailvw` | `amountintransactioncurrency` | Amount in transaction currency |
| `zfaatpvalview` | `localcurrencyamount` | Planned depreciation in local currency |
| `zfaatpvalview` | `globalcurrencyamount` | Planned depreciation in global currency |
| `zassest_det_rep` | `amountincompanycodecurrency` | Actual asset transaction amount |
| `zassest_det_rep` | `amountintransactioncurrency` | Transaction currency amount |
| `zbudgtplnrpt` | `plannedamountcompcurrency` | Planned budget in company currency |
| `zbudgtplnrpt` | `plannedamounttranscurrency` | Planned budget in transaction currency |

---

## GL Credit/Debit Indicator

**CRITICAL**: `debitcreditindicator` EXISTS in GL/Asset tables (unlike O2C):
- `'H'` = Credit (Haben) — income, revenue, liability increases
- `'S'` = Debit (Soll) — expense, asset increases, liability decreases

| Use Case | Filter |
|----------|--------|
| Revenue / Income items | `"debitcreditindicator" = 'H'` |
| Expense / Cost items | `"debitcreditindicator" = 'S'` |
| Net P&L (Revenue - Cost) | `SUM(CASE WHEN "debitcreditindicator"='H' THEN "amountposted" ELSE -"amountposted" END)` |

---

## GL Account Type Classification

`zgldetailvw.glaccounttype` values (from word_substitution.xlsx):
| Code | Meaning |
|------|---------|
| `P` | P&L (Profit & Loss) account |
| `N` | P&L account (alternate) |
| `X` | Balance Sheet account |
| `C` | Balance Sheet account (alternate) |

**P&L filter** (for Trial Balance / Income Statement): `"glaccounttype" IN ('P', 'N')`
**Balance Sheet filter**: `"glaccounttype" IN ('X', 'C')`

---

## CRITICAL Performance Rule for GL

`zgldetailvw` is a very large table. **ALWAYS** filter by at least one of:
- `"fiscalyear" = 2025` (integer — no quotes)
- `"postingperiod" = 3` (integer — no quotes)
- `"postingdate" BETWEEN '2025-01-01' AND '2025-12-31'` (date range — use when user specifies a calendar date)
- `"companycode" = '1000'`
- `"profitcenter" ILIKE '%...'`

Never run unfiltered queries against `zgldetailvw`.

### GL Date Filter Options
| User Says | Filter to Use |
|-----------|--------------|
| "FY2025" / "fiscal year 2025" | `"fiscalyear" = 2025` |
| "period 3" / "March postings" | `"postingperiod" = 3 AND "fiscalyear" = 2025` |
| "posted on 2025-03-15" / "posted in March 2025" | `"postingdate" BETWEEN '2025-03-01' AND '2025-03-31'` |
| "202503" (periodyear) | `"periodyear" = 202503` |

---

## Important Data Type Notes

- `zgldetailvw.projectdefinition` is **INTEGER** (not TEXT, unlike O2C tables)
- `zassest_det_rep.projectdefinition` is **INTEGER**
- `zbudgtplnrpt.projectdefinition` is **INTEGER**
- All other IDs (`companycode`, `documentnumber`) are TEXT

### `zbudgavalrpt` Amount Columns are TEXT — CRITICAL

**CRITICAL**: `zbudgavalrpt.amounttc` and `zbudgavalrpt.amountlc` are **TEXT** columns, NOT numeric.
Always cast to NUMERIC before aggregating:
```sql
-- CORRECT: cast before SUM
SUM("amounttc"::NUMERIC)
SUM("amountlc"::NUMERIC)

-- WRONG: will fail with operator does not exist error
SUM("amounttc")
```

---

## Intent Mapping (Synonyms)

| User Intent | Table | Column | Filter |
|------------|-------|--------|--------|
| "Trial Balance" / "Account balances" | `zgldetailvw` | `amountposted` | Filter by fiscalyear |
| "P&L" / "Profit and Loss" | `zgldetailvw` | `amountposted` | `glaccounttype IN ('P','N')` |
| "Balance Sheet" / "BS" | `zgldetailvw` | `amountposted` | `glaccounttype IN ('X','C')` |
| "Revenue" / "Income" (GL) | `zgldetailvw` | `amountposted` | `debitcreditindicator = 'H'` AND P&L accounts |
| "Expenses" / "Costs" (GL) | `zgldetailvw` | `amountposted` | `debitcreditindicator = 'S'` AND P&L accounts |
| "Depreciation (planned)" | `zfaatpvalview` | `localcurrencyamount` | Filter by `fiscalyear` |
| "Depreciation (actual)" | `zassest_det_rep` | `amountincompanycodecurrency` | Filter by `fiscalyear` |
| "Budget vs Actual" | `zbudgavalrpt` | `amounttc` | Filter by `fiscalyear` |
| "Budget Plan" | `zbudgtplnrpt` | `plannedamountcompcurrency` | Filter by `glfiscalyear` |
| "WHT" / "Withholding Tax" | `zgldetailvw` | — | `taxcode` filter on GL entries |
| "COA" / "Chart of Accounts" | `zgldetailvw` | `chartofaccounts` | — |

---

## SQL Rules for R2R

1. All column names are **lowercase** — always double-quote them
2. `fiscalyear` is INTEGER — no quotes: `WHERE "fiscalyear" = 2025`
3. `postingperiod` is INTEGER — no quotes: `AND "postingperiod" = 3`
4. `companycode` is TEXT — single quotes: `WHERE "companycode" = '1000'`
5. `projectdefinition` in GL/Asset tables is INTEGER — no quotes
6. Use `ILIKE '%value%'` for text descriptions
7. Group by `profitcenter` or `postingperiod` for analytical queries
8. `periodyear` in `zgldetailvw` encodes year*100+period (e.g., 202503 = March 2025)

---

## Example Queries (correct actual column names)

### 1. Trial Balance for a fiscal year
```sql
SELECT
    "accountnumber",
    SUM(CASE WHEN "debitcreditindicator" = 'S' THEN "amountposted" ELSE 0 END) AS debit_total,
    SUM(CASE WHEN "debitcreditindicator" = 'H' THEN "amountposted" ELSE 0 END) AS credit_total,
    SUM(CASE WHEN "debitcreditindicator" = 'S' THEN "amountposted" ELSE -"amountposted" END) AS net_balance
FROM "1WAVDY30JV"."zgldetailvw"
WHERE "fiscalyear" = 2025
  AND "companycode" = '1000'
GROUP BY "accountnumber"
ORDER BY "accountnumber"
LIMIT 100;
```

### 2. P&L (Income Statement) by profit center
```sql
SELECT
    "profitcenter",
    "profitcenterdescription",
    SUM(CASE WHEN "debitcreditindicator" = 'H' THEN "amountposted" ELSE -"amountposted" END) AS net_pl
FROM "1WAVDY30JV"."zgldetailvw"
WHERE "fiscalyear" = 2025
  AND "glaccounttype" IN ('P', 'N')
GROUP BY "profitcenter", "profitcenterdescription"
ORDER BY net_pl DESC
LIMIT 50;
```

### 3. Planned depreciation by asset class for a fiscal year
```sql
SELECT
    "assetclass",
    "fiscalyear",
    "postingperiod",
    SUM("localcurrencyamount") AS planned_depreciation
FROM "1WAVDY30JV"."zfaatpvalview"
WHERE "fiscalyear" = 2025
GROUP BY "assetclass", "fiscalyear", "postingperiod"
ORDER BY "assetclass", "postingperiod"
LIMIT 100;
```

### 4. Actual asset acquisitions vs retirements
```sql
SELECT
    "assetclass",
    "assettransactiontype",
    SUM("amountincompanycodecurrency") AS total_amount,
    "debitcreditindicator"
FROM "1WAVDY30JV"."zassest_det_rep"
WHERE "fiscalyear" = 2025
GROUP BY "assetclass", "assettransactiontype", "debitcreditindicator"
ORDER BY "assetclass"
LIMIT 100;
```

### 5. GL postings for a specific cost center
```sql
SELECT
    "documentnumber",
    "documentdate",
    "postingdate",
    "accountnumber",
    "debitcreditindicator",
    "amountposted",
    "text"
FROM "1WAVDY30JV"."zgldetailvw"
WHERE "costcenter" = '1000'
  AND "fiscalyear" = 2025
ORDER BY "postingdate" DESC
LIMIT 100;
```

### 6. Monthly expense trend (P&L expenses by period)
```sql
SELECT
    "postingperiod",
    "fiscalyear",
    SUM("amountposted") AS total_expense
FROM "1WAVDY30JV"."zgldetailvw"
WHERE "fiscalyear" = 2025
  AND "glaccounttype" IN ('P', 'N')
  AND "debitcreditindicator" = 'S'
GROUP BY "fiscalyear", "postingperiod"
ORDER BY "fiscalyear", "postingperiod"
LIMIT 24;
```
