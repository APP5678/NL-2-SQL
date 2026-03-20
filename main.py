import os
import sys
from typing import Literal
import requests
from dotenv import load_dotenv
from langgraph.graph import END, StateGraph
from sqlalchemy import create_engine, text

# Agent Imports
from agents.normalizer import normalizer_node
from agents.query_analyzer import query_analyzer_node
from agents.mapper import mapper_node
from agents.planner import planner_node
from agents.coder import coder_node
from agents.validator import validator_node
from agents.executor import executor_node, format_results_for_display

from config import config
from logger import logger
from state import AgentState

# Load environment variables from .env
load_dotenv()

def check_db_connection() -> tuple[bool, str]:
    """Verify the database is reachable before starting the workflow."""
    try:
        engine = create_engine(config.get_db_url())
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, f"{config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME} (schema: {config.DB_SCHEMA})"
    except Exception as e:
        return False, str(e).split('\n')[0]


def check_llm_connection() -> tuple[bool, str]:
    """Verify Ollama is reachable before starting the workflow."""
    try:
        response = requests.get(config.OLLAMA_BASE_URL, timeout=5)
        response.raise_for_status()
        return True, f"{config.OLLAMA_BASE_URL} (model: {config.LLM_MODEL})"
    except Exception as e:
        return False, str(e).split('\n')[0]


def print_startup_status() -> bool:
    """
    Checks DB and LLM connectivity, prints a status banner.
    Returns True if all connections are healthy, False otherwise.
    """
    db_ok, db_info = check_db_connection()
    llm_ok, llm_info = check_llm_connection()

    db_status  = "OK  " if db_ok  else "FAIL"
    llm_status = "OK  " if llm_ok else "FAIL"

    print(f"  Database  [{db_status}]  {db_info}")
    print(f"  LLM       [{llm_status}]  {llm_info}")

    return db_ok and llm_ok


def route_after_analyzer(state: AgentState) -> Literal["mapper", "end"]:
    """
    After query analysis: proceed to mapper if valid, short-circuit to END if not.
    """
    if state.get("query_valid") is True:
        return "mapper"
    logger.info("[ROUTER] Query rejected by analyzer. Routing to END.")
    return "end"


def route_after_validator(state: AgentState) -> Literal["coder", "executor"]:
    """
    After validation: pass to executor if valid, loop back to coder if not.
    """
    retry_count = state.get("retry_count", 0)
    max_retries = config.MAX_RETRIES

    if state.get("validation_passed"):
        return "executor"

    if retry_count < max_retries:
        logger.warning(
            f"[ROUTER] Validation failed. Routing back to CODER "
            f"(Retry {retry_count}/{max_retries}): {state.get('validation_error', '')}"
        )
        return "coder"

    logger.error("[ROUTER] Max retries reached after validation failure. Routing to END via executor.")
    # Route to executor which will fail cleanly with the error_feedback
    return "executor"


def route_after_executor(state: AgentState) -> Literal["coder", "end"]:
    """
    After execution: end on success, loop back to coder on failure.
    """
    if state.get("success") is True:
        logger.info("[ROUTER] Execution successful. Routing to END.")
        return "end"

    retry_count = state.get("retry_count", 0)
    max_retries = config.MAX_RETRIES

    if retry_count < max_retries:
        logger.warning(
            f"[ROUTER] Execution failed. Routing back to CODER "
            f"(Retry {retry_count}/{max_retries})"
        )
        return "coder"

    logger.error("[ROUTER] Max retries reached. Routing to END.")
    return "end"

def build_graph() -> StateGraph:
    """Initializes the LangGraph with Nodes, Edges, and Conditional Logic."""
    builder = StateGraph(AgentState)

    # 1. Add Nodes
    builder.add_node("normalizer", normalizer_node)
    builder.add_node("query_analyzer", query_analyzer_node)
    builder.add_node("mapper", mapper_node)
    builder.add_node("planner", planner_node)
    builder.add_node("coder", coder_node)
    builder.add_node("validator", validator_node)
    builder.add_node("executor", executor_node)

    # 2. Define the Flow
    builder.set_entry_point("normalizer")
    builder.add_edge("normalizer", "query_analyzer")

    # 2a. Query Analyzer → Mapper (valid query) or END (invalid/vague)
    builder.add_conditional_edges(
        "query_analyzer",
        route_after_analyzer,
        {
            "mapper": "mapper",
            "end": END,
        }
    )
    builder.add_edge("mapper", "planner")
    builder.add_edge("planner", "coder")
    builder.add_edge("coder", "validator")

    # 3. Validator → Executor (pass) or Coder (fail + retry)
    builder.add_conditional_edges(
        "validator",
        route_after_validator,
        {
            "executor": "executor",
            "coder": "coder",
        }
    )

    # 4. Executor → END (success) or Coder (fail + retry)
    builder.add_conditional_edges(
        "executor",
        route_after_executor,
        {
            "coder": "coder",
            "end": END,
        }
    )

    return builder

def main():
    """Main terminal loop for the SAP AI Agent."""
    print("="*60)
    print("SAP NL-to-SQL: Intelligent Agent (Reflection Mode Active)")
    print("="*60)
    print("Checking connections...")
    all_ok = print_startup_status()

    if not all_ok:
        print("\nOne or more required services are unavailable.")
        print("Please check your .env configuration and ensure all services are running.")
        sys.exit(1)

    print()

    # Compile the graph
    app = build_graph().compile()

    while True:
        query = input("\nAsk a question > ").strip()
        
        if query.lower() in ("exit", "quit", "q"):
            print("Closing agent. Goodbye!")
            break
        
        if not query:
            continue

        # Initial state for the workflow
        initial_state = {
            "question": query,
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
            # Execute the graph
            # recursion_limit is the total number of node hops allowed
            final_state = app.invoke(initial_state, {"recursion_limit": 30})
            
            # --- DISPLAY RESULTS ---
            if final_state.get("query_valid") is False:
                # Query was rejected by the analyzer — show the clarification message
                print(f"\n{final_state.get('error_feedback', 'Please rephrase your question.')}")
            elif final_state.get("success"):
                print("\n" + "=" * 15 + " SUCCESS " + "=" * 15)
                print(f"FINAL SQL:\n{final_state.get('sql')}\n")
                print("DATA RESULTS:")
                print(format_results_for_display(final_state.get("results")))
            else:
                print("\n" + "!" * 5 + " FAILED TO RESOLVE " + "!" * 5)
                print(f"Last Error: {final_state.get('error_feedback')}")
                
        except Exception as e:
            print(f"\n[CRITICAL ERROR] Graph execution failed: {e}")

if __name__ == "__main__":
    main()