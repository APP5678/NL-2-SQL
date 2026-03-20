"""
Evaluation runner: runs all questions from evals/SQL_Evaluation_Set.xlsx through
the LangGraph pipeline, captures the generated SQL, and writes it to a 'run_1' column.
"""

import sys
import argparse
import time
import openpyxl
from dotenv import load_dotenv
from langgraph.graph import END, StateGraph
from typing import Literal

load_dotenv()

from agents.normalizer import normalizer_node
from agents.query_analyzer import query_analyzer_node
from agents.mapper import mapper_node
from agents.planner import planner_node
from agents.coder import coder_node
from agents.validator import validator_node
from agents.executor import executor_node

from config import config
from state import AgentState

EVAL_PATH = "evals/SQL_Evaluation_Set.xlsx"


def route_after_analyzer(state: AgentState) -> Literal["mapper", "end"]:
    if state.get("query_valid") is True:
        return "mapper"
    return "end"


def route_after_validator(state: AgentState) -> Literal["coder", "executor"]:
    retry_count = state.get("retry_count", 0)
    max_retries = config.MAX_RETRIES
    if state.get("validation_passed"):
        return "executor"
    if retry_count < max_retries:
        return "coder"
    return "executor"


def route_after_executor(state: AgentState) -> Literal["coder", "end"]:
    if state.get("success") is True:
        return "end"
    retry_count = state.get("retry_count", 0)
    max_retries = config.MAX_RETRIES
    if retry_count < max_retries:
        return "coder"
    return "end"


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("normalizer", normalizer_node)
    builder.add_node("query_analyzer", query_analyzer_node)
    builder.add_node("mapper", mapper_node)
    builder.add_node("planner", planner_node)
    builder.add_node("coder", coder_node)
    builder.add_node("validator", validator_node)
    builder.add_node("executor", executor_node)
    builder.set_entry_point("normalizer")
    builder.add_edge("normalizer", "query_analyzer")
    builder.add_conditional_edges("query_analyzer", route_after_analyzer, {"mapper": "mapper", "end": END})
    builder.add_edge("mapper", "planner")
    builder.add_edge("planner", "coder")
    builder.add_edge("coder", "validator")
    builder.add_conditional_edges("validator", route_after_validator, {"executor": "executor", "coder": "coder"})
    builder.add_conditional_edges("executor", route_after_executor, {"coder": "coder", "end": END})
    return builder


def run_question(app, question: str) -> dict:
    """Run a single question through the pipeline. Returns a result dict."""
    initial_state = {
        "question": question,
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
        final_state = app.invoke(initial_state, {"recursion_limit": 30})
        sql = final_state.get("sql", "")
        success = final_state.get("success", False)
        query_valid = final_state.get("query_valid", False)
        selected_tables = final_state.get("selected_tables", [])
        error = final_state.get("error_feedback", "")

        if not query_valid:
            return {"sql": f"REJECTED: {error}", "success": False, "tables": [], "status": "REJECTED"}
        elif success:
            return {"sql": sql, "success": True, "tables": selected_tables, "status": "OK"}
        else:
            return {"sql": sql or f"FAILED: {error}", "success": False, "tables": selected_tables, "status": "FAILED"}
    except Exception as e:
        return {"sql": f"ERROR: {e}", "success": False, "tables": [], "status": "ERROR"}


def main():
    parser = argparse.ArgumentParser(description="Run eval set through the NL-to-SQL pipeline.")
    parser.add_argument("--run-name", default="run_1", help="Column name to write results to (e.g. run_2)")
    parser.add_argument("--start", type=int, default=1, help="1-based question index to start from (default: 1)")
    parser.add_argument("--end", type=int, default=None, help="1-based question index to end at (inclusive, default: all)")
    args = parser.parse_args()

    run_name = args.run_name
    sql_col_name = run_name
    tables_col_name = f"{run_name}_tables"
    status_col_name = f"{run_name}_status"

    print("Building graph...")
    app = build_graph().compile()

    print(f"Loading eval set from {EVAL_PATH}...")
    wb = openpyxl.load_workbook(EVAL_PATH)
    ws = wb.active

    headers = [cell.value for cell in ws[1]]
    print(f"Headers found: {headers}")
    print(f"Writing results to columns: {sql_col_name}, {tables_col_name}, {status_col_name}")

    # Ensure run-specific columns exist
    run1_col = None
    tables_col = None
    status_col = None

    for idx, h in enumerate(headers, 1):
        if h == sql_col_name:
            run1_col = idx
        if h == tables_col_name:
            tables_col = idx
        if h == status_col_name:
            status_col = idx

    if run1_col is None:
        run1_col = len(headers) + 1
        ws.cell(row=1, column=run1_col, value=sql_col_name)
        headers.append(sql_col_name)

    if tables_col is None:
        tables_col = len(headers) + 1
        ws.cell(row=1, column=tables_col, value=tables_col_name)
        headers.append(tables_col_name)

    if status_col is None:
        status_col = len(headers) + 1
        ws.cell(row=1, column=status_col, value=status_col_name)
        headers.append(status_col_name)

    # Collect all questions (skip header row)
    all_questions = []
    for row in ws.iter_rows(min_row=2, values_only=False):
        q_cell = row[0]  # Column A = Natural User Question
        if q_cell.value:
            all_questions.append((q_cell.row, q_cell.value))

    # Apply --start / --end slice (1-based, inclusive)
    start_idx = args.start - 1
    end_idx = args.end if args.end is not None else len(all_questions)
    questions = all_questions[start_idx:end_idx]

    total = len(questions)
    print(f"Running {total} questions (#{args.start}–#{start_idx + total}) through the pipeline...\n")

    results_log = []

    for i, (row_num, question) in enumerate(questions, 1):
        print(f"[{i:02d}/{total}] {question[:70]}...")
        t0 = time.time()
        result = run_question(app, question)
        elapsed = time.time() - t0

        sql = result["sql"]
        tables = ", ".join(result["tables"]) if result["tables"] else ""
        status = result["status"]

        # Write back to Excel
        ws.cell(row=row_num, column=run1_col, value=sql)
        ws.cell(row=row_num, column=tables_col, value=tables)
        ws.cell(row=row_num, column=status_col, value=status)

        results_log.append({
            "row": row_num,
            "question": question,
            "sql": sql,
            "tables": tables,
            "status": status,
            "elapsed": elapsed
        })

        status_emoji = "✓" if status == "OK" else "✗"
        print(f"       {status_emoji} [{status}] tables={tables} ({elapsed:.1f}s)")
        print(f"         SQL: {sql[:100]}...")

        # Save after every question (protect against crash)
        wb.save(EVAL_PATH)

    # Summary
    ok_count = sum(1 for r in results_log if r["status"] == "OK")
    failed_count = sum(1 for r in results_log if r["status"] == "FAILED")
    rejected_count = sum(1 for r in results_log if r["status"] == "REJECTED")
    error_count = sum(1 for r in results_log if r["status"] == "ERROR")

    print(f"\n{'='*60}")
    print(f"EVAL RUN COMPLETE")
    print(f"  Total:    {total}")
    print(f"  OK:       {ok_count}")
    print(f"  Failed:   {failed_count}")
    print(f"  Rejected: {rejected_count}")
    print(f"  Errors:   {error_count}")
    print(f"  Excel saved: {EVAL_PATH}")
    print(f"{'='*60}")

    wb.save(EVAL_PATH)


if __name__ == "__main__":
    main()
