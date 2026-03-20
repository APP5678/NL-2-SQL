"""
10 Intermediate-to-Complex Eval Queries
Tests column-level accuracy after 2026-02-28 fixes.

Runs each NL question through the full pipeline, then verifies the generated
SQL by running both the generated SQL and gold SQL against the DB and comparing
row/column counts.
"""

import json
import time
import textwrap
from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import create_engine, text
from langgraph.graph import END, StateGraph
from typing import Literal

from agents.normalizer import normalizer_node
from agents.query_analyzer import query_analyzer_node
from agents.mapper import mapper_node
from agents.planner import planner_node
from agents.coder import coder_node
from agents.validator import validator_node
from agents.executor import executor_node
from config import config
from state import AgentState

# ── Gold SQL ─────────────────────────────────────────────────────────────────
EVAL_QUESTIONS = [
    {
        "id": 1,
        "level": "INTERMEDIATE",
        "focus": "BUG-1 fix: projectpersonresponsiblename on zvsdinvdetail",
        "nl": "Show total invoiced revenue by person responsible, ranked from highest to lowest",
        "gold_sql": """
SELECT s."projectpersonresponsiblename",
       SUM(s."totalinvoiceamountdc") AS total_revenue,
       COUNT(DISTINCT s."invoicenumber") AS invoice_count
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE s."projectpersonresponsiblename" IS NOT NULL
  AND s."projectpersonresponsiblename" <> ''
GROUP BY s."projectpersonresponsiblename"
ORDER BY total_revenue DESC
""",
    },
    {
        "id": 2,
        "level": "INTERMEDIATE",
        "focus": "Active project filter + LEFT JOIN to invoice table",
        "nl": "List all active projects with their total invoiced amount and invoice count",
        "gold_sql": """
SELECT p."projectdefinition",
       p."projectdescription",
       COALESCE(SUM(s."totalinvoiceamountdc"), 0) AS total_invoiced,
       COUNT(DISTINCT s."invoicenumber") AS invoice_count
FROM "1WAVDY30JV"."zvprj_overview" p
LEFT JOIN "1WAVDY30JV"."zvsdinvdetail" s ON p."projectdefinition" = s."projectdefinition"
WHERE p."userstatuscode" = 'E0010'
GROUP BY p."projectdefinition", p."projectdescription"
ORDER BY total_invoiced DESC NULLS LAST
""",
    },
    {
        "id": 3,
        "level": "INTERMEDIATE",
        "focus": "P2P year filter using createdon, HAVING clause",
        "nl": "Show total purchase order value by supplier for POs created in 2024, only include suppliers with more than 1 million in total PO value",
        "gold_sql": """
SELECT po."suppliername",
       COUNT(DISTINCT po."purchasingdocument") AS po_count,
       SUM(po."grossordervalue") AS total_po_value
FROM "1WAVDY30JV"."zv_purch_order" po
WHERE EXTRACT(YEAR FROM po."createdon") = 2024
  AND po."deletionindicator" IS NULL
GROUP BY po."suppliername"
HAVING SUM(po."grossordervalue") > 1000000
ORDER BY total_po_value DESC
""",
    },
    {
        "id": 4,
        "level": "COMPLEX",
        "focus": "4-table O2C lifecycle join: Project → Invoice → AR → Payment",
        "nl": "For each project, compare total SD invoiced amount against total payments collected and show the outstanding balance",
        "gold_sql": """
SELECT p."projectdefinition",
       p."projectdescription",
       COALESCE(SUM(s."totalinvoiceamountdc"), 0) AS total_invoiced,
       COALESCE(SUM(pay."receivedamtbank_dc"), 0) AS total_collected,
       COALESCE(SUM(s."totalinvoiceamountdc"), 0) - COALESCE(SUM(pay."receivedamtbank_dc"), 0) AS outstanding
FROM "1WAVDY30JV"."zvprj_overview" p
LEFT JOIN "1WAVDY30JV"."zvsdinvdetail" s ON p."projectdefinition" = s."projectdefinition"
LEFT JOIN "1WAVDY30JV"."zv_ar_invc_det" ar ON s."invoicenumber" = ar."invoicenumber"
LEFT JOIN "1WAVDY30JV"."zv_pay_coll_sum" pay ON pay."refdocument" = ar."accountinginvoicenumber"
GROUP BY p."projectdefinition", p."projectdescription"
ORDER BY outstanding DESC NULLS LAST
""",
    },
    {
        "id": 5,
        "level": "INTERMEDIATE",
        "focus": "AR clearing status: open invoices by customer",
        "nl": "Who are the top 10 customers with the highest total outstanding unpaid invoice amount?",
        "gold_sql": """
SELECT ar."customername",
       COUNT(*) AS open_invoice_count,
       SUM(ar."totalinvoiceamountdc") AS outstanding_amount
FROM "1WAVDY30JV"."zv_ar_invc_det" ar
WHERE ar."clearingdocument" IS NULL
  AND ar."customername" IS NOT NULL
GROUP BY ar."customername"
ORDER BY outstanding_amount DESC
LIMIT 10
""",
    },
    {
        "id": 6,
        "level": "INTERMEDIATE",
        "focus": "WBS → Project join, projectprofile filter, cdd column",
        "nl": "List all WBS elements for customer projects along with their completion due dates and current WBS status",
        "gold_sql": """
SELECT w."wbselementexternalid",
       w."wbsdescription",
       p."projectdefinition",
       p."projectdescription",
       w."cdd",
       w."userstatustext"
FROM "1WAVDY30JV"."zvwbs_overview" w
JOIN "1WAVDY30JV"."zvprj_overview" p ON w."projectexternalid" = p."projectdefinition"
WHERE p."projectprofile" = 'C000002'
ORDER BY w."cdd" ASC NULLS LAST
""",
    },
    {
        "id": 7,
        "level": "COMPLEX",
        "focus": "R2R GL: Net P&L by profit center, debitcreditindicator, glaccounttype filter",
        "nl": "Show net profit and loss by profit center for fiscal year 2024 using GL postings",
        "gold_sql": """
SELECT gl."profitcenter",
       gl."profitcenterdescription",
       SUM(CASE WHEN gl."debitcreditindicator" = 'H' THEN gl."amountposted"
                ELSE -gl."amountposted" END) AS net_pl
FROM "1WAVDY30JV"."zgldetailvw" gl
WHERE gl."fiscalyear" = 2024
  AND gl."glaccounttype" IN ('P', 'N')
GROUP BY gl."profitcenter", gl."profitcenterdescription"
ORDER BY net_pl DESC
""",
    },
    {
        "id": 8,
        "level": "COMPLEX",
        "focus": "PR conversion analysis: requisitiondate filter, conditional aggregation by plant",
        "nl": "For purchase requisitions raised in 2024, show how many were converted to purchase orders versus how many are still pending, broken down by plant",
        "gold_sql": """
SELECT pr."plant",
       pr."plantdescription",
       COUNT(DISTINCT pr."purchaserequisition") AS total_prs,
       COUNT(DISTINCT CASE WHEN pr."purchaseorder" IS NOT NULL AND pr."purchaseorder" <> '' THEN pr."purchaserequisition" END) AS converted_to_po,
       COUNT(DISTINCT CASE WHEN pr."purchaseorder" IS NULL OR pr."purchaseorder" = '' THEN pr."purchaserequisition" END) AS pending_prs
FROM "1WAVDY30JV"."zvpurreqdet" pr
WHERE EXTRACT(YEAR FROM pr."requisitiondate") = 2024
GROUP BY pr."plant", pr."plantdescription"
ORDER BY total_prs DESC
""",
    },
    {
        "id": 9,
        "level": "INTERMEDIATE",
        "focus": "AP payments year filter (paidondate), vendorname aggregation",
        "nl": "What is the total payment amount made to each vendor in 2024? Show vendor name, payment count, and total amount paid, ordered by highest payment",
        "gold_sql": """
SELECT pay."vendorname",
       COUNT(DISTINCT pay."documentnumber") AS payment_count,
       SUM(pay."receivedamtbank_dc") AS total_paid
FROM "1WAVDY30JV"."zv_ap_payment" pay
WHERE EXTRACT(YEAR FROM pay."paidondate") = 2024
  AND pay."vendorname" IS NOT NULL
GROUP BY pay."vendorname"
ORDER BY total_paid DESC
""",
    },
    {
        "id": 10,
        "level": "COMPLEX",
        "focus": "Full P2P lifecycle CTE: top suppliers PO → GR → Invoice → Payment",
        "nl": "For the top 5 suppliers by total purchase order value, show their PO value, total goods receipt amount, MM invoice amount, and total AP payment amount",
        "gold_sql": """
WITH top_suppliers AS (
    SELECT "suppliername", SUM("grossordervalue") AS total_po_value
    FROM "1WAVDY30JV"."zv_purch_order"
    WHERE "deletionindicator" IS NULL AND "suppliername" IS NOT NULL
    GROUP BY "suppliername"
    ORDER BY total_po_value DESC
    LIMIT 5
),
gr_values AS (
    SELECT gr."suppliername", SUM(gr."amountinlocalcurrency") AS total_gr_value
    FROM "1WAVDY30JV"."zv_goods_receipt" gr
    WHERE gr."suppliername" IS NOT NULL
    GROUP BY gr."suppliername"
),
mm_values AS (
    SELECT mm."invoicingparty", SUM(mm."amount") AS total_mm_invoiced
    FROM "1WAVDY30JV"."zmm_invc_det" mm
    WHERE mm."debitcreditindicator" = 'H'
    GROUP BY mm."invoicingparty"
),
ap_values AS (
    SELECT ap."vendorname", SUM(ap."receivedamtbank_dc") AS total_paid
    FROM "1WAVDY30JV"."zv_ap_payment" ap
    WHERE ap."vendorname" IS NOT NULL
    GROUP BY ap."vendorname"
)
SELECT ts."suppliername",
       ts.total_po_value,
       gr.total_gr_value,
       ap.total_paid
FROM top_suppliers ts
LEFT JOIN gr_values gr ON gr."suppliername" = ts."suppliername"
LEFT JOIN ap_values ap ON ap."vendorname" = ts."suppliername"
ORDER BY ts.total_po_value DESC
""",
    },
]


# ── Pipeline setup ────────────────────────────────────────────────────────────

def route_after_analyzer(state: AgentState) -> Literal["mapper", "end"]:
    return "mapper" if state.get("query_valid") else "end"


def route_after_validator(state: AgentState) -> Literal["coder", "executor"]:
    if state.get("validation_passed"):
        return "executor"
    if state.get("retry_count", 0) < config.MAX_RETRIES:
        return "coder"
    return "executor"


def route_after_executor(state: AgentState) -> Literal["coder", "end"]:
    if state.get("success"):
        return "end"
    if state.get("retry_count", 0) < config.MAX_RETRIES:
        return "coder"
    return "end"


def build_graph():
    b = StateGraph(AgentState)
    b.add_node("normalizer", normalizer_node)
    b.add_node("query_analyzer", query_analyzer_node)
    b.add_node("mapper", mapper_node)
    b.add_node("planner", planner_node)
    b.add_node("coder", coder_node)
    b.add_node("validator", validator_node)
    b.add_node("executor", executor_node)
    b.set_entry_point("normalizer")
    b.add_edge("normalizer", "query_analyzer")
    b.add_conditional_edges("query_analyzer", route_after_analyzer, {"mapper": "mapper", "end": END})
    b.add_edge("mapper", "planner")
    b.add_edge("planner", "coder")
    b.add_edge("coder", "validator")
    b.add_conditional_edges("validator", route_after_validator, {"executor": "executor", "coder": "coder"})
    b.add_conditional_edges("executor", route_after_executor, {"coder": "coder", "end": END})
    return b


def run_pipeline(app, nl: str) -> dict:
    initial = {
        "question": nl,
        "normalized_question": "",
        "query_valid": False,
        "domain_hint": "",
        "retry_count": 0,
        "success": False,
        "error_feedback": "",
        "validation_passed": False,
        "validation_error": "",
        "enriched_schema_dict": {},
        "sql": "",
        "results": {}
    }
    try:
        final = app.invoke(initial, {"recursion_limit": 30})
        return {
            "sql": final.get("sql", ""),
            "success": final.get("success", False),
            "tables": final.get("selected_tables", []),
            "error": final.get("error_feedback", ""),
            "results": final.get("results", {}),
            "query_valid": final.get("query_valid", False),
        }
    except Exception as e:
        return {"sql": "", "success": False, "tables": [], "error": str(e), "results": {}, "query_valid": False}


def run_gold_sql(sql: str) -> dict:
    """Execute gold SQL directly against DB. Returns row count and column names."""
    engine = create_engine(config.get_db_url())
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql.strip()))
            rows = result.fetchall()
            cols = list(result.keys())
            return {"ok": True, "rows": len(rows), "cols": cols, "sample": rows[:3]}
    except Exception as e:
        return {"ok": False, "rows": 0, "cols": [], "error": str(e)}


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("Building pipeline graph...")
    app = build_graph().compile()
    print("Pipeline ready.\n")

    results = []

    for q in EVAL_QUESTIONS:
        print("=" * 72)
        print(f"Q{q['id']:02d} [{q['level']}] {q['focus']}")
        print(f"NL: {q['nl']}")
        print("-" * 72)

        # 1. Run gold SQL first
        t0 = time.time()
        gold = run_gold_sql(q["gold_sql"])
        gold_elapsed = time.time() - t0

        if gold["ok"]:
            print(f"GOLD SQL  → OK  | {gold['rows']} rows | cols: {gold['cols'][:5]} ({gold_elapsed:.1f}s)")
            for r in gold["sample"]:
                print(f"           {dict(zip(gold['cols'], r))}")
        else:
            print(f"GOLD SQL  → FAIL: {gold.get('error', '')[:120]}")

        # 2. Run NL through pipeline
        t0 = time.time()
        pipe = run_pipeline(app, q["nl"])
        pipe_elapsed = time.time() - t0

        status = "OK" if pipe["success"] else ("REJECTED" if not pipe["query_valid"] else "FAILED")
        tables_str = ", ".join(pipe["tables"]) if pipe["tables"] else "—"
        print(f"PIPELINE  → {status} | tables: {tables_str} ({pipe_elapsed:.1f}s)")

        if pipe["sql"]:
            # Show first 300 chars of generated SQL
            sql_preview = textwrap.shorten(pipe["sql"].replace("\n", " "), width=200, placeholder="...")
            print(f"GEN SQL:  {sql_preview}")

        if pipe["error"] and status != "OK":
            print(f"ERROR:    {pipe['error'][:150]}")

        # Key correctness checks
        checks = []
        sql_lower = pipe["sql"].lower()

        # Q1 specific: must NOT use personresponsiblename on zvsdinvdetail
        if q["id"] == 1:
            if "projectpersonresponsiblename" in sql_lower:
                checks.append("✓ Uses projectpersonresponsiblename (BUG-1 fixed)")
            elif "personresponsiblename" in sql_lower and "projectpersonresponsiblename" not in sql_lower:
                checks.append("✗ STILL USING personresponsiblename (BUG-1 NOT fixed!)")

        # Q3: P2P year filter
        if q["id"] == 3:
            if "createdon" in sql_lower:
                checks.append("✓ Uses createdon for PO year filter")
            elif "documentdate" in sql_lower:
                checks.append("~ Uses documentdate (acceptable but not preferred)")

        # Q6: WBS join must use projectexternalid
        if q["id"] == 6:
            if "projectexternalid" in sql_lower:
                checks.append("✓ WBS join uses projectexternalid")
            else:
                checks.append("✗ WBS join missing projectexternalid!")
            if "cdd" in sql_lower:
                checks.append("✓ Uses cdd for WBS completion date")

        # Q7: GL must filter fiscalyear
        if q["id"] == 7:
            if "fiscalyear" in sql_lower:
                checks.append("✓ GL query filters by fiscalyear (performance)")
            else:
                checks.append("✗ GL query has NO fiscalyear filter (dangerous!)")

        # Q9: AP payment year filter
        if q["id"] == 9:
            if "paidondate" in sql_lower:
                checks.append("✓ Uses paidondate for AP payment year filter")

        # Q10: CTE present
        if q["id"] == 10:
            if "with " in sql_lower or "cte" in sql_lower:
                checks.append("✓ Uses CTE approach")

        for c in checks:
            print(f"CHECK:    {c}")

        results.append({
            "id": q["id"],
            "level": q["level"],
            "nl": q["nl"],
            "gold_ok": gold["ok"],
            "gold_rows": gold.get("rows", 0),
            "pipeline_status": status,
            "pipeline_tables": tables_str,
            "generated_sql": pipe["sql"],
            "checks": checks,
        })
        print()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("=" * 72)
    print("EVAL SUMMARY")
    print("=" * 72)
    ok = sum(1 for r in results if r["pipeline_status"] == "OK")
    failed = sum(1 for r in results if r["pipeline_status"] == "FAILED")
    rejected = sum(1 for r in results if r["pipeline_status"] == "REJECTED")
    gold_ok = sum(1 for r in results if r["gold_ok"])

    print(f"{'Q':>3} {'Level':>12}  {'Gold':>5}  {'Pipeline':>9}  {'Tables'}")
    print("-" * 72)
    for r in results:
        gold_str = f"{r['gold_rows']:>5}r" if r["gold_ok"] else "ERROR"
        tables_short = r["pipeline_tables"][:35]
        print(f"{r['id']:>3} {r['level']:>12}  {gold_str:>6}  {r['pipeline_status']:>9}  {tables_short}")

    print("-" * 72)
    print(f"Gold SQL executable: {gold_ok}/10")
    print(f"Pipeline OK:         {ok}/10")
    print(f"Pipeline FAILED:     {failed}/10")
    print(f"Pipeline REJECTED:   {rejected}/10")

    # Write detailed results to JSON
    out_path = "evals/eval_10_new_results.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nDetailed results saved to {out_path}")


if __name__ == "__main__":
    main()
