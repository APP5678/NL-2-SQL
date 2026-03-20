# Eval Run Analysis & Correction Plan
**Date**: 2026-02-27
**Eval Set**: `evals/SQL_Evaluation_Set.xlsx` (65 questions, run_1 column populated by `eval_runner.py`)
**Field Mapping Reference**: `mappers/field_value_mapping_final.xlsx`

---

## 0. Eval Set Quality Issue (Must Fix First)

### Critical: Gold SQL uses wrong table name prefix

All gold SQL in `SQL_Evaluation_Set.xlsx` references tables with a `v` prefix:
- Gold uses: `"1WAVDY30JV"."vzvprj_overview"`
- Actual DB table: `"1WAVDY30JV"."zvprj_overview"`

**Pattern**:
| Gold SQL Table Name | Actual DB Table Name |
|---------------------|---------------------|
| `vzvprj_overview` | `zvprj_overview` |
| `vzvwbs_overview` | `zvwbs_overview` |
| `vzgldetailvw` | `zgldetailvw` |
| `vzv_ap_invc_det` | `zv_ap_invc_det` |
| `vzv_ap_payment` | `zv_ap_payment` |
| `vzv_ar_invc_det` | `zv_ar_invc_det` |
| `vzv_pay_coll_sum` | `zv_pay_coll_sum` |
| `vzvpurreqdet` | `zvpurreqdet` |
| `vzv_purch_order` | `zv_purch_order` |
| `vzv_goods_receipt` | `zv_goods_receipt` |
| `vzvquotationdet` | `zvquotationdet` |
| `vzv_contract` | `zv_contract` |
| `vzvbillplandet` | `zvbillplandet` |
| `vzassest_det_rep` | `zassest_det_rep` |
| `vzv_matdoc_ser` | `zv_matdoc_ser` |
| `vzfaatpvalview` | `zfaatpvalview` |

**Action**: Update the gold SQL column in `SQL_Evaluation_Set.xlsx` to use actual table names (strip the leading `v` from `vz*` table names). OR alternatively update the comparator script to normalize table names before comparing.

**Implication**: As-is, no gold SQL query can execute against the actual DB. Table comparison in this analysis uses semantic intent (does the agent pick the right domain table?) rather than exact SQL matching.

---

## 1. Critical Bug: JOIN Validator Semicolon Stripping

### Root Cause
`join_registry.py:_normalize_on_clause()` strips `"` and `\s` characters but **not `;`**. When the generated SQL ends with a semicolon (e.g., `WHERE clause;`), the captured ON clause may include a trailing `;`. This causes the normalized condition to be `zvprj_overview.projectdefinition;` instead of `zvprj_overview.projectdefinition`, which never matches the registry.

### Evidence
**Q1**: "What are the project names and their start dates?"
- Generated ON clause captured: `s."projectdefinition" = p."projectdefinition";` (trailing `;`)
- After alias resolution: `"zvsdinvdetail"."projectdefinition" = "zvprj_overview"."projectdefinition";`
- Normalized right side: `zvprj_overview.projectdefinition;` (with semicolon)
- Registry expected: `zvprj_overview.projectdefinition` (no semicolon)
- **Result**: All 3 retries fail → FAILED

### Fix (1 line in `join_registry.py`)
**File**: `join_registry.py`, line ~192 in `_normalize_on_clause()`:

```python
# Current (broken):
right = re.sub(r'["\s]', "", sides[1]).lower()

# Fix:
right = re.sub(r'["\s;]', "", sides[1]).lower()
```

Apply the same fix to `left` for consistency:
```python
left = re.sub(r'["\s;]', "", sides[0]).lower()
right = re.sub(r'["\s;]', "", sides[1]).lower()
```

**Impact**: Every SQL query that ends with `;` and uses table aliases in JOINs currently fails with "JOIN VALIDATION FAILED". This is causing unnecessary retries for queries that would otherwise succeed on first attempt. Estimated: 30-50% of aliased JOIN queries are affected.

---

## 2. Mapper: "zvsdinvdetail Gravity" — Over-selection of Invoice Table

### Root Cause
The Mapper's LLM prompt has very strong language about `zvsdinvdetail` being the "PRIMARY invoice table" and the default for O2C. The MapperStore's `score_tables_for_question` gives high scores to `zvsdinvdetail` because it has many field matches (customername, invoice, project, person, etc.). Even for questions that only need `zvprj_overview`, the LLM adds `zvsdinvdetail` as a "safe bet".

### Evidence
| Question | Gold Table | Agent Tables |
|----------|-----------|-------------|
| "What are the project names and their start dates?" | `zvprj_overview` only | `zvsdinvdetail, zvprj_overview` |
| "Show me all customer projects." | `zvprj_overview` only | `zvsdinvdetail, zvprj_overview` |
| "Which projects are handled by Cloud4C Services Pvt?" | `zvprj_overview` only | `zvsdinvdetail, zvprj_overview` |
| "Who is the Sales AM for the 'Data Center Expansion' project?" | `zvprj_overview` only | `zvsdinvdetail, zvprj_overview` |

### Downstream Consequences
When the Mapper selects both `zvsdinvdetail + zvprj_overview`:
1. The Planner creates an INNER JOIN plan → silently drops projects with no invoices
2. The Coder generates SQL using aliases with the JOIN
3. The Validator's JOIN registry check catches the alias format (semicolon bug) → fails

### Fix: Add zvprj_overview standalone rule to Mapper prompt

**File**: `agents/mapper.py`, in the `prompt` string, add to `[TABLE SELECTION RULES]`:

```
[CRITICAL PURE PROJECT QUERY RULE]
If the question ONLY asks for project attributes (name, start/end date, status, sales org, person responsible, profit center, project type/profile) — select ONLY "zvprj_overview". Do NOT add "zvsdinvdetail" unless the question also asks about invoices, revenue, or billed amounts.

Key signals that mean "zvprj_overview ONLY":
- "project names", "project list", "which projects", "all projects"
- "start date / end date of projects"
- "who is the Sales AM / person responsible"
- "sales org / profit center" + project context
- "project status / active / completed projects"
- "how many projects"
- "project type / customer projects / capex projects"

DO NOT add "zvsdinvdetail" when the user is asking about project metadata alone.
```

### Fix: Tune MapperStore scoring for zvprj_overview

The `score_tables_for_question` function currently gives excessive weight to `zvsdinvdetail` because it has field matches for "project", "customer", "person". Add a rule: if `zvprj_overview` is in the top candidates and the question contains strong project-only signals, prefer `zvprj_overview` alone.

**Alternative (simpler)**: Add to the `[SEMANTICALLY SCORED CANDIDATE TABLES]` section in the Mapper prompt explicit instructions to NOT add `zvsdinvdetail` as a default when project-specific tables score higher.

---

## 3. Planner/Coder: Wrong Status Code for "Active" Projects

### Root Cause
The skill file `sap.o2c.md` lists 7 status codes. When the question says "active projects", the LLM must choose between `E0010` (Project Active) and other codes. The planner chose `E0003` (Quotation Approved) for Q4 "active projects". This is an ambiguity in how "active" is interpreted without clear guidance.

### Evidence
**Q4**: "Show me the end dates for all active projects."
- Gold SQL: No status filter at all (returns all projects with an end date)
- Planner plan: `userstatuscode = 'E0003'` (Quotation Approved) — WRONG
- Correct filter (if any): `userstatuscode = 'E0010'` (Project Active)
- Best approach: No status filter unless user specifies a code

### Fix: Update skill file with explicit intent mapping for "active"

**File**: `skills/sap.o2c.md`, in the Status Codes section, add:

```markdown
### Intent → Status Code Mapping (for zvprj_overview queries)
| User says | Filter to use | Code |
|-----------|--------------|------|
| "active projects" | `"userstatuscode" = 'E0010'` | Project Active |
| "completed projects" | `"userstatuscode" = 'E0018'` | Project Completed |
| "all projects" / no status mentioned | NO status filter | — |
| "projects with received PO" | `"userstatuscode" = 'E0007'` | Customer PO Received |
```

Also add to `[STRICT SQL RULES]` in the Coder prompt:
```
10. FILTER FAITHFULNESS (status codes): Only filter by userstatuscode if the user explicitly mentions a specific project phase. "Active" maps ONLY to E0010. If user just asks for "end dates" or "project names" without specifying a status, do NOT add status filters.
```

---

## 4. Coder: Column Hallucination on zvprj_overview

### Root Cause
When the Coder generates SQL for `zvprj_overview`, it sometimes uses columns from `zvsdinvdetail` (like `invoicedate`) or invents non-existent columns (like `cddate`). This is because:
1. The enriched schema shows all columns but the LLM doesn't always match question intent to column name correctly
2. The planner's `columns_to_select` may contain wrong column names
3. The Coder has the full skill file but may override with incorrect choices

### Evidence
**Q1** "project names and start dates":
- Gold: `"projectdescription"`, `"startdate"` from `zvprj_overview`
- Agent Retry 0: `p."projectdescription"`, `p."invoicedate"` (invoicedate is from `zvsdinvdetail`!)
- Column `startdate` is in `zvprj_overview` but agent used `invoicedate` instead

**Q4** "end dates of active projects":
- Gold: `"enddate"` from `zvprj_overview`
- Agent Retry 0: `p."cddate"` (doesn't exist on `zvprj_overview`) → execution fails
- Agent Retry 1: `s."invoicedate"` (from `zvsdinvdetail`) → wrong table and column

### Fix: Add zvprj_overview column reference to sap.o2c.md

**File**: `skills/sap.o2c.md`, add a new section:

```markdown
## Key Columns on `zvprj_overview` (Project Overview)

| Column | Business Name | Use For |
|--------|--------------|---------|
| `projectdefinition` | Project ID | Join key, project lookup |
| `projectdescription` | Project Name | Display/search project name |
| `startdate` | Project Start Date | Date range, start filtering |
| `enddate` | Project End Date | **Use this for "end date" questions** |
| `userstatuscode` | Project Status | Status filtering (E0010=Active, E0018=Completed) |
| `systemstatus` | System Status | System-level status display |
| `personresponsiblename` | Sales AM / Person Responsible | Person responsible for project |
| `applicantname` | Applicant | Project applicant |
| `salesorg` | Sales Org (code) | Filter by organization (see value map) |
| `profit center` | Profit Center (code) | Filter by profit center |
| `projectprofile` | Project Type | C000001=Capex, C000002=Customer, C000003=Opex |
| `projectcurrency` | Currency | Currency denomination |
| `companycode` | Company Code | Company code |

**CRITICAL**: `zvprj_overview` has `startdate` and `enddate` columns, NOT `invoicedate` or `cddate`. NEVER use `invoicedate` on `zvprj_overview`.
```

---

## 5. No projectprofile Awareness for "Customer Projects" vs Other Project Types

### Root Cause
The eval set Q2 "Show me all customer projects" should filter by `zvprj_overview.projectprofile = 'C000002'`. The `field_value_mapping_final.xlsx` has this mapping:
- `projectprofile = 'C000002'` → "Customer Projects"
- `projectprofile = 'C000001'` → "DC and SP Built Capex Projects"
- `projectprofile = 'C000003'` → "Opex Projects"

However, the MapperStore loads these as `value_examples` in the enriched schema, but the LLM doesn't know to use `projectprofile` as a filter when the user says "customer projects" — it's looking for the word "customer" in the question and jumping to `customername` or `zvsdinvdetail`.

### Evidence
**Q2**: "Show me all customer projects."
- Gold SQL: `SELECT * FROM zvprj_overview WHERE "projectprofile" = 'C000002'`
- Agent: Selected `zvsdinvdetail + zvprj_overview`, generated SQL on `zvsdinvdetail` without `projectprofile` filter

### Fix: Add project profile intent mapping to sap.o2c.md

**File**: `skills/sap.o2c.md`, in Intent Mapping section, add:

```markdown
| "Customer projects" | `zvprj_overview` | `projectprofile` | `= 'C000002'` |
| "Capex projects" / "DC projects" | `zvprj_overview` | `projectprofile` | `= 'C000001'` |
| "Opex projects" | `zvprj_overview` | `projectprofile` | `= 'C000003'` |
| "Other capex projects" | `zvprj_overview` | `projectprofile` | `= 'C000004'` |
```

Also add to the mapper prompt or coder prompt:
```
IMPORTANT: "Customer projects" refers to projectprofile = 'C000002' on zvprj_overview, NOT to customername on zvsdinvdetail. Similarly, "Capex projects" = 'C000001', "Opex projects" = 'C000003'.
```

---

## 6. Named Entity Value Resolution: salesorg and profit center

### Root Cause
Q3 "Which projects are handled by Cloud4C Services Pvt?" requires knowing that `salesorg = '2010'` means Cloud4C Services Pvt. The `field_value_mapping_final.xlsx` has:
- `zvprj_overview.salesorg = 2010` → "Cloud4C Services Pvt"

The agent in Q3 actually DID use `salesorg = '2010'` correctly (the value map worked). However, it added an unnecessary JOIN to `zvsdinvdetail`, which caused the query to return 0 rows (INNER JOIN drops projects with no invoices).

### Fix
The salesorg value resolution is working, but the Mapper must not force a join to `zvsdinvdetail`. This is a consequence of Issue 2 (Mapper gravity). Fixing Issue 2 will fix this.

---

## 7. Eval Runner Performance: Too Slow for Regular Use

### Root Cause
- Each question goes through the full LangGraph pipeline with 3 LLM calls (Normalizer, Mapper, Planner, Coder) + retries
- Each LLM call takes 30-90 seconds with `qwen2.5:32b`
- Total: 2-4 minutes per question, ~2-4 hours for 65 questions

### Fix: Separate eval from pipeline (recommended)
For the eval harness, capture just the SQL generation with a lighter mechanism:
1. Cache schema and mapper store across all 65 questions (already done via `memory.py` singleton)
2. Set `MAX_RETRIES = 1` for eval runs to avoid 3× penalty on failures
3. Consider a `--eval-mode` flag that skips the Executor (just generate SQL, don't execute)
4. Run 5-10 questions in parallel with async execution (requires async LangGraph invocation)

---

## 8. Summary of Domain-Specific Expected Failures

Based on evaluation set analysis (ahead of full run):

### O2C Project Queries (Q1–Q10)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q1 | Project names + start dates | **Mapper gravity (zvsdinvdetail added) + semicolon bug → FAILED** |
| Q2 | Customer projects | **Wrong table (zvsdinvdetail) + missing projectprofile filter** |
| Q3 | Cloud4C projects | Salesorg resolved correctly but unnecessary join → 0 rows |
| Q4 | Active project end dates | Wrong status code (E0003 vs E0010) + wrong column (invoicedate vs enddate) |
| Q5 | Sales AM for project | May work if agent correctly uses personresponsiblename on zvprj_overview |
| Q6 | Corporate profit center projects | profit center resolution (code 10 = Corporate) |
| Q7 | DC & SP Capex count | projectprofile = 'C000001' awareness |
| Q8 | Projects after Jan 1 2024 | startdate filter — may work |
| Q9 | System status of P-500 | systemstatus column + ILIKE — may work |
| Q10 | Count per sales org | GROUP BY salesorg — likely correct |

### WBS Queries (Q11–Q15)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q11 | WBS elements for project | Correct table zvwbs_overview, but join path? |
| Q12 | WBS by Sandipan Mukherjee | `applicantname` - note: gold uses employee code `41716`, not name |
| Q13 | WBS with non-empty start date | Basic filter — likely OK |
| Q14 | WBS started 2023 not ended | Date range filter — likely OK |
| Q15 | WBS descriptions for P-202 | projectdefinition lookup — likely OK |

### R2R GL Queries (Q16–Q22)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q16 | Total GL amount | SUM on zgldetailvw — may work if mapper selects R2R |
| Q17 | GL postings for Corporate profit center | profitcenter = '10' — value resolution needed |
| Q18 | GL accounts > 50,000 | GROUP BY HAVING — likely OK |
| Q19 | GL for fiscal year 2024 | fiscalyear = 2024 — likely OK |
| Q20 | GL with missing profit center | IS NULL filter — likely OK |
| Q21 | Fiscal year with most GL postings | ORDER BY COUNT DESC LIMIT 1 — likely OK |
| Q22 | GL for fiscal period 012 | fiscalperiod = '012' — TEXT vs INTEGER? |

### P2P / AP Queries (Q23–Q35)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q23 | Total supplier invoice amount | zv_ap_invc_det with invoiceamount — column name? |
| Q24 | Unpaid supplier invoices | paymentstatus != 'Paid' — column name may differ |
| Q25 | Recent supplier payments | zv_ap_payment ORDER BY paymentdate DESC |
| Q26 | Total vendor liability | paymentstatus = 'Open' — gold SQL column may not exist |
| Q27 | Payments to Dell India | suppliername = 'Dell India' — exact match vs ILIKE |
| Q28 | Recent AP invoices | CURRENT_DATE - INTERVAL — date filter |
| Q29 | Top 5 suppliers | GROUP BY, ORDER BY SUM |
| Q30 | Overdue customer invoices | zv_ar_invc_det with duedate — column may not exist |
| Q31 | Monthly collections | zv_pay_coll_sum with clearingdate |
| Q32 | AR for Reliance Industries | customername ILIKE |
| Q33 | Invoices with zero tax | taxamount = 0 — column may not exist |
| Q34 | Bank Transfer payments | paymentmode = 'Bank Transfer' — column may not exist |
| Q35 | Collections by profit center | GROUP BY profitcenter |

### P2P Procurement Queries (Q36–Q41)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q36 | PRs waiting for approval | status = 'Pending Approval' — column name? |
| Q37 | PO status | po_status — column name? |
| Q38 | Hardware POs | typeofproduct = 'Hardware' — column name? |
| Q39 | PRs by Ravi Kiran Gandham | created_by — column name? |
| Q40 | Total open PO value | po_value, po_status = 'Open' — column names? |
| Q41 | Last week goods receipts | receipt_date INTERVAL — column name? |

### O2C Sales (Q42–Q47)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q42 | Active quotations | zvquotationdet status = 'Active' — column name? |
| Q43 | Total contract value for Reliance | zv_contract customer_name — column name? |
| Q44 | Billing plan dates for P-202 | zvbillplandet project_id — column name? |
| Q45 | Draft contracts count | vzv_contract status = 'Draft' — column name? |
| Q46 | Total active quotation value | quotation_value — column name? |
| Q47 | Expiring quotations | expiry_date — column name? |

### R2R Asset Queries (Q48–Q52)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q48 | Depreciation for asset class 1100 | zassest_det_rep — may work |
| Q49 | Serial number for MAT-882 | zv_matdoc_ser serial_number — column name? |
| Q50 | Retired assets 2023 | retirement_date — may not exist |
| Q51 | Planned depreciation | zfaatpvalview planned_amount — column name? |
| Q52 | Inventory for Warehouse A | zv_goods_receipt warehouse — column name? |

### Analytical Queries (Q53–Q65)
| # | Question | Expected Issue |
|---|---------|---------------|
| Q53 | Avg supplier invoice by top 10 | Ambiguous: top 10 by what? |
| Q54 | Project with most WBS elements | zvwbs_overview GROUP BY projectdefinition |
| Q55 | Distinct project currencies | DISTINCT projectcurrency on zvprj_overview |
| Q56 | Monthly invoice amounts 2024 | EXTRACT(MONTH FROM invoicedate) |
| Q57 | Projects with 'Nitin' as Sales AM | personresponsiblename ILIKE '%Nitin%' — likely OK |
| Q58 | Collections for Manage Services | profitcenter = '12' — value resolution needed |
| Q59 | WBS by Ankush Bansal | applicantname = '41999' — employee code needed |
| Q60 | Projects with no end date | enddate IS NULL — likely OK |
| Q61 | GL postings for Corporate area | profitcenter = '10' — likely OK |
| Q62 | Top 5 projects by WBS count | GROUP BY, ORDER BY, LIMIT 5 — likely OK |
| Q63 | AP invoices > 1M | invoiceamount > 1000000 — column name? |
| Q64 | Supplier payments via House Bank | housebank IS NOT NULL — likely OK |
| Q65 | Contracts for Expansion_2024 | project_id = 'Expansion_2024' — column name? |

---

## 8b. Additional Issues Found (Q8–Q15 Analysis)

### Issue 8: Missing Join Path zvwbs_overview → zvprj_overview
**Confirmed by**: Q12, Q13, Q15 error: `"No registered join path exists for tables: zvprj_overview, zvwbs_overview. Do NOT join these tables."`
- This join path is needed but NOT in `join_registry.py`
- Both tables have a shared `projectdefinition` column (verified in schema.sql)
- Fix: Add to REGISTRY in `join_registry.py`:
```python
JoinPath(
    "zvwbs_overview",
    "zvprj_overview",
    '"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"',
    note="WBS -> Project (external ID)",
),
```
**CRITICAL NOTE**: `zvwbs_overview` does NOT have a `projectdefinition` column. It has `projectexternalid` (TEXT) and `projectinternalid` (INTEGER). The join to `zvprj_overview` must use `projectexternalid`.

### Issue 9: zvwbs_overview Schema Mismatch in Skill Files
The actual `zvwbs_overview` table has:
- `projectexternalid` (text) — NOT `projectdefinition`
- `projectinternalid` (integer) — NOT `projectdefinition`
- `cdd` (date) — NOT `startdate` or `enddate`
- `wbselement` (integer), `wbselementexternalid` (text) — the PK
- `wbsdescription`, `userstatuscode`, `applicantname`, `personresponsiblename`

The skill file `sap.o2c.md` and common rules imply `projectdefinition` exists on `zvwbs_overview`, but it does NOT. This causes:
- Q11: `WHERE "projectdefinition" = 'PRJ001'` on `zvwbs_overview` fails (no such column)
- Q13: `WHERE "startdate" IS NOT NULL` on `zvwbs_overview` fails (no `startdate`, uses `cdd`)
- Q14: Wrong tables selected (P2P tables) + various column errors

**Fix**: Update `sap.o2c.md` WBS section to document actual column names:
```markdown
### zvwbs_overview Actual Columns (WBS Overview)
| Column | Purpose |
|--------|---------|
| `wbselement` | WBS element number (PK, integer) |
| `wbselementexternalid` | WBS element external ID (PK, text) |
| `wbsdescription` | WBS description text |
| `projectexternalid` | Project ID — use to join/filter by project |
| `applicantname` | Employee name of applicant |
| `applicantid` | Employee ID (integer) of applicant |
| `personresponsiblename` | Person responsible name |
| `userstatuscode` | WBS status code |
| `userstatustext` | WBS status text |
| `cdd` | Completion due date (equivalent to end date) |

**To find WBS for a project**: `WHERE "projectexternalid" = 'PRJ001'`
**For WBS by person**: `WHERE "applicantname" ILIKE '%Sandipan Mukherjee%'`
**NO `startdate`**: use `cdd` for WBS completion date queries
```

Also update `join_registry.py` to use `projectexternalid` not `projectdefinition` for WBS→Project join.

### Issue 10: Q14 Mapper Selects Wrong Domain Tables
Q14 "Find WBS elements that started in 2023 but haven't ended yet" — Mapper selected `zvwbs_overview, zvpurreqdet, zv_purch_order` (mixing O2C WBS with P2P procurement).

Root cause: The question says "started" and "ended" which might have matched procurement start/end date terminology, causing the mapper to pull in P2P tables.

Fix: P2P tables should not be selected when the question is clearly about WBS elements.

### Issue 11: Q8 Column Hallucination (project start date)
Q8 "Show me projects that started after January 1st, 2024."
- Mapper correctly selected only `zvprj_overview`
- Planner used `project_start_date` as filter name
- Coder generated `WHERE p."invoicedate" > '2024-01-01'` — `invoicedate` doesn't exist on `zvprj_overview`
- `startdate` IS the correct column (confirmed in schema.sql)

Root cause: The Planner uses business/plan-level names (`project_start_date`). The Coder must map this to the technical column name `startdate`. The enriched schema shows `startdate | PROJECT_START_DATE`, but the LLM used `invoicedate` instead (likely influenced by the O2C skill file's heavy emphasis on `invoicedate` for SD invoices).

Fix: The sap.o2c.md skill file should explicitly list `zvprj_overview` date columns at the top of the columns reference to prevent confusion with `zvsdinvdetail.invoicedate`.

### Issue 12: Executor Error Masking
In `executor.py` line 60:
```python
clean_error = error_msg.replace('"', "'").split('\n')[0]
```
The `replace('"', "'")` converts all double-quoted identifiers to single quotes in the error message, making log output like:
```
Execution failed on sql 'SELECT p.'projectdescription', p.'cddate'
```
instead of the actual SQL with double quotes. This makes it impossible to diagnose the actual SQL from logs.

Fix: Remove the `replace('"', "'")` call. The column names in error messages should remain double-quoted for clarity. Just use `.split('\n')[0]` to truncate to first line.

### Issue 13: Gold SQL Column Name Errors (eval set quality)
Several gold SQL queries reference columns that don't exist in the actual schema:
- Q9: `"systemstatus"` — actual column is `userstatuscode` or `userstatustext`
- Q6: `"profit center"` (with space) — actual column is `profitcenter` (no space)
- Q12: `"applicantname" = '41716'` — gold SQL uses employee code (integer ID) not name string

The gold SQL was likely written against a different version of the schema or with incorrect assumptions. The eval set needs to be verified against the actual schema.

---

## 9. Prioritized Corrections

### Priority 1: Bug Fixes (implement immediately, no LLM changes needed)

**P1-A: Fix semicolon stripping in join_registry.py** ✅ ALREADY DONE
```python
# join_registry.py, _normalize_on_clause(), line 192 — FIXED
left = re.sub(r'["\s;]', "", sides[0]).lower()
right = re.sub(r'["\s;]', "", sides[1]).lower()
```

**P1-B: Fix eval set gold SQL table names** (batch find/replace, no code change)
- Run a script to strip the leading `v` from all `vz*` table names in column B of `SQL_Evaluation_Set.xlsx`

**P1-C: Add missing join zvwbs_overview → zvprj_overview to join_registry.py**
```python
# join_registry.py REGISTRY list, add:
JoinPath(
    "zvwbs_overview",
    "zvprj_overview",
    '"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"',
    note="WBS -> Project (external ID matches project definition)",
),
```

**P1-D: Fix executor.py error masking** (`agents/executor.py` line 60)
```python
# Remove the replace('"', "'") to stop double-quote → single-quote conversion:
clean_error = error_msg.split('\n')[0]  # was: error_msg.replace('"', "'").split('\n')[0]
```

### Priority 2: Mapper Prompt Corrections (medium effort, very high impact)

**P2-A: Add zvprj_overview-only rule to mapper prompt** (`agents/mapper.py`)
- Add explicit rule: "If question is ONLY about project attributes (name, date, status, person, org), select ONLY zvprj_overview"
- This fixes: Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8, Q9, Q10

**P2-B: Add projectprofile intent mapping to coder prompt** (`skills/sap.o2c.md`)
- "customer projects" → `projectprofile = 'C000002'`
- "capex projects" → `projectprofile = 'C000001'`
- This fixes: Q2, Q7

### Priority 3: Column Reference Corrections (medium effort, medium impact)

**P3-A: Add zvprj_overview column table to sap.o2c.md** (`skills/sap.o2c.md`)
- Explicitly list `startdate`, `enddate`, `projectcurrency`, `systemstatus` with their purpose
- Prevents hallucination of `invoicedate`, `cddate` for project queries
- This fixes: Q1, Q4

**P3-B: Add status code intent mapping** (`skills/sap.o2c.md`)
- "active" → E0010, "completed" → E0018, no explicit status = no filter
- This fixes: Q4

### Priority 4: Value Mapping Improvements (medium effort, medium impact)

**P4-A: Inject value map context into Coder prompt more prominently**
The enriched schema already includes value_examples but the LLM doesn't consistently use them. Add a `[VALUE RESOLUTION RULES]` section to the Coder prompt.

**P4-B: Identify and document column name discrepancies**
The gold SQL uses hypothetical column names (`paymentstatus`, `po_status`, `typeofproduct`, `duedate`, `collectionamount`, `suppliername`, `quotation_value`, `expiry_date`, `project_id`, `retirement_date`, `planned_amount`, `warehouse`, `serial_number`) that may not exist in the actual DB schema. Run `audit_db.py` to verify which columns actually exist and update gold SQL accordingly.

### Priority 5: Architecture (longer term, per architecture_assessment.md)

**P5-A: EntityResolver node** (per `architecture_assessment.md`)
- Build a pre-Mapper Python node that resolves named entities to columns without LLM
- Fixes: person name → personresponsiblename, company → customername, project → projectdescription

**P5-B: Rebuild eval set with verified SQL** (per `updated_plan.md` Tier 0)
- Replace the 65-question eval set with verified SQL that:
  1. Uses actual DB table names (no `v` prefix issue)
  2. Has been executed and confirmed to return results
  3. Covers all failure modes found in this run

---

## 10. Implementation Sequence

```
Week 1 (Foundation fixes):
  Day 1:  P1-A — Fix join_registry.py semicolon bug  (30 min)
  Day 1:  P1-B — Fix eval set gold SQL table names   (30 min)
  Day 2:  P2-A — Update mapper prompt                 (2 hrs + test)
  Day 3:  P2-B + P3-A + P3-B — Update sap.o2c.md    (3 hrs + test)

Week 2 (Eval rebuild):
  Day 1-3: Verify actual column names in all tables via audit_db.py
  Day 4-5: Rebuild eval set gold SQL with verified queries

Week 3+ (Architecture):
  P5-A: EntityResolver node
  P5-B: Full 50-query verified eval set
```

---

## Appendix: Verified Issue from Live Trace (Q1 Root Cause Chain)

```
Question: "What are the project names and their start dates?"

1. Mapper: [WRONG] Selected zvsdinvdetail + zvprj_overview
   → Should have selected: zvprj_overview ONLY
   → Reason: both tables score high, LLM defaults to adding zvsdinvdetail

2. Planner: Planned JOIN on projectdefinition
   → ON: zvsdinvdetail.projectdefinition = zvprj_overview.projectdefinition
   → This JOIN is in the registry (correct path) but unnecessary

3. Coder: Generated SQL with table aliases s and p
   → FROM "1WAVDY30JV"."zvsdinvdetail" s
   → JOIN "1WAVDY30JV"."zvprj_overview" p ON s."projectdefinition" = p."projectdefinition"
   → Wrong columns: used p."invoicedate" instead of p."startdate"

4. Validator (Layer 3): JOIN check
   → Captured ON clause: s."projectdefinition" = p."projectdefinition"; (with ;)
   → alias_map: {s: zvsdinvdetail, p: zvprj_overview}
   → After alias resolution: "zvsdinvdetail"."projectdefinition" = "zvprj_overview"."projectdefinition";
   → _normalize_on_clause: right side = "zvprj_overview.projectdefinition;"  ← semicolon!
   → Registry expected: "zvprj_overview.projectdefinition"
   → MISMATCH → JOIN VALIDATION FAILED

5. Retry x3: Same SQL generated → same failure

6. Executor: Finally runs aliased SQL (after max retries) → column "invoicedate" doesn't exist
   on zvprj_overview → Execution fails

7. Final status: FAILED
```

**All three root causes cascade**: wrong table selection + wrong column + semicolon normalization bug. Fixing any one of them would improve the outcome. Fixing all three gives correct behavior.
