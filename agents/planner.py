"""
Planner Node: Generates a structured JSON SQL execution plan.

Uses the enriched schema (technical names + business names + value examples)
to produce precise column-level plans for the Coder node.
"""

import json
import requests

from config import config
from join_registry import format_joins_for_prompt, get_joins_for_tables
from logger import logger
from memory import memory
from utils import clean_llm_json, format_enriched_schema_for_prompt


def planner_node(state: dict) -> dict:
    """Analyzes the query and creates a technical SQL execution plan."""
    logger.info("-" * 50)
    domains = state.get("selected_skills", [])
    domain_label = ", ".join(s.replace("sap.", "").replace(".md", "").upper() for s in domains if "common" not in s) or state.get("domain", "Unknown")
    logger.info(f"[PLANNER] Drafting technical plan for {domain_label} domain(s)")

    # Use normalized question when available
    question = state.get("normalized_question") or state.get("question", "")

    # Use enriched schema if available, fall back to bare schema_dict
    enriched = state.get("enriched_schema_dict", {})
    if enriched:
        schema_context = format_enriched_schema_for_prompt(enriched)
    else:
        schema_context = json.dumps(state.get("schema_dict", {}), indent=2)

    # Build mandatory join context from the registry
    selected_tables = state.get("selected_tables", [])
    mandatory_joins = get_joins_for_tables(selected_tables)
    join_context = format_joins_for_prompt(mandatory_joins)

    # Planner does NOT load skill files — the inline PLANNING RULES cover the same logic
    # and adding skill files pushes large multi-table prompts over the 8192 context limit.
    # Skill files are loaded by the Mapper (for table selection) and Coder (for SQL gen).
    sap_skills = ""

    # Knowledge files are not loaded by the Planner either.
    sap_knowledge = ""

    prompt = f"""[SYSTEM ROLE]
You are a Lead SAP Data Architect. Create a precise logical SQL execution plan for the query below.

[USER QUESTION]
"{question}"

[SAP DOMAINS]
Tables span: {domain_label}

[AVAILABLE SCHEMA WITH BUSINESS CONTEXT]
{schema_context}

[MANDATORY JOIN PATHS — USE ONLY THESE]
You MUST use these exact ON clauses when joining tables. Do NOT invent join conditions.
Copy ON clauses EXACTLY from below. If no registered path exists between two tables, do NOT join them.

{join_context}

[PLANNING RULES]
1. ONLY reference columns that exist in the schema above — do NOT invent column names.
2. All column names in this schema are LOWERCASE (e.g., "totalinvoiceamountdc" not "AMOUNT").
3. For project filtering: use "projectdefinition" as the join key between invoice/quotation/contract tables and "zvprj_overview".
4. For text searches: plan to use ILIKE '%value%' (never exact equals for descriptions).
5. For amounts: use the exact column name from the schema (e.g., "totalinvoiceamountdc" for invoice amounts).
6. Specify the JOIN type (INNER JOIN or LEFT JOIN) in join_operations.
7. In the "filters" list, use actual column names from the schema, not business names.
8. Copy ON clauses EXACTLY from the MANDATORY JOIN PATHS section. If no registered path exists between two tables, do NOT join them.
9. MINIMAL JOINS: Do NOT join tables unless you need columns that ONLY exist on the joined table. Check if all needed columns exist on a single table first. IMPORTANT: "customername", "billtopartycode", "totalinvoiceamountdc", "invoicedate", "projectdefinition" are ALL on "zvsdinvdetail" — do NOT join "zvprj_overview" just to get these. An unnecessary INNER JOIN silently drops rows and produces wrong totals.
10. ANALYTICAL QUERIES: For "top N% of total", "Pareto", "80/20", or "cumulative" questions, plan a CTE-based approach: first CTE aggregates per group, second CTE computes cumulative percentage using window functions (ORDER BY amount DESC), outer query filters by cumulative threshold.
11. FILTER FAITHFULNESS: Only add filters (date ranges, year filters, status filters) that the user EXPLICITLY mentions. Do NOT assume or add default time filters. Do NOT add status codes (like userstatuscode = 'E0010') unless the user asked for them. If the user asks "total invoice amount" without mentioning a year, query ALL data with no date filter.
12. NAMED ENTITY TYPE CLASSIFICATION: Before choosing a filter column, identify what TYPE of entity the user refers to:
    - PERSON (human name, e.g. "Sumit Kumar Chowdhary", "Rajesh Sharma") → use `projectpersonresponsiblename` or `projectapplicantname` on `zvsdinvdetail` — NO JOIN needed. CRITICAL: `zvsdinvdetail` does NOT have `personresponsiblename` or `applicantname` — those exist only on `zvprj_overview`. NEVER map a human name to `projectdescription` or `customername`.
    - CUSTOMER/COMPANY (e.g. "Alibaba Cloud", "TCS", "Infosys") → use `customername` on `zvsdinvdetail`
    - PROJECT (e.g. "Project Phoenix", "Phoenix Renewal") → use `projectdescription` on `zvprj_overview`
    - SAP CODE/ID (e.g. "E0010", "10005") → use exact match with single quotes, no ILIKE
13. COLUMN HALLUCINATION PREVENTION — Use only these exact column names:
    - `zvprj_overview` dates: `startdate` (project start), `enddate` (project end). NOT `invoicedate`, NOT `cddate`.
    - `zvwbs_overview` project link: `projectexternalid` (NOT `projectdefinition`). WBS date: `cdd` (NOT `startdate`, NOT `enddate`).
    - Project type filter: `projectprofile` on `zvprj_overview`. Values: 'C000001'=Capex, 'C000002'=Customer, 'C000003'=Opex.
    - Status filter: `userstatuscode` on `zvprj_overview`. Only add if user explicitly asks: 'E0010'=Active, 'E0018'=Completed.
14. TABLE CONNECTIVITY — MANDATORY: If 2 or more tables were selected by the Mapper, your `join_operations` list MUST be non-empty. A plan with `"join_operations": []` is ONLY valid when exactly ONE table was selected.
    - `zvwbs_overview` + `zvprj_overview` ALWAYS requires this join: {{"table": "zvprj_overview", "on": "zvwbs_overview.projectexternalid = zvprj_overview.projectdefinition", "type": "INNER JOIN"}}
    - CRITICAL: `projectprofile` is a column on `zvprj_overview` — NEVER on `zvwbs_overview`. When filtering by project type on a WBS query, the filter MUST go in the join condition or WHERE applied to `zvprj_overview`, never as a standalone filter on `zvwbs_overview`.
    - `zvsdinvdetail` + `zvprj_overview` join: `zvsdinvdetail.projectdefinition = zvprj_overview.projectdefinition`
    - `zvsdinvdetail` → `zv_ar_invc_det` → `zv_pay_coll_sum` (3-table chain): always declare all 2 join_operations.

[RESPONSE FORMAT - JSON ONLY]
{{
    "analysis": "Brief description of the approach",
    "primary_table": "exact_table_name",
    "join_operations": [
        {{
            "table": "joined_table_name",
            "on": "left_table.column = right_table.column",
            "type": "INNER JOIN"
        }}
    ],
    "filters": ["column_name ILIKE '%value%'", "other_col = 'code'"],
    "aggregations": ["SUM(column_name)", "COUNT(*)"],
    "group_by": ["col1", "col2"],
    "order_by": ["sum_col DESC"],
    "columns_to_select": ["col1", "col2", "alias_for_aggregation"]
}}
"""

    try:
        response = requests.post(
            config.get_ollama_endpoint("generate"),
            json={
                "model": config.PLANNER_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0, "num_ctx": 32768, "num_predict": 512}
            },
            timeout=config.LLM_TIMEOUT
        )

        raw_text = response.json().get("response", "{}")
        plan_dict = clean_llm_json(raw_text)
        logger.info(f"[PLANNER] Plan: {json.dumps(plan_dict, indent=2)[:500]}")
        return {"plan": plan_dict}

    except Exception as e:
        logger.error(f"[PLANNER] Error: {str(e)}")
        return {"plan": {"analysis": "Error in planner", "join_operations": []}}
