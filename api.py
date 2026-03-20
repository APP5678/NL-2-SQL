import logging
import math
import json
from decimal import Decimal
from datetime import date, datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
import uvicorn

# Import from main.py
try:
    from main import build_graph, format_results_for_display
    _compiled_app = build_graph().compile()
except ImportError as e:
    print(f"Error importing from main.py: {e}")
    raise

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("NL2SQL_API")


# ── CUSTOM JSON ENCODER ───────────────────────────────────────────
class SafeJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        try:
            return super().default(obj)
        except TypeError:
            return str(obj)

    def iterencode(self, o, _one_shot=False):
        o = self._clean(o)
        return super().iterencode(o, _one_shot)

    def _clean(self, obj):
        if isinstance(obj, float):
            if math.isnan(obj) or math.isinf(obj):
                return None
            return obj
        if isinstance(obj, Decimal):
            v = float(obj)
            return None if (math.isnan(v) or math.isinf(v)) else v
        if isinstance(obj, dict):
            return {k: self._clean(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._clean(i) for i in obj]
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return obj


def safe_json_response(data: dict) -> Response:
    """Return a Response using SafeJSONEncoder instead of FastAPI's default."""
    content = json.dumps(data, cls=SafeJSONEncoder, ensure_ascii=False)
    return Response(content=content, media_type="application/json")


# ── FASTAPI APP ───────────────────────────────────────────────────
app = FastAPI(
    title="SAP NL2SQL Agent API",
    description="Backend API for the Multi-Agent SQL Generation Dashboard",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    prompt: str


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "NL2SQL Agent Swarm"}


@app.get("/metadata")
async def get_metadata():
    """
    Returns schema grouped by domain for the Schema Viewer tabs.
    O2C = Order to Cash, P2P = Procure to Pay, R2R = Record to Report
    """
    return {
        "O2C": [
            {
                "table": "zv_ar_invc_det",
                "domain": "O2C",
                "description": "Accounts Receivable (AR) Invoice details, including clearing status and due dates."
            },
            {
                "table": "zv_contract",
                "domain": "O2C",
                "description": "Master data for project contracts, linking customers to specific service agreements."
            },
            {
                "table": "zvquotationdet",
                "domain": "O2C",
                "description": "Sales quotation details, including line items, amounts, and user status codes."
            },
            {
                "table": "zvsdinvdetail",
                "domain": "O2C",
                "description": "Sales and Distribution invoice headers used for revenue aggregation."
            },
            {
                "table": "zvprj_overview",
                "domain": "O2C",
                "description": "Project overview including status, responsible person, and profit center."
            },
            {
                "table": "zvwbs_overview",
                "domain": "O2C",
                "description": "Work Breakdown Structure overview for project management."
            }
        ],
        "P2P": [
            {
                "table": "zv_ap_invoice",
                "domain": "P2P",
                "description": "Accounts Payable invoice details including vendor and payment terms."
            },
            {
                "table": "zv_purchase_order",
                "domain": "P2P",
                "description": "Purchase order headers and line items for procurement tracking."
            },
            {
                "table": "zv_vendor_master",
                "domain": "P2P",
                "description": "Vendor master data including payment terms and contact details."
            },
            {
                "table": "zv_goods_receipt",
                "domain": "P2P",
                "description": "Goods receipt records linked to purchase orders."
            }
        ],
        "R2R": [
            {
                "table": "zv_gl_accounts",
                "domain": "R2R",
                "description": "General Ledger account balances and transaction details."
            },
            {
                "table": "zv_trial_balance",
                "domain": "R2R",
                "description": "Trial balance report with debit and credit totals per account."
            },
            {
                "table": "zv_journal_entries",
                "domain": "R2R",
                "description": "Journal entry records for period-end closing activities."
            },
            {
                "table": "zv_cost_center",
                "domain": "R2R",
                "description": "Cost center master data and budget allocations."
            }
        ]
    }


@app.post("/query")
async def process_query(request: QueryRequest):
    """
    Receives prompt, runs LangGraph pipeline, and returns
    SQL and results for the React frontend.
    """
    if not request.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    logger.info(f"Received query: {request.prompt}")

    try:
        initial_state = {
            "question": request.prompt,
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

        final_state = _compiled_app.invoke(initial_state, {"recursion_limit": 30})

        # ── Query rejected by analyzer ────────────────────────────
        if not final_state.get("query_valid"):
            return safe_json_response({
                "status": "success",
                "answer": final_state.get("error_feedback", "Please rephrase your question."),
                "sql": "",
                "columns": [],
                "results": [],
                "row_count": 0
            })

        # ── Successful execution ──────────────────────────────────
        if final_state.get("success"):
            raw_results = final_state.get("results", {})

            if isinstance(raw_results, dict):
                columns  = raw_results.get("columns", [])
                rows     = raw_results.get("rows", [])
                is_empty = raw_results.get("empty", False)
            else:
                columns  = []
                rows     = raw_results if isinstance(raw_results, list) else []
                is_empty = len(rows) == 0

            answer = "Query executed successfully."
            if is_empty:
                answer = "Query executed successfully. No matching records found in the database."

            return safe_json_response({
                "status": "success",
                "answer": answer,
                "sql": final_state.get("sql", ""),
                "columns": columns,
                "results": rows,
                "row_count": len(rows)
            })

        # ── Failed after retries ──────────────────────────────────
        return safe_json_response({
            "status": "error",
            "answer": f"Failed to resolve query. {final_state.get('error_feedback', '')}",
            "sql": final_state.get("sql", ""),
            "columns": [],
            "results": [],
            "row_count": 0
        })

    except Exception as e:
        logger.error(f"Pipeline error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing the agent swarm: {str(e)}"
        )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)