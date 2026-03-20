# SAP NL-to-SQL: Updated Product Plan

## Why this update
This plan refines the existing roadmap to match the current codebase and close gaps in delivery sequencing, measurability, and enterprise readiness.

Current implementation baseline:
- CLI-first LangGraph workflow:
  - `Normalizer -> Query Analyzer -> Mapper -> Planner -> Coder -> Validator -> Executor`
- Strong SQL safety controls already exist:
  - Join registry enforcement
  - Static SQL validation before execution
- Current limitations:
  - No session persistence
  - No user-facing confidence/explanations
  - No human-in-the-loop pause/resume flow
  - No formal evaluation harness for roadmap success criteria

---

## Planning principles
1. Trust and correctness before UX polish.
2. Every roadmap item must have a measurable KPI.
3. Build enabling platform capabilities before dependent features.
4. Ship in thin vertical slices with rollback-safe toggles.

---

## Tier 0: Foundation (Sprint 0, mandatory)

### Goals
- Establish objective baselines and regression safety before adding behavior.

### Deliverables
1. Evaluation harness
- Add SAP-focused evaluation dataset (minimum 80-120 queries across O2C/P2P/R2R, joins, aggregates, ambiguity cases).
- Add automated scoring for:
  - SQL validity rate
  - Execution success rate
  - Semantic correctness rate (result match or rule-based proxy)
  - Join correctness rate

2. Telemetry and trace model
- Persist per-query execution trace:
  - user question, normalized question
  - selected tables/skills
  - generated SQL
  - retries, errors
  - row count, latency, outcome
- Add a structured `query_runs.jsonl` log (or sqlite table) for product metrics.

3. Quality gates in CI/local
- Add a repeatable evaluation command and release gate:
  - Block release if regression > agreed threshold.

### Exit criteria
- Baseline metrics captured for at least 100 benchmark runs.
- Repeatable evaluation pipeline exists.

---

## Tier 1: Trust Layer (Sprint 1-2)

### 1. Confidence + Explainability
Refine existing idea into calibrated output:
- Add `confidence_score` (0-1) + `confidence_label` (High/Medium/Low).
- Add `reasoning_trace` fields in state (not full chain-of-thought; concise factual trace):
  - why table chosen
  - why joins used
  - why filters applied
- Calibration pass:
  - tune score buckets against benchmark outcomes before exposing labels.

KPIs:
- Confidence calibration error (bucket mismatch) < target threshold.
- User override rate reduced sprint-over-sprint.

### 2. Guardrail Checks (pre-execution)
Upgrade from pattern-only checks to hybrid checks:
- Heuristics:
  - unfiltered scan on large tables
  - risky INNER JOIN on known denormalized paths
  - broad aggregates without business period context
- Optional DB-backed estimate:
  - `EXPLAIN` cost/rows for high-risk SQL
- Return warning + explicit proceed/modify action.

KPIs:
- Reduction in high-cost query incidents.
- Reduction in user-reported wrong-total incidents.

### 3. Empty Result Intelligence
- On zero rows, run targeted diagnostics:
  - nearest entity matches
  - available date range hints
  - suggested filter relaxation

KPIs:
- Recovery rate from zero-result interactions.
- Follow-up success after suggestion.

---

## Tier 2: Interaction Layer (Sprint 2-3)

### 4. Human-in-the-loop pause/resume protocol
This is an enabling capability for disambiguation and guardrails.

Deliverables:
- Introduce an interaction state machine:
  - `RUNNING`, `AWAITING_USER_CHOICE`, `RESUMED`, `COMPLETED`
- Persist pending options and selected decision.
- Support graph resume with chosen branch.

### 5. Disambiguation Dialog
- Trigger only when ambiguity confidence exceeds threshold:
  - table ambiguity
  - entity ambiguity
  - metric ambiguity (e.g., billed vs outstanding)
- Show short selectable options; continue with chosen intent.

KPIs:
- Ambiguity-related error rate down.
- Clarification acceptance rate up.

### 6. Result Narration
- Add concise business summary (1-2 lines) derived from result metadata.
- Include units and time period explicitly when present.

KPIs:
- Reduced re-query rate for “what does this mean?” style follow-ups.

---

## Tier 3: Stateful Intelligence (Sprint 3-4)

### 7. Multi-turn Context
- Persist last successful query context:
  - SQL, selected tables, filters, top entities, result summary
- Resolve references: “top one”, “that customer”, “compare with last year”.

### 8. Persistent Query Memory + Golden Patterns
- Move from session-only memory to persistent store.
- Save successful query templates and retrieve by similarity.
- Start with TF-IDF/cosine; avoid heavy embedding dependency initially.

### 9. Feedback-driven corrections
- Capture structured correction reasons:
  - wrong table, wrong filter, wrong aggregation, wrong join
- Feed recent corrections into mapper/planner prompts as constraints.

KPIs:
- Correction rate trend down.
- Repeated-failure pattern recurrence down.

---

## Tier 4: Enterprise Readiness (Sprint 4-5)

### 10. RBAC + policy injection (move earlier)
This should not wait until late phase for enterprise SAP use.

Deliverables:
- User scope to data scope mapping (company code/profit center/sales org).
- Automatic policy predicates injected before execution.
- Sensitive-column masking rules.
- Audit record per query request.

KPIs:
- 100% scoped queries for non-admin users.
- Policy bypass incidents: zero.

### 11. Export and delivery
- CSV/JSON/Excel export.
- Scheduled execution and threshold alerts.
- Delivery connectors (email/webhook first, chat integrations later).

KPIs:
- Scheduled report success rate.
- Export usage and failure rates.

---

## Deferred (Moonshots / after stability)
Only start once Tier 0-4 KPIs are stable for multiple releases:
- Cross-system federation
- Predictive analytics
- Voice interface
- Visual query builder

---

## Updated priority order
1. Foundation metrics + regression harness
2. Confidence/explainability
3. Guardrails
4. Empty-result intelligence
5. HITL pause/resume
6. Disambiguation
7. Multi-turn context
8. Persistent memory + golden patterns
9. Feedback correction loop
10. RBAC + audit
11. Export/scheduling
12. Moonshots

---

## Technical change map (code-oriented)
- `state.py`
  - add: `confidence_score`, `confidence_label`, `reasoning_trace`, `interaction_state`, `pending_choices`, `session_id`
- `main.py`
  - add interaction loop support for pause/resume choices
  - add post-run telemetry emission
- `agents/`
  - new node: `guardrail_node`
  - new node: `ambiguity_detector_node`
  - optional post node: `narrator_node`
- `memory.py`
  - extend to file-backed or sqlite-backed persistent memory
- new module:
  - `telemetry_store.py` for query run records
  - `eval_runner.py` for benchmark scoring

---

## Release gates (must pass before promoting)
1. SQL validity >= agreed threshold on benchmark set.
2. Execution success >= agreed threshold.
3. No critical regressions on join correctness cases.
4. Guardrail false-positive/false-negative rates within target band.
5. RBAC policy tests pass (once Tier 4 begins).

---

## Immediate next 2-week execution plan
1. Build Tier 0 evaluation harness and telemetry schema.
2. Implement confidence trace fields and basic scoring pipeline.
3. Add first guardrail node with no-block warnings.
4. Ship zero-result suggestion fallback for customer/date filters.

