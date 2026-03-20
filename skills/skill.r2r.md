# R2R Skill — Table Selection & Reasoning Rules

## 1. TABLE SELECTION

| Question signals | Table |
|------------------|-------|
| "GL postings", "trial balance", "P&L", "income statement", "balance sheet", "expense by cost center/profit center" | **`zgldetailvw`** |
| "planned depreciation" | **`zfaatpvalview`** |
| "actual asset transactions", "asset acquisitions", "asset retirements", "actual depreciation" | **`zassest_det_rep`** |
| "budget vs actual", "budget availability", "budget consumption" | **`zbudgavalrpt`** |
| "budget plan", "planned spend", "planned budget" | **`zbudgtplnrpt`** |

---

## 2. GL PERFORMANCE RULE — ALWAYS REQUIRED

`zgldetailvw` is extremely large. **ALWAYS** filter by at least one of:
- `"fiscalyear" = 2025` (integer — NO quotes)
- `"postingdate" BETWEEN '2025-01-01' AND '2025-12-31'`
- `"companycode" = '1000'`

❌ NEVER run `SELECT ... FROM zgldetailvw` without a fiscal year or date filter.

---

## 3. P&L vs BALANCE SHEET — ACCOUNT TYPE FILTER (MANDATORY for P&L queries)

For ANY P&L / income statement / revenue / expense query on GL:
- **MUST ADD**: `"glaccounttype" IN ('P', 'N')` — filters to P&L accounts only
- Without this, query includes balance sheet items and produces wrong P&L totals

| Intent | Account type filter | Debit/Credit filter |
|--------|---------------------|---------------------|
| P&L / income statement | `glaccounttype IN ('P', 'N')` | none (show both) |
| Revenue / income credits | `glaccounttype IN ('P', 'N')` | `debitcreditindicator = 'H'` |
| Expenses / cost debits | `glaccounttype IN ('P', 'N')` | `debitcreditindicator = 'S'` |
| Net P&L per group | `glaccounttype IN ('P', 'N')` | `SUM(CASE WHEN indicator='H' THEN amount ELSE -amount END)` |
| Balance sheet | `glaccounttype IN ('X', 'C')` | none |

---

## 4. GL DATE FILTER OPTIONS

| User says | Filter to use |
|-----------|---------------|
| "FY2025" / "fiscal year 2025" | `"fiscalyear" = 2025` |
| "period 3" / "March 2025 postings" | `"postingperiod" = 3 AND "fiscalyear" = 2025` |
| "posted on 2025-03-15" | `"postingdate" = '2025-03-15'` |
| "posted in March 2025" | `"postingdate" BETWEEN '2025-03-01' AND '2025-03-31'` |
| "periodyear 202503" | `"periodyear" = 202503` |

---

## 5. CRITICAL DATA TYPES

| ❌ Wrong | ✓ Correct |
|----------|-----------|
| `SUM("amounttc")` on `zbudgavalrpt` | `SUM("amounttc"::NUMERIC)` — column is **TEXT** |
| `SUM("amountlc")` on `zbudgavalrpt` | `SUM("amountlc"::NUMERIC)` — column is **TEXT** |
| `WHERE "fiscalyear" = '2025'` | `WHERE "fiscalyear" = 2025` — INTEGER, no quotes |
| Join: `zgldetailvw.projectdefinition = zvprj_overview.projectdefinition` | Cast: `"zgldetailvw"."projectdefinition"::TEXT = "zvprj_overview"."projectdefinition"` |

---

## 6. TOP ANTI-PATTERNS

- Querying GL without a `fiscalyear` filter → table scan, timeout
- P&L query without `glaccounttype IN ('P', 'N')` → includes balance sheet accounts → wrong net P&L
- `SUM(amounttc)` on `zbudgavalrpt` without `::NUMERIC` cast → type error
