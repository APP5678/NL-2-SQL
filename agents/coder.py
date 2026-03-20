"""
Coder Node: Generates executable PostgreSQL SQL from the plan and enriched schema.

Uses enriched schema context (business names + value examples) for higher accuracy.
Falls back to bare schema_dict if enriched schema not available.
Incorporates error feedback from Validator or Executor on retry.
"""

import json

import requests

from config import config
from join_registry import format_joins_for_prompt, get_joins_for_tables
from logger import log_sql, logger
from memory import memory
from utils import clean_llm_sql, format_enriched_schema_for_prompt


def coder_node(state: dict) -> dict:
    """Generates executable SQL based on plan, enriched schema, and domain skill."""
    logger.info("-" * 50)
    skills = state.get("selected_skills", [])
    domain_label = ", ".join(
        s.replace("sap.", "").replace(".md", "").upper()
        for s in skills
        if "common" not in s
    ) or state.get("domain", "Unknown")
    current_retry = state.get("retry_count", 0)
    logger.info(
        f"[CODER] Generating SQL for Domain(s): {domain_label} (Retry: {current_retry})"
    )

    # 1. Prepare context
    plan = state.get("plan", {})
    plan_str = json.dumps(plan, indent=2) if isinstance(plan, dict) else str(plan)

    # Use enriched schema if available, fall back to bare schema_dict
    enriched = state.get("enriched_schema_dict", {})
    if enriched:
        schema_context = format_enriched_schema_for_prompt(enriched)
    else:
        schema_context = json.dumps(state.get("schema_dict", {}), indent=2)

    # Coder relies on the enriched schema + inline rules + mandatory join paths.
    # Knowledge files are intentionally NOT loaded here — they bloat the prompt and
    # cause LLM timeout for multi-table queries. The enriched schema already provides
    # column names, business labels, and value examples.
    sap_skills = ""

    # Error feedback from previous Validator or Executor failure
    feedback_section = ""
    error_feedback = state.get("error_feedback", "")
    if error_feedback:
        feedback_section = f"""
[PREVIOUS ATTEMPT FAILED - Retry {current_retry}]
ERROR: {error_feedback}
INSTRUCTION: Fix the SQL based on the error above. Check column names against the schema exactly.
"""

    # Use normalized question when available
    question = state.get("normalized_question") or state.get("question", "")

    # Build mandatory join context from the registry
    selected_tables = state.get("selected_tables", [])
    mandatory_joins = get_joins_for_tables(selected_tables)
    join_context = format_joins_for_prompt(mandatory_joins)

    # 2. Build prompt
    prompt = f"""[SYSTEM ROLE]
You are a Senior SAP PostgreSQL Expert. Generate a single, complete, executable SELECT statement.

[SCHEMA]
PostgreSQL schema name: "{config.DB_SCHEMA}"
All table and column identifiers are LOWERCASE and must be DOUBLE-QUOTED.

[STRICT SQL RULES]
1. Identifiers: Always double-quote schema, table, and column names.
   Correct:   SELECT "1WAVDY30JV"."zvsdinvdetail"."totalinvoiceamountdc"
   Wrong:     SELECT totalinvoiceamountdc  (no quotes)
   Wrong:     SELECT "TOTALINVOICEAMOUNTDC"  (wrong case — must be lowercase)
2. SAP IDs are stored as TEXT — use single quotes: WHERE "projectdefinition" = '10005'
3. String searches: always use ILIKE '%value%' (never = for descriptive text fields)
4. No DDL or DML — SELECT only.
5. "TOP N" QUERIES — When the user asks for "top invoices", "top customers", "top suppliers", "highest invoices", "largest orders", etc.:
   - This means individual ROWS ranked by amount — NOT a SUM or aggregate.
   - Use: ORDER BY <amount_column> DESC LIMIT {config.TOP_N}
   - If the user specifies a number (e.g. "top 10"), use that number. Otherwise default to LIMIT {config.TOP_N}.
   - WRONG: SELECT SUM("totalinvoiceamountdc") ... ORDER BY ... (this collapses everything into one number)
   - CORRECT: SELECT "invoicenumber", "customername", "totalinvoiceamountdc" FROM ... ORDER BY "totalinvoiceamountdc" DESC LIMIT {config.TOP_N}
   - Aggregation queries (SUM, COUNT, AVG) must NEVER have LIMIT unless ranking aggregated groups (e.g. "top customers by total spend" → GROUP BY + ORDER BY + LIMIT).
6. JOIN ENFORCEMENT: Use exact join conditions from MANDATORY JOIN PATHS below. Never guess joins from column name similarity.
7. MINIMAL JOINS: Do NOT join tables unless you need columns that ONLY exist on the joined table. The following columns exist directly on "zvsdinvdetail" — do NOT join "zvprj_overview" just to get them:
   "customername", "billtopartycode", "totalinvoiceamountdc", "invoicedate", "projectdefinition",
   "projectdescription", "projectpersonresponsiblename", "projectapplicantname", "projectcreatedon".
   An unnecessary INNER JOIN drops rows without matching projects and produces WRONG totals.
   ONLY join "zvprj_overview" when you need columns that exist EXCLUSIVELY on zvprj_overview:
   "startdate", "enddate", "userstatuscode", "userstatustext", "projectprofile", "personresponsiblename",
   "salesorg", "profitcenter", "masterproject" — these do NOT exist on "zvsdinvdetail".
8. FILTER FAITHFULNESS: Only add WHERE filters that the user EXPLICITLY requests. Do NOT add date/year filters unless the user specifies a time period. Do NOT add status codes or any filter the user did not ask for. Do NOT copy filters from example queries — adapt to the actual question.
9. NAMED ENTITY TYPE CLASSIFICATION: Identify what TYPE of entity the user refers to before choosing a filter column:
    - PERSON (human name, e.g. "Sumit Kumar Chowdhary") → filter on `"projectpersonresponsiblename" ILIKE '%name%'` when querying `zvsdinvdetail`. CRITICAL: `zvsdinvdetail` does NOT have `personresponsiblename` or `applicantname` — use `projectpersonresponsiblename` and `projectapplicantname` instead. (`personresponsiblename` and `applicantname` exist only on `zvprj_overview`.) NEVER use `projectdescription` or `customername` for a human name.
    TABLE OWNERSHIP — never mix these:
    - `"projectpersonresponsiblename"` → EXISTS ONLY ON `"zvsdinvdetail"`, NEVER on `"zvprj_overview"`
    - `"projectapplicantname"` → EXISTS ONLY ON `"zvsdinvdetail"`, NEVER on `"zvprj_overview"`
    - `"personresponsiblename"` → EXISTS ONLY ON `"zvprj_overview"`, NEVER on `"zvsdinvdetail"`
    - `"applicantname"` → EXISTS ONLY ON `"zvprj_overview"`, NEVER on `"zvsdinvdetail"`
    - CUSTOMER/COMPANY (e.g. "Alibaba Cloud", "TCS") → filter on `"customername" ILIKE '%name%'` on `zvsdinvdetail`
    - PROJECT NAME (e.g. "Project Phoenix") → filter on `"projectdescription" ILIKE '%Phoenix%'` on `zvprj_overview`
    - SAP CODE (e.g. "E0010", "1000") → exact match: `= 'E0010'` (no ILIKE)
10. COLUMN HALLUCINATION PREVENTION — Critical column rules:
    - `zvprj_overview` date columns: use `"startdate"` for project start, `"enddate"` for project end. NEVER use `"invoicedate"`, `"cddate"`, or `"cdd"` on this table — they do NOT exist on `zvprj_overview`.
    - `zvwbs_overview` project filter: use `"projectexternalid"` to filter or join by project. NEVER use `"projectdefinition"` on this table — it does NOT exist. For WBS completion date, use `"cdd"`, NOT `"startdate"` or `"enddate"`. NOTE: `"cdd"` exists ONLY on `zvwbs_overview`, NEVER on `zvprj_overview`.
    - Project type ("customer projects", "capex projects"): use `"projectprofile"` on `zvprj_overview`. Values: 'C000001'=Capex, 'C000002'=Customer, 'C000003'=Opex. NEVER search `"customername"` for project type.
      CRITICAL FOR WBS QUERIES: When filtering WBS by project type, you MUST join `zvwbs_overview` to `zvprj_overview` and apply the filter on `zvprj_overview`. DO NOT put `"projectprofile"` in the WHERE clause referencing `zvwbs_overview` — that column does NOT exist on `zvwbs_overview`.
      CORRECT pattern for "WBS for customer projects":
        FROM "1WAVDY30JV"."zvwbs_overview" w
        JOIN "1WAVDY30JV"."zvprj_overview" p ON w."projectexternalid" = p."projectdefinition"
        WHERE p."projectprofile" = 'C000002'
      WRONG pattern:
        FROM "1WAVDY30JV"."zvwbs_overview" WHERE "projectprofile" = 'C000002'  -- projectprofile doesn't exist on zvwbs_overview!
    - Status filtering: only add `"userstatuscode"` filter if the user explicitly asks for a status. "active projects" → `'E0010'`. "all projects" or "end dates of projects" → NO status filter.
11. PR CONVERSION ANALYSIS — when asked "how many PRs were converted to POs vs still pending by plant":
    - Use ONLY `zvpurreqdet` (single table, no join to `zv_purch_order`)
    - The `"purchaseorder"` column on `zvpurreqdet` contains the linked PO number (empty/null if not yet converted)
    - Pattern: `COUNT(DISTINCT CASE WHEN "purchaseorder" IS NOT NULL AND "purchaseorder" <> '' THEN "purchaserequisition" END) AS converted_to_po`
    - Pattern: `COUNT(DISTINCT CASE WHEN "purchaseorder" IS NULL OR "purchaseorder" = '' THEN "purchaserequisition" END) AS pending_prs`
    - Date filter: `EXTRACT(YEAR FROM "requisitiondate") = 2024` — NEVER use `pr_requisition_date` (wrong name)
    - DO NOT join `zv_purch_order` for this query — it would drop pending PRs that have no PO match
11b. P2P PURCHASE ORDER COLUMN NAMES — use EXACT names from the schema:
    - PO date: `"createdon"` on `zv_purch_order`. NEVER use `"po_created_on"`, `"documentdate"`, `"orderdate"`, or any prefixed variant.
    - PO amount: `"netordervalue"` or `"grossordervalue"` on `zv_purch_order`. NEVER use `"po_net_ordervalue"`, `"po_value"`, `"order_value"`, or any prefixed variant.
    - Supplier name: `"suppliername"` on `zv_purch_order`. NEVER use `"vendor_name"` or `"po_suppliername"`.
    - AP payment date: `"paidondate"` on `zv_ap_payment`. NEVER use `"payment_date"`, `"paid_on_date"`.
    - AP payment amount: `"receivedamtbank_dc"` on `zv_ap_payment`. NEVER use `"payment_amount"`, `"paid_amount"`.
    - AP vendor name: `"vendorname"` on `zv_ap_payment`. NEVER use `"suppliername"` (that column is on `zv_purch_order`, NOT `zv_ap_payment`).
11c. P2P FULL LIFECYCLE (top suppliers with PO/GR/Invoice/Payment breakdown):
    When asked for "top N suppliers by PO value" with GR/invoice/payment breakdown:
    - These 4 tables do NOT share FK keys: `zv_purch_order`, `zv_goods_receipt`, `zmm_invc_det`, `zv_ap_payment`
    - Use the CTE pattern: separate CTEs aggregating each table by supplier name, then LEFT JOIN by name
    - Supplier name columns: `"suppliername"` on `zv_purch_order` and `zv_goods_receipt`, `"invoicingparty"` on `zmm_invc_det`, `"vendorname"` on `zv_ap_payment`
    - NEVER attempt direct FK joins between these tables (no shared FK columns across all 4)
    - Pattern:
        WITH top_po AS (SELECT "suppliername", SUM("grossordervalue") AS total_po FROM "1WAVDY30JV"."zv_purch_order" WHERE "deletionindicator" IS NULL GROUP BY "suppliername" ORDER BY total_po DESC LIMIT 5),
        gr_agg AS (SELECT "suppliername", SUM("amountinlocalcurrency") AS total_gr FROM "1WAVDY30JV"."zv_goods_receipt" GROUP BY "suppliername"),
        ap_agg AS (SELECT "vendorname", SUM("receivedamtbank_dc") AS total_paid FROM "1WAVDY30JV"."zv_ap_payment" GROUP BY "vendorname")
        SELECT t."suppliername", t.total_po, g.total_gr, a.total_paid
        FROM top_po t LEFT JOIN gr_agg g ON g."suppliername" = t."suppliername" LEFT JOIN ap_agg a ON a."vendorname" = t."suppliername"
12. O2C PAYMENT CHAIN — column placement is CRITICAL:
    Join order: zvsdinvdetail (inv) → zv_ar_invc_det (link) → zv_pay_coll_sum (pay)
    ON clauses: inv."invoicenumber" = link."invoicenumber"
                link."accountinginvoicenumber" = pay."refdocument"
    `receivedamtbank_dc` → ONLY on `zv_pay_coll_sum` alias `pay`
    `zv_ar_invc_det` alias `link` is the LINKING TABLE ONLY — it has NO payment amount column.
    WRONG: link."receivedamtbank_dc"  |  CORRECT: pay."receivedamtbank_dc"

[SCHEMA METADATA WITH BUSINESS CONTEXT]
{schema_context}

[MANDATORY JOIN PATHS — USE ONLY THESE]
You MUST use these exact ON clauses. Do NOT invent join conditions.

{join_context}

[LOGICAL EXECUTION PLAN]
{plan_str}

{feedback_section}
{sap_skills}

[USER QUESTION]
"{question}"

[OUTPUT REQUIREMENT]
Return ONLY the raw SQL query. No explanation. No markdown. No code fences.
"""

    try:
        response = requests.post(
            config.get_ollama_endpoint("generate"),
            json={
                "model": config.CODER_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0, "num_ctx": 32768, "num_predict": 1024},
            },
            timeout=config.LLM_TIMEOUT,
        )

        raw_response = response.json().get("response", "").strip()
        sql = clean_llm_sql(raw_response)

        if not sql:
            logger.error("[CODER] Cleaned SQL is empty!")
            return {
                "sql": "",
                "error_feedback": "Coder generated an empty response.",
                "success": False,
            }

        log_sql(sql)
        return {
            "sql": sql,
            "error_feedback": "",
            "success": False,  # Executor/Validator will set this to True
        }

    except Exception as e:
        logger.error(f"[CODER] Error: {str(e)}")
        return {
            "sql": "",
            "error_feedback": f"Coder Node Error: {str(e)}",
            "success": False,
        }
