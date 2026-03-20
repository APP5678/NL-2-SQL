"""Quick test of Q04 and Q05 to validate lifecycle and AR table fixes."""
import json
from decimal import Decimal
from sqlalchemy import create_engine, text
from config import config

# Build the app
import sys
sys.path.insert(0, ".")
from eval_10_new import build_graph
app = build_graph().compile()

engine = create_engine(config.get_db_url())

TESTS = [
    {
        "id": "Q04",
        "label": "4-table O2C lifecycle — compare invoiced vs collected per project",
        "question": "For each project, compare total SD invoiced amount against total payments collected and show the outstanding balance",
        "gold_sql": """
SELECT inv."projectdefinition", p."projectdescription",
    SUM(inv."totalinvoiceamountdc") AS total_invoiced,
    COALESCE(SUM(pc."receivedamtbank_dc"), 0) AS total_collected,
    SUM(inv."totalinvoiceamountdc") - COALESCE(SUM(pc."receivedamtbank_dc"), 0) AS outstanding
FROM "1WAVDY30JV"."zvsdinvdetail" inv
JOIN "1WAVDY30JV"."zvprj_overview" p ON inv."projectdefinition" = p."projectdefinition"
LEFT JOIN "1WAVDY30JV"."zv_ar_invc_det" ar ON inv."invoicenumber" = ar."invoicenumber"
LEFT JOIN "1WAVDY30JV"."zv_pay_coll_sum" pc ON ar."accountinginvoicenumber" = pc."refdocument"
GROUP BY inv."projectdefinition", p."projectdescription"
ORDER BY outstanding DESC
""",
        "checks": [
            lambda sql, tables: "zv_ar_invc_det" in tables,
            lambda sql, tables: "zv_pay_coll_sum" in tables,
            lambda sql, tables: "receivedamtbank_dc" in sql.lower(),
        ],
        "check_labels": [
            "Includes zv_ar_invc_det",
            "Includes zv_pay_coll_sum",
            "Uses receivedamtbank_dc (not on wrong table)",
        ],
    },
    {
        "id": "Q05",
        "label": "AR open invoices — outstanding unpaid by customer",
        "question": "Who are the top 10 customers with the highest total outstanding unpaid invoice amount?",
        "gold_sql": """
SELECT "customername",
    COUNT(*) AS open_invoice_count,
    SUM("amountincompanycodecurrency") AS outstanding_amount
FROM "1WAVDY30JV"."zv_ar_invc_det"
WHERE "clearingdocument" IS NULL
GROUP BY "customername"
ORDER BY outstanding_amount DESC
LIMIT 10
""",
        "checks": [
            lambda sql, tables: "zv_ar_invc_det" in tables,
            lambda sql, tables: "clearingdocument" in sql.lower() or "clearing" in sql.lower(),
        ],
        "check_labels": [
            "Uses zv_ar_invc_det",
            "Has clearingdocument IS NULL filter for unpaid",
        ],
    },
]


def run_gold(gold_sql: str):
    with engine.connect() as conn:
        result = conn.execute(text(gold_sql))
        rows = result.fetchmany(3)
        cols = list(result.keys())
        total = result.rowcount if result.rowcount >= 0 else len(rows)
    return cols, rows, total


def run_pipeline(question: str):
    initial_state = {
        "question": question,
        "domain": "",
        "selected_skills": [],
        "selected_knowledge": [],
        "selected_tables": [],
        "normalized_question": "",
        "query_valid": False,
        "domain_hint": "",
        "plan": {},
        "schema_dict": {},
        "relationships": [],
        "enriched_schema_dict": {},
        "sql": "",
        "success": False,
        "results": None,
        "error": "",
        "error_feedback": "",
        "validation_passed": False,
        "validation_error": "",
        "retry_count": 0,
    }
    result = app.invoke(initial_state)
    return result


for t in TESTS:
    print("=" * 70)
    print(f"{t['id']}: {t['label']}")
    print(f"NL: {t['question']}")
    print("-" * 50)

    # Run gold SQL
    try:
        cols, rows, _ = run_gold(t["gold_sql"])
        print(f"GOLD SQL  → OK  | {len(rows)}+ rows | cols: {cols}")
        if rows:
            print(f"           {dict(zip(cols, rows[0]))}")
    except Exception as e:
        print(f"GOLD SQL  → ERROR: {e}")

    print("-" * 50)
    # Run pipeline
    try:
        result = run_pipeline(t["question"])
        tables = result.get("selected_tables", [])
        sql = result.get("sql", "")
        success = result.get("success", False)
        error = result.get("error", "") or result.get("error_feedback", "")

        status = "OK" if success else "FAILED"
        print(f"PIPELINE  → {status} | tables: {', '.join(tables)}")
        if sql:
            print(f"GEN SQL:  {sql[:200]}...")
        if not success and error:
            print(f"ERROR:    {error[:200]}")

        print("CHECKS:")
        for fn, label in zip(t["checks"], t["check_labels"]):
            passed = fn(sql, tables)
            mark = "✓" if passed else "✗"
            print(f"  {mark} {label}")

    except Exception as e:
        print(f"PIPELINE  → EXCEPTION: {e}")

print("\nDone.")
