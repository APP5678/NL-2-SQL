# Architecture Assessment: Why Skill File Editing Fails & The Right Approach

## The Whack-a-Mole Problem

The current approach is **encoding structured knowledge as unstructured text**. Every rule added to the skill file is something the LLM must:
1. Read and parse from a growing wall of markdown
2. Interpret correctly in the context of the current question
3. Apply consistently, every time

This will always fail in new ways because LLMs don't read rules like code executes rules — they probabilistically attend to them. The longer the skill file grows, the more rules get ignored.

---

## What the System Actually Lacks: One Root Cause

`MapperStore` already stores for every column:

```python
self.field_map[(table, col)] = business_name   # "Total Invoice Amount (DC)"
self.value_map[(table, col)] = [{code, label}]  # status code → label
```

It is **missing one critical dimension: what kind of thing this column holds**.

| Column | Currently Known | Missing |
|--------|----------------|---------|
| `personresponsiblename` | "Person Responsible" (business name) | entity_type: **PERSON**, search: **ILIKE** |
| `customername` | "Customer Name" | entity_type: **COMPANY**, search: **ILIKE** |
| `projectdescription` | "Project Description" | entity_type: **PROJECT**, search: **ILIKE** |
| `totalinvoiceamountdc` | "Total Invoice Amount" | entity_type: **AMOUNT**, search: **NONE** (aggregate only) |
| `userstatuscode` | "Status Code" | entity_type: **CODE**, search: **EXACT** |
| `invoicedate` | "Invoice Date" | entity_type: **DATE**, search: **RANGE/YEAR_EXTRACT** |

Without this, when the LLM sees "Sumit Kumar Chowdhary" it has no programmatic basis to find `personresponsiblename`. It guesses. And the evaluation set (`evaluation_set.json`) is currently from the Chinook music store database — completely wrong — so there is no SAP regression safety net at all.

---

## Evidence: How This Played Out in Real Failures

| Query | LLM Guess | Correct Column | Why It Guessed Wrong |
|-------|-----------|----------------|----------------------|
| "total sales of Sumit Kumar Chowdhary" | `projectdescription` | `personresponsiblename` | No entity type tagging → fell back to most common filter column |
| "give me total sales by Sumit Kumar Chowdhary" | `applicantname` → `projectdescription` + hallucinated `userstatuscode = 'E0010'` | `personresponsiblename` | Same root cause + filter hallucination as compensation for uncertainty |
| "customers contributing to 80% of invoice amount" | Added `WHERE YEAR = 2025` | No date filter | LLM copied literal filter from golden example in skill file |
| "invoice amount of alibaba cloud" | Rejected as invalid | Valid query | Query analyzer overly aggressive on "ambiguous" entity names |
| Same question with/without year filter | Different join strategies (7M vs 213M) | Single-table query on `zvsdinvdetail` | `customername` exists on both tables; INNER JOIN silently dropped rows |

All five failures trace back to the same root: the system has no structured entity type knowledge, so the LLM improvises.

---

## The Right Architecture: Three Layers

### Layer 1 — Extend `field_mapping.xlsx` with `entity_type` + `search_strategy`

Add two columns to the existing Excel file. This makes `MapperStore` the **single source of truth** for all schema knowledge:

| db_table | db_field | ai_field | entity_type | search_strategy |
|----------|----------|----------|-------------|-----------------|
| zvsdinvdetail | personresponsiblename | Person Responsible | PERSON | ILIKE |
| zvsdinvdetail | projectpersonresponsiblename | Project Person Responsible | PERSON | ILIKE |
| zvsdinvdetail | applicantname | Applicant | PERSON | ILIKE |
| zvsdinvdetail | customername | Customer Name | COMPANY | ILIKE |
| zvsdinvdetail | billtopartycode | Customer Code | COMPANY_CODE | EXACT |
| zvsdinvdetail | totalinvoiceamountdc | Invoice Amount | AMOUNT | AGGREGATE |
| zvsdinvdetail | invoicedate | Invoice Date | DATE | YEAR_EXTRACT |
| zvsdinvdetail | invoicenumber | Invoice Number | ID | EXACT |
| zvsdinvdetail | contractnumber | Contract Number | ID | EXACT |
| zvprj_overview | projectdescription | Project Description | PROJECT | ILIKE |
| zvprj_overview | personresponsiblename | Person Responsible | PERSON | ILIKE |
| zvprj_overview | applicantname | Applicant | PERSON | ILIKE |
| zvprj_overview | userstatuscode | Project Status | CODE | EXACT |
| zvprj_overview | projectdefinition | Project ID | ID | EXACT |

Every column gets tagged once. The Excel file is the semantic contract. No markdown rules needed.

**Entity type taxonomy:**

| Entity Type | Signals in question | Search Strategy |
|-------------|--------------------|-----------------|
| PERSON | Human name (first + last), "by [name]", "managed by", "responsible" | ILIKE |
| COMPANY | Company name, "customer", "client", "from [org]" | ILIKE |
| COMPANY_CODE | Short code, "code", "ID" | EXACT |
| PROJECT | "project", "for project [name]" | ILIKE |
| AMOUNT | Numeric value, "greater than", "above", "below" | RANGE |
| DATE | Year, quarter, month, "in 2025", "Q3" | YEAR_EXTRACT or RANGE |
| CODE | Status codes, SAP codes (E0010, etc.) | EXACT |
| ID | Document numbers, IDs | EXACT |
| AGGREGATE | SUM/COUNT targets, no filtering | AGGREGATE |

### Layer 2 — Add an `EntityResolver` node (before Mapper, no LLM call)

A lightweight **pure Python** step that:
1. Scans the question for named entities using patterns + MapperStore lookup
2. Classifies each entity into a type (PERSON, COMPANY, PROJECT, DATE, AMOUNT, CODE)
3. Looks up which columns handle each entity type from MapperStore
4. Injects **pre-resolved column recommendations** into the Planner prompt as hard facts

```
"total sales by Sumit Kumar Chowdhary"
        ↓
EntityResolver detects: PERSON = "Sumit Kumar Chowdhary"
        ↓
MapperStore.get_columns_by_entity_type(PERSON, tables=["zvsdinvdetail"])
        → [personresponsiblename, projectpersonresponsiblename, applicantname]
        ↓
Planner receives:
  RESOLVED ENTITIES:
  - "Sumit Kumar Chowdhary" → entity_type: PERSON
    → Filter column: "personresponsiblename" ILIKE '%Sumit Kumar Chowdhary%'
    → Available on: zvsdinvdetail (no join needed)
```

The LLM no longer decides which column to use for entity matching. It is told. The only remaining LLM judgment is SQL structure (CTEs, aggregations, joins for non-entity columns).

**Pipeline becomes:**
```
Question → Normalizer → EntityResolver → QueryAnalyzer → Mapper → Planner → Coder → Validator → Executor
```

### Layer 3 — Rebuild `evaluation_set.json` for SAP

The current file has 4 Chinook music queries. It is completely wrong for this system.

Replace with **30-50 SAP question/SQL pairs** covering:

| Category | Example Questions |
|----------|------------------|
| Person queries | "total sales by Sumit Kumar Chowdhary", "invoices managed by Rajesh Sharma" |
| Customer queries | "invoice amount from Alibaba Cloud", "revenue from TCS in 2025" |
| Project queries | "total invoiced for Project Phoenix", "billing milestones for Phoenix Renewal" |
| Date-filtered | "invoices in 2025", "Q3 2024 revenue" |
| Pareto / analytical | "customers contributing to 80% of revenue", "top 5 customers by invoice amount" |
| Outstanding | "unpaid invoices", "open AR for Alibaba Cloud" |
| Cross-domain | "GL postings for Project Phoenix" |
| Multi-filter | "invoices by Sumit Kumar Chowdhary in 2025 above 1M" |

Every change to the system runs against all pairs. Accuracy = (correct SQL / total). No more testing one query at a time.

---

## What This Replaces

| Current State | New State |
|--------------|-----------|
| Rules in skill file markdown | Structured metadata in `field_mapping.xlsx` |
| LLM guesses column for "Sumit" | EntityResolver resolves PERSON → `personresponsiblename` programmatically |
| Test by asking one question | Run evaluation set, measure accuracy % |
| Add a rule when query fails | Tag the column's entity_type once, works for all future similar queries |
| Skill files grow endlessly | Skill files shrink to only edge cases (SD vs AR, Pareto CTE, cross-domain casts) |
| No regression safety net | 50-query SAP evaluation set catches regressions before they reach users |

---

## What Stays

- `MapperStore` architecture (extend, don't replace)
- `join_registry.py` (already the right approach — verified joins as hard facts)
- `validator.py` Layer 3 join validation (complements the registry)
- `agents/` pipeline structure (add EntityResolver as a new node, rest unchanged)
- Skill files for domain-specific edge cases only (SD vs AR table selection, Pareto CTE pattern, R2R GL performance filters, cross-domain type casting)

---

## Concrete Implementation Steps

1. **Tag all columns** — add `entity_type` + `search_strategy` to `field_mapping.xlsx` for all O2C tables (one-time exercise, done in Excel)
2. **Extend `MapperStore`** — load the two new fields; add `get_columns_by_entity_type(entity_type, tables)` method
3. **Build `EntityResolver`** — new `agents/entity_resolver.py` node; pure Python, no LLM; pattern-match + MapperStore lookup
4. **Wire into graph** — add EntityResolver between Normalizer and QueryAnalyzer in `main.py`
5. **Rebuild `evaluation_set.json`** — 30-50 SAP question/SQL pairs, covering all failure modes found so far
6. **Slim skill files** — remove all column-selection rules that are now handled by EntityResolver; keep only structural/domain edge cases

Steps 1-4 are the core change. Step 5 should happen in parallel — it doesn't block the EntityResolver build but is required before declaring the system trustworthy.

---

## Key Principle

> The LLM should only make decisions where human judgment is genuinely required (SQL structure, ambiguous domain logic). Column selection for known entity types is not a judgment call — it is a lookup. Move lookups out of LLM prompts and into code.
