# SAP NL-to-SQL Product Roadmap

## Current State Assessment

The system is a 4-agent LangGraph pipeline (Normalizer -> Query Analyzer -> Mapper -> Planner -> Coder -> Validator -> Executor) that translates natural language into PostgreSQL for SAP schema. Core pipeline works but has critical trust, usability, and learning gaps identified through real-world testing.

### Known Issues (from 3-query stress test)

| Issue | Root Cause | Status |
|-------|-----------|--------|
| Pareto query added phantom year filter | Golden example hardcoded `WHERE YEAR = 2025`; LLM copied it literally | Fixed - filter faithfulness rules added |
| "invoice amount of alibaba cloud" rejected | Query Analyzer too aggressive on ambiguity | Fixed - permissive validation criteria |
| Same question with/without year filter gave different join strategies (7M vs 213M) | `customername` exists on both tables; INNER JOIN silently dropped rows | Fixed - minimal join rules + column availability table |

---

## TIER 1: Trust Layer (Sprint 1-2)

> Without trust, nothing else matters. These features directly prevent the class of bugs found in testing.

### 1. Confidence Score + "Show Your Work" Panel

Every answer displays:
- **Confidence badge** (High / Medium / Low) derived from: table match score from MapperStore, number of retries needed, whether joins were required, filter specificity
- **Reasoning trail**: "I picked `zvsdinvdetail` (SD Invoice) because you asked about 'invoice amount'. I filtered by customer name using ILIKE. No joins needed - all columns were on one table."
- **Annotated SQL** with business-name comments inline

**Why disruptive**: Every NL-to-SQL tool gives you an answer. None tell you *why they're confident*. This is the single biggest adoption blocker in enterprise.

**Implementation approach**:
- Add a `confidence` field to `AgentState`
- Each agent contributes a partial score (Mapper: table match quality, Validator: pass/fail count, Executor: row count vs expectation)
- Post-Executor node aggregates into a single badge
- Reasoning trail assembled from agent logs already captured in `logger.py`

**Effort**: Medium | **Impact**: Very High | **Trust Delta**: +++

---

### 2. Guardrail Alerts (Pre-Execution Warnings)

Before running SQL, detect and warn:
- "This query has NO filters - it will scan the entire invoice table (~2M rows). Add a date range?"
- "You asked for 'revenue' but didn't specify a year. Should I use all-time or current year?"
- "INNER JOIN will exclude ~15% of invoices that have no project mapping. Use all invoices instead?"

**Why disruptive**: Prevents phantom filters and silent row drops. No competitor does pre-execution guardrails.

**Implementation approach**:
- Add a `GuardrailCheck` node between Validator and Executor
- Pattern-match the generated SQL for: missing WHERE on large tables, INNER JOINs on denormalized columns, unfiltered aggregations
- Return warnings to user with options to proceed or modify
- Uses the column-availability table from `sap.o2c.md` to detect unnecessary joins

**Effort**: Low | **Impact**: Very High | **Trust Delta**: +++

---

### 3. Empty Result Intelligence

When 0 rows return, instead of "No records found":
- Run a fuzzy match: "No customer matching 'Alibba Cloud'. Did you mean 'Alibaba Cloud' (98% match)?"
- Suggest filter relaxation: "No invoices in 2026. Latest invoice date is 2025-11-30. Try 2025?"
- Show what DOES exist: "Found 0 results for project 'Phoenix'. Here are similar projects: 'Project Phoenix-2', 'Phoenix Renewal'"

**Implementation approach**:
- On empty result, extract WHERE clause values
- Run secondary queries: `SELECT DISTINCT "customername" FROM zvsdinvdetail WHERE "customername" ILIKE '%<partial>%' LIMIT 5`
- For date filters: `SELECT MIN("invoicedate"), MAX("invoicedate") FROM zvsdinvdetail`
- Present suggestions to user

**Effort**: Low | **Impact**: High | **Trust Delta**: ++

---

## TIER 2: Conversational Intelligence (Sprint 3-4)

> Makes it feel like a colleague, not a tool.

### 4. Multi-Turn Context + Drill-Down

Support follow-up queries that reference prior results:
- "Show me total invoices by customer" -> results
- "Drill into the top one" -> automatically filters by the #1 customer from previous result
- "Now show me that by quarter" -> adds time dimension to the same base query
- "Compare that with last year" -> adds YoY comparison

**Implementation approach**:
- Persist last query's SQL, selected tables, filters, and result summary in `AgentState` across turns
- Add a `ConversationMemory` that the Planner receives as context
- Detect referential phrases ("the top one", "that", "drill down") and resolve against prior result

**Effort**: High | **Impact**: High | **Trust Delta**: ++

---

### 5. Disambiguation Dialog

When the system detects ambiguity, ASK instead of guessing:
- "You said 'invoice amount'. Do you mean: (a) Billed amount from SD invoices, (b) Outstanding amount from AR invoices, (c) Both?"
- "You mentioned 'TCS'. I found 3 matches: (a) TCS Limited (Customer), (b) TCS Project (Project), (c) TCS-WBS-001 (WBS Element). Which one?"

**Implementation approach**:
- Add an `AmbiguityDetector` node between Mapper and Planner
- If multiple valid interpretations exist (>1 table choice, >1 entity match), pause the graph and return options to the user
- Use entity dictionary (built from live DB lookups) for name resolution
- Resume graph execution with user's chosen interpretation

**Effort**: Medium | **Impact**: Very High | **Trust Delta**: +++

---

### 6. Natural Language Result Narration

Instead of just a table, add a one-line natural language summary:
- "Alibaba Cloud has been invoiced a total of 213.7M across 47 invoices, with the largest single invoice being 15.2M on 2025-06-15."
- "3 customers account for 80% of your total invoice value: Delta Corp (42%), TCS (25%), Infosys (13%)."

**Implementation approach**:
- Add a post-Executor "Narrator" node
- Takes the SQL + results + original question and generates a one-line summary via LLM
- Keep it concise - one sentence for simple queries, 2-3 for analytical queries
- Include key numbers, percentages, and comparisons

**Effort**: Low | **Impact**: High | **Trust Delta**: ++

---

## TIER 3: Learning System (Sprint 5-6)

> Gets smarter with every query.

### 7. Query Memory + Golden Query Library

- Every successful query (user didn't complain) gets saved with: natural language question, generated SQL, selected tables, result row count
- Build a **similarity index** over past queries. When a new question is >85% similar to a past one, skip the full pipeline - reuse the proven SQL pattern with parameter substitution
- Users can star queries as "golden" - these become few-shot examples injected into the Coder prompt

**Why disruptive**: The system gets faster and more accurate over time. After 100 queries, it's essentially a custom-trained SQL copilot for YOUR data.

**Implementation approach**:
- Persistent storage: `golden_queries.jsonl` with fields: question, sql, tables, domain, starred, timestamp
- Similarity: TF-IDF or embedding-based cosine similarity on question text
- On match: inject as a few-shot example into Coder prompt, bypassing Planner if confidence is high
- `memory.py` already has `_query_history` (unused) - extend to persistent file-backed storage

**Effort**: Medium | **Impact**: High | **Trust Delta**: ++

---

### 8. Feedback-Driven Correction Loop

After every result, offer: "Was this what you expected? [Yes] [No - wrong table] [No - wrong filter] [No - wrong aggregation]"

On "No":
- Show what the system chose vs alternatives
- Let user pick the correct option
- Save the correction as a negative example to avoid in future

**Implementation approach**:
- Store corrections in a `corrections.jsonl` file
- Inject recent corrections into Mapper/Planner prompts as "avoid these patterns" examples
- Track correction rate as a product health metric

**Effort**: Medium | **Impact**: High | **Trust Delta**: +++

---

### 9. Auto-Healing Semantic Layer

The MapperStore Excel files are static. Make them self-updating:
- After every successful query, extract entity names (customer names, project names) and cache them
- Build a live entity dictionary from actual DB values (run `SELECT DISTINCT "customername" FROM zvsdinvdetail` periodically)
- When a user types a customer name, fuzzy-match against this dictionary BEFORE sending to the LLM

**Implementation approach**:
- Add `entity_cache.json` populated by periodic background queries
- `MapperStore.score_tables_for_question()` also checks entity cache for name matches
- Fuzzy matching via `difflib.get_close_matches()` or Levenshtein distance
- Refresh cache on startup and every N queries

**Effort**: Medium | **Impact**: Medium | **Trust Delta**: ++

---

## TIER 4: Enterprise Features (Sprint 7+)

> Makes it deployable at scale.

### 10. Role-Based Data Access

- Map authenticated users to SAP org units (company code, profit center, sales org)
- Auto-inject WHERE clauses: `AND "companycode" = '1000'` based on user's role
- Hide sensitive columns from non-authorized users
- Audit log: who queried what, when, which rows were returned

**Effort**: High | **Impact**: High | **Trust Delta**: +++

---

### 11. Scheduled Reports + Alerts

- "Run this query every Monday at 9am and email me the results"
- "Alert me when outstanding invoices exceed 50M"
- "Track this metric weekly and show me the trend"

**Implementation**: Save query + schedule + delivery channel. Run via cron. Compare results against thresholds for alerts.

**Effort**: Medium | **Impact**: Medium | **Trust Delta**: +

---

### 12. Export & Integration Hub

- Export to CSV / Excel / JSON / Google Sheets with one command
- Push results to Slack / Teams / Email
- Webhook integration: POST results to any endpoint
- Embed as iframe in existing dashboards (Tableau, Power BI)

**Effort**: Low | **Impact**: Medium | **Trust Delta**: +

---

### 13. Visual Query Builder (Hybrid Mode)

For power users who want more control:
- Show the Planner's JSON plan as a visual diagram (boxes for tables, lines for joins, filters as tags)
- Let users drag-drop to modify: remove a join, change a filter, add a column
- The modified plan feeds back into the Coder for SQL generation
- Best of both worlds: natural language for exploration, visual builder for precision

**Effort**: High | **Impact**: Medium | **Trust Delta**: +

---

## TIER 5: Moonshots

### 14. Cross-System Federation

- Query across SAP + Salesforce + Jira in one question: "Show me projects where SAP invoiced amount > contract value in Salesforce"
- Each system gets its own schema/skill layer; a federation layer merges results

**Effort**: Very High | **Impact**: Very High | **Trust Delta**: ++

---

### 15. Predictive Analytics Layer

- "Based on current billing patterns, what will Q4 revenue look like?"
- Use historical query results + time-series models to project trends
- "Which customers are likely to have outstanding invoices next month?"

**Effort**: Very High | **Impact**: High | **Trust Delta**: ++

---

### 16. Voice Interface

- "Hey SAP, what's our outstanding receivable?" via browser mic
- Valuable for executives who want answers during meetings without typing
- Pairs naturally with the narration feature (#6)

**Effort**: Medium | **Impact**: Medium | **Trust Delta**: +

---

## Prioritization Matrix

| # | Feature | Impact | Effort | Trust Delta | Sprint |
|---|---------|--------|--------|-------------|--------|
| 1 | Confidence + Show Work | Very High | Medium | +++ | 1 |
| 2 | Guardrail Alerts | Very High | Low | +++ | 1 |
| 3 | Empty Result Intelligence | High | Low | ++ | 1 |
| 5 | Disambiguation Dialog | Very High | Medium | +++ | 2 |
| 6 | NL Result Narration | High | Low | ++ | 2 |
| 4 | Multi-Turn Context | High | High | ++ | 3 |
| 7 | Query Memory | High | Medium | ++ | 4 |
| 8 | Feedback Loop | High | Medium | +++ | 4 |
| 9 | Auto-Healing Semantic Layer | Medium | Medium | ++ | 5 |
| 12 | Export Hub | Medium | Low | + | Quick win |
| 10 | Role-Based Access | High | High | +++ | 6 |
| 13 | Visual Query Builder | Medium | High | + | 7 |
| 11 | Scheduled Reports | Medium | Medium | + | 7 |
| 14 | Cross-System Federation | Very High | Very High | ++ | Moonshot |
| 15 | Predictive Analytics | High | Very High | ++ | Moonshot |
| 16 | Voice Interface | Medium | Medium | + | Moonshot |

---

## Current System Gaps Summary

| Gap | Severity | Current State |
|-----|----------|---------------|
| Ambiguity Handling | CRITICAL | No disambiguation; LLM guesses silently |
| Feedback Loop | CRITICAL | No in-session correction or clarification |
| Confidence/Explainability | HIGH | Zero - no explanation of reasoning shown to users |
| Result Presentation | HIGH | Raw tables, no context, no units, no narration |
| Multi-turn Conversation | HIGH | Every question is isolated, no context carry-over |
| Caching/Learning | HIGH | Session-only; `memory.py` tracks history but agents never use it |
| Empty Results Handling | MEDIUM | "No records found" with no suggestions |
| Query History/Audit | MEDIUM | Debug logs only, not user-facing |
| Memory Persistence | MEDIUM | Lost on process restart |
| Visualization | MEDIUM | Text-only output |
| Result Export | MEDIUM | No CSV/JSON/Excel export |
| Semantic Layer Richness | MEDIUM | No entity lookups, synonyms, or temporal expansion |
| Trust & Safety | MEDIUM | No row-level security, no cost estimates |
| Multi-language/Currency | LOW | English-only, no currency handling |
