# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

SAP-specific NL-to-SQL system using LangGraph. Translates natural language questions about SAP business data into PostgreSQL queries, targeting a SAP schema (`1WAVDY30JV`) with domain-specific views across O2C, P2P, and R2R business processes.

## Running the System

```bash
uv run python main.py          # Start interactive CLI
uv run python audit_db.py      # Inspect database schema and foreign keys
```

Dependencies are managed by `uv` via `pyproject.toml`. No test suite exists currently.

## Configuration (.env)

```
OLLAMA_URL=http://localhost:11434
LLM_MODEL=qwen2.5:32b
LLM_TIMEOUT=120

DB_TYPE=postgresql
DB_HOST=localhost
DB_PORT=5432
DB_NAME=<database_name>
DB_USER=<username>
DB_PASSWORD=<password>
DB_SCHEMA=1WAVDY30JV
```

`DB_SCHEMA` defaults to `1WAVDY30JV` if unset. All three agent model vars (`MAPPER_MODEL`, `PLANNER_MODEL`, `CODER_MODEL`) resolve to `LLM_MODEL` — they are not independently configurable via env.

## Architecture: 4-Agent LangGraph Workflow

```
Question → Mapper → Planner → Coder → Executor → (retry loop back to Coder) → Results
```

**All LLM calls are raw HTTP POST requests to Ollama's `/api/generate` endpoint** — no LangChain LLM wrappers are used.

### Agent Responsibilities

| Agent | File | Purpose |
|-------|------|---------|
| **Mapper** | `agents/mapper.py` | Classifies question into SAP domain (O2C/P2P/R2R), selects relevant tables, prunes schema to only needed tables, filters relationships |
| **Planner** | `agents/planner.py` | Generates a JSON execution plan (primary table, joins, filters, aggregations) using pruned schema |
| **Coder** | `agents/coder.py` | Generates executable SQL from the plan + domain skill file; incorporates error feedback on retry |
| **Executor** | `agents/executor.py` | Executes SQL via SQLAlchemy; auto-appends `LIMIT 100` if absent; formats results as `{columns, rows, total}` |

### Retry Loop

The `should_retry` router in `main.py` sends failed executions back to Coder with `error_feedback`. The retry limit is **hardcoded to 3** in `main.py` (the `MAX_RETRIES` env var is documented in comments but not actually read by the router).

### State (`state.py`)

`AgentState` is a TypedDict flowing through the graph. Key fields:
- `schema_dict` — pruned schema (only selected tables) from Mapper
- `selected_skills` — list of skill filenames to load (e.g., `["sap_o2c.md"]`)
- `plan` — JSON dict from Planner
- `sql` — raw SQL string from Coder
- `error_feedback` — DB error message passed back to Coder on retry
- `retry_count` — incremented by Executor on failure

## SAP Domain Mapping

The Mapper hardcodes three SAP domains and their associated views:

| Domain | Description |
|--------|-------------|
| **O2C** | Order-to-Cash: quotations, contracts, billing plans, SD invoices, AR invoices, payments |
| **P2P** | Procure-to-Pay: purchase reqs, purchase orders, goods receipts, AP invoices, payments |
| **R2R** | Record-to-Report: GL detail, budget/asset reports |

## Skills Files (`skills/`)

Domain-specific SQL generation rules injected into the Coder's prompt:

- `sap.o2c.md` — O2C join paths, revenue filter rules, golden example queries
- `mysql_skill.md` / `postgres_skill.md` — DB-specific syntax guidelines
- `technical.md` — general technical rules

**Important**: The Mapper sets `selected_skills` to `["sap_o2c.md"]` (with underscore), but the actual file on disk is `sap.o2c.md` (with dot). The `memory.load_skill()` call would silently return empty string if the filename doesn't match.

## SQL Generation Rules (Critical)

When generating or reviewing SQL for this system:
- All identifiers must be **double-quoted**: `"schema"."table"."column"`
- Column/table names are **lowercase** in this PostgreSQL schema
- SAP IDs are **TEXT type** — use single quotes: `'10005'`
- Revenue from `zvsdinvdetail`: use `totalinvoiceamountdc` (no `debitcreditindicator` column exists in the actual schema despite being referenced in older skill docs)
- Project joins: `zvsdinvdetail.projectdefinition = zvprj_overview.projectdefinition`
- String searches: always use `ILIKE '%value%'`

## Key Utilities

- **`config.py`** — singleton `Config` class; use `config` instance everywhere. Builds DB URL with schema as `search_path`
- **`memory.py`** — `SessionMemory` singleton caching schema (tuple of `schema_dict, relationships`) and skill file contents across agent invocations
- **`schema.py`** — loads full schema via SQLAlchemy `inspect()`; results cached in `memory`
- **`utils.py`** — `clean_llm_json()` and `clean_llm_sql()` strip `<think>` tags (reasoning models), markdown fences, and extract usable output
- **`logger.py`** — writes INFO to console, DEBUG to `nl2sql_YYYYMMDD.log`
- **`db.py`** — contains debug `print()` statements for DB credentials; also has `get_db_url()` (duplicating `config.get_db_url()`)
