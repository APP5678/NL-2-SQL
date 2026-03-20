"""
Mapper Node: Table-first selection with multi-domain skill loading.

The mapper does NOT force a single domain classification. Instead:
1. Pre-ranks ALL tables by semantic similarity to the question
2. Asks the LLM to select the minimum tables needed (from any domain)
3. Infers domains from the selected tables
4. Loads skill files for all relevant domains + sap.common.md
5. Builds enriched schema for downstream nodes
"""

import json
import requests

from config import config
from logger import logger
from mapper_store import MapperStore
from memory import memory
from schema import load_schema
from utils import clean_llm_json


def _get_or_load_mapper_store() -> MapperStore:
    """Return cached MapperStore, loading from disk if needed."""
    store = memory.get_mapper_store()
    if store is None:
        store = MapperStore()
        memory.set_mapper_store(store)
    return store


def mapper_node(state: dict) -> dict:
    """
    1. Scores all tables semantically using MapperStore
    2. Calls LLM to select tables freely (no forced domain)
    3. Infers domain(s) from selected tables
    4. Loads skill files for all relevant domains + common
    5. Prunes and enriches schema for downstream nodes
    """
    logger.info("-" * 50)
    logger.info("[MAPPER] Selecting tables (table-first, multi-domain)")

    # Use normalized question if available, fall back to raw question
    question = state.get("normalized_question") or state.get("question", "")

    # Load full DB schema
    full_schema, all_relationships = load_schema()

    # Load mapper store
    store = _get_or_load_mapper_store()

    # 1. Pre-rank tables by semantic similarity to the question
    ranked_tables = store.score_tables_for_question(question, top_n=15)

    # 2. Build a candidates summary for the LLM prompt
    candidates_lines = []
    for tbl, score in ranked_tables:
        biz_name = store.get_table_business_name(tbl)
        domain = store.get_domain_for_table(tbl)
        candidates_lines.append(f"  - {tbl:35s} ({biz_name}) [{domain}] score={score:.1f}")
    candidates_text = "\n".join(candidates_lines) if candidates_lines else "(no strong matches)"

    # Full table reference across all domains
    all_tables_text = store.get_all_tables_summary()

    # Pre-infer candidate domains from top-scored tables and load skill files
    candidate_domains = store.get_domains_for_tables([t for t, _ in ranked_tables[:8]])
    skill_context_parts = []
    for domain_name in candidate_domains:
        skill_content = memory.load_skill(f"skills/skill.{domain_name.lower()}.md")
        if skill_content:
            skill_context_parts.append(f"[DOMAIN SKILL — {domain_name}]\n{skill_content}")
    common_skill = memory.load_skill("skills/skill.common.md")
    if common_skill:
        skill_context_parts.append(f"[DOMAIN SKILL — COMMON]\n{common_skill}")
    skill_context = "\n\n".join(skill_context_parts)

    prompt = f"""[SYSTEM]
You are a Lead SAP Architect. Your job is to select the MINIMUM set of tables needed to answer the question.

[USER QUESTION]
"{question}"

[SEMANTICALLY SCORED CANDIDATE TABLES]
These tables were pre-ranked by keyword similarity to the question:
{candidates_text}

[FULL TABLE REFERENCE]{all_tables_text}

[DOMAIN SKILL FILES — LIFECYCLE CHAINS AND ANTI-PATTERNS]
Use the rules below to identify the COMPLETE set of tables required for the question type.
{skill_context}

[TABLE SELECTION RULES]
- Use EXACT lowercase table names as shown above
- Select the MINIMUM tables needed — do not include unnecessary tables
- You may select tables from MULTIPLE domains if the question requires it
- If the question asks about projects with GL data, you may need both O2C and R2R tables

[CRITICAL: PURE PROJECT QUERY RULE — READ THIS FIRST]
If the question ONLY asks for project attributes such as: project names, project list, start dates, end dates, project status, sales org, profit center, person responsible, Sales AM, project type, project profile, how many projects, active/completed projects — then select ONLY "zvprj_overview". Do NOT add "zvsdinvdetail" or any other table.

The following question signals mean "zvprj_overview ONLY" (no zvsdinvdetail):
- "project names", "list of projects", "which projects", "all projects", "how many projects"
- "start date / end date of projects", "projects started after", "projects ending before"
- "who is the Sales AM / account manager / person responsible for a project"
- "sales org / profit center" in a project context
- "project status", "active projects", "completed projects"
- "project type", "customer projects", "capex projects", "opex projects"
- "projects by [person name]", "projects in [sales org]"

Do NOT add "zvsdinvdetail" for these project-metadata queries. Only add "zvsdinvdetail" when the question ALSO asks about invoices, revenue, billed amounts, invoice counts, or financial data.

For WBS queries (wbs elements, wbs descriptions, wbs by person/project): select "zvwbs_overview" and if the question needs project name/description also select "zvprj_overview".

[CRITICAL P2P TABLE RULES]
- For queries about "purchase order value", "PO amount", "PO value by supplier", "top suppliers by PO value", "total ordered value": the ONLY table with PO value columns (netordervalue, grossordervalue) is "zv_purch_order". ALWAYS include "zv_purch_order" for these questions.
- For queries about "payment made to vendor", "payment amount to vendor", "AP payments", "vendor payments", "payment to supplier", "what did we pay to vendor", "total payment to each vendor": use "zv_ap_payment". This is OUTGOING payments FROM the company TO suppliers/vendors — completely different from customer payments received. The table "zvsdinvdetail" is for CUSTOMER invoices, NOT vendor payments. NEVER use "zvsdinvdetail" or "zv_pay_coll_sum" for vendor payment queries.
- For queries about "purchase requisitions", "PRs": use "zvpurreqdet".

[CRITICAL O2C INVOICE TABLE RULES]
There are TWO customer invoice tables. Choosing the right one is essential:
- "zvsdinvdetail" (SD Invoice): The PRIMARY invoice table for revenue, invoice amounts, invoice counts, billing. USE THIS as the default when user asks about "invoices", "revenue", "billed amount", or "total invoices".
  IMPORTANT: "zvsdinvdetail" already contains these columns directly: "projectpersonresponsiblename", "projectapplicantname", "projectdescription", "projectdefinition", "projectcreatedon".
  Do NOT add "zvprj_overview" just to get person responsible or project description. For "revenue by person responsible", "invoiced amount by account manager", "top sellers by revenue", "invoiced by project": select ONLY "zvsdinvdetail" (no project join needed).
  Only add "zvprj_overview" when you ALSO need: startdate, enddate, userstatuscode, projectprofile, salesorg, profitcenter, personresponsiblename (unqualified, without "project" prefix).
- "zv_ar_invc_det" (AR Invoice): The finance/accounting view. ONLY use this when the question is specifically about outstanding/unpaid/overdue invoices, clearing/payment status, or accounts receivable.
  For "top customers by outstanding unpaid invoices", "open AR invoices", "uncleared invoices" → select ONLY "zv_ar_invc_det". Do NOT add "zvsdinvdetail".
When in doubt about which invoice table, always prefer "zvsdinvdetail".

[CRITICAL O2C LIFECYCLE PATTERN — OVERRIDE MINIMUM TABLE RULE]
If the question compares invoiced amounts AGAINST payments/collections, OR asks for "outstanding balance per project", OR asks for "revenue vs payments received per project", you MUST select the CORE 3 tables:
  - "zvsdinvdetail" (SD invoices — invoiced amounts; ALREADY contains projectdefinition, projectdescription)
  - "zv_ar_invc_det" (AR invoices — AR clearing link)
  - "zv_pay_coll_sum" (payment collections — actual cash received)
Do NOT add "zvprj_overview" unless the question ALSO needs: startdate, enddate, userstatuscode, projectprofile, salesorg — those are NOT on "zvsdinvdetail".
Selecting only "zvsdinvdetail" + "zvprj_overview" for such questions is WRONG — it cannot calculate payments collected.
Keywords that trigger this 3-table pattern: "compare invoiced vs collected", "outstanding balance per project", "payments collected per project", "total collected vs invoiced", "invoiced vs received".
IMPORTANT: "outstanding unpaid invoices by customer" or "open invoices" WITHOUT mentioning project comparison → use ONLY "zv_ar_invc_det" (do NOT trigger this lifecycle pattern).

[CONCRETE EXAMPLES — FOLLOW THESE EXACTLY]

Q: "Show total invoiced revenue by person responsible, ranked highest to lowest"
CORRECT: {{"selected_tables": ["zvsdinvdetail"], "reasoning": "projectpersonresponsiblename is a direct column on zvsdinvdetail — no join to zvprj_overview needed."}}
WRONG:   {{"selected_tables": ["zvsdinvdetail", "zvprj_overview"], "reasoning": "need zvprj_overview for person responsible"}} ← zvprj_overview has personresponsiblename (NO project prefix), NOT projectpersonresponsiblename

Q: "Show total purchase order value by supplier for POs created in 2024"
CORRECT: {{"selected_tables": ["zv_purch_order"], "reasoning": "PO value by supplier uses ONLY zv_purch_order. Date column: createdon. Amount: netordervalue or grossordervalue."}}
WRONG:   {{"selected_tables": ["zv_purch_order", "zv_ap_invc_det"]}} ← AP invoices are NOT purchase orders; do not add them

Q: "List all active projects with total invoiced amount"
CORRECT: {{"selected_tables": ["zvprj_overview", "zvsdinvdetail"], "reasoning": "Need zvprj_overview to filter active status (userstatuscode=E0010) and zvsdinvdetail for invoice totals."}}

Q: "What is the total outstanding unpaid invoice amount by customer?"
CORRECT: {{"selected_tables": ["zv_ar_invc_det"], "reasoning": "Outstanding unpaid invoices use zv_ar_invc_det with clearingdocument IS NULL filter."}}

Q: "Compare total invoiced vs collected payments per project" / "outstanding balance per project"
CORRECT: {{"selected_tables": ["zvsdinvdetail", "zv_ar_invc_det", "zv_pay_coll_sum"], "reasoning": "projectdefinition and projectdescription are already on zvsdinvdetail — no need for zvprj_overview. Need zv_ar_invc_det (linking) and zv_pay_coll_sum (payments collected)."}}
NOTE: Only add zvprj_overview to this lifecycle query if you also need projectprofile, startdate, enddate, userstatuscode — those do NOT exist on zvsdinvdetail.

Q: "Show total payment amount made to each vendor"
CORRECT: {{"selected_tables": ["zv_ap_payment"], "reasoning": "Vendor payments (outgoing) use zv_ap_payment — NOT zvsdinvdetail (customer invoices)."}}

Q: "For top 5 suppliers by PO value, show PO value, GR amount, MM invoice amount, and AP payment amount"
CORRECT: {{"selected_tables": ["zv_purch_order", "zv_goods_receipt", "zmm_invc_det", "zv_ap_payment"], "reasoning": "Full P2P lifecycle requires all 4 tables. These tables share supplier names (suppliername/vendorname) NOT FK keys — use CTE approach with separate aggregations per supplier, then LEFT JOIN by name. Do NOT add zv_ap_invc_det — the join is by name, not FK."}}
WRONG:   {{"selected_tables": ["zv_purch_order", "zmm_invc_det", "zv_ap_payment"]}} ← missing zv_goods_receipt for GR amounts

[RESPONSE FORMAT - JSON ONLY]
{{
    "selected_tables": ["table1", "table2"],
    "reasoning": "Brief explanation referencing exact column names and why each table is needed."
}}
"""

    try:
        response = requests.post(
            config.get_ollama_endpoint("generate"),
            json={
                "model": config.MAPPER_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0, "num_ctx": 32768, "num_predict": 512}
            },
            timeout=config.LLM_TIMEOUT
        )

        result = clean_llm_json(response.json().get("response", "{}"))
        selected_table_names = [t.lower() for t in result.get("selected_tables", [])]
        reasoning = result.get("reasoning", "")

        # Warn if LLM hallucinated unknown table names
        unknown = [t for t in selected_table_names if t not in full_schema]
        if unknown:
            logger.warning(f"[MAPPER] Unknown tables (not in DB schema), dropping: {unknown}")
            selected_table_names = [t for t in selected_table_names if t in full_schema]

        # 3. Infer domain(s) from selected tables
        domains = store.get_domains_for_tables(selected_table_names)
        # Use primary domain (first one) for backward compatibility in state
        primary_domain = domains[0] if domains else "O2C"

        logger.info(f"[MAPPER] Tables: {selected_table_names} | Domains: {domains}")
        if reasoning:
            logger.info(f"[MAPPER] Reasoning: {reasoning}")

        # 4. Build skill file list (reasoning) and knowledge file list (reference)
        # Skill files: short reasoning rules — loaded by Mapper (inline above) + Planner
        selected_skills = [f"skill.{d.lower()}.md" for d in domains]
        selected_skills.append("skill.common.md")
        # Knowledge files: full reference tables, column lists, examples — loaded by Planner + Coder
        selected_knowledge = [f"sap.{d.lower()}.md" for d in domains]
        selected_knowledge.append("sap.common.md")

        # Deduplicate both lists while preserving order
        def dedup(lst):
            seen = set()
            return [x for x in lst if not (x in seen or seen.add(x))]

        selected_skills = dedup(selected_skills)
        selected_knowledge = dedup(selected_knowledge)

        logger.info(f"[MAPPER] Skills to load: {selected_skills}")

        # 5. Prune schema to selected tables only
        pruned_schema = {t: full_schema[t] for t in selected_table_names if t in full_schema}

        # 6. Build enriched schema (tech names + business names + value examples)
        enriched_schema = store.get_enriched_schema(selected_table_names, full_schema)

        # 7. Filter relationships to only those between selected tables
        relevant_relationships = [
            rel for rel in all_relationships
            if rel["from_table"] in selected_table_names
            and rel["to_table"] in selected_table_names
        ]

        return {
            "domain": primary_domain,
            "selected_tables": selected_table_names,
            "selected_skills": selected_skills,
            "selected_knowledge": selected_knowledge,
            "schema_dict": pruned_schema,
            "enriched_schema_dict": enriched_schema,
            "relationships": relevant_relationships,
        }

    except Exception as e:
        logger.error(f"[MAPPER] Error: {str(e)}")
        # Fallback: return minimal state
        return {
            "domain": "O2C",
            "schema_dict": {},
            "enriched_schema_dict": {},
            "selected_skills": ["skill.o2c.md", "skill.common.md"],
            "selected_knowledge": ["sap.o2c.md", "sap.common.md"],
            "relationships": [],
            "selected_tables": [],
        }
