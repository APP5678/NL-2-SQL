"""
Query Analyzer Node: Validates the user's question before committing
to the heavy pipeline (mapper, planner, coder, executor).

This is a lightweight LLM gate that determines:
1. Is the query a valid, answerable SAP business data question?
2. If not, what's wrong with it (too vague, unrelated, etc.)?

Sits between Normalizer and Mapper. On invalid queries, sets
query_valid=False with a clarification message and short-circuits to END.
"""

import requests

from config import config
from logger import logger
from utils import clean_llm_json


def query_analyzer_node(state: dict) -> dict:
    """
    Analyze the user's question for validity before proceeding.
    Returns query_valid=True to continue, or False with a clarification message.
    """
    logger.info("-" * 50)
    logger.info("[ANALYZER] Validating query intent")

    question = state.get("normalized_question") or state.get("question", "")

    # Quick pre-check: extremely short or obviously non-questions
    stripped = question.strip().lower()
    if len(stripped) < 5:
        logger.info(f"[ANALYZER] Query too short ({len(stripped)} chars) — rejected")
        return {
            "query_valid": False,
            "error_feedback": (
                "Your query is too short to process. Please ask a specific question "
                "about SAP business data, for example:\n"
                "  - 'What is the total invoice amount for Project Phoenix?'\n"
                "  - 'List all open purchase orders above 100000'\n"
                "  - 'Show GL transactions for fiscal year 2025'"
            ),
        }

    prompt = f"""[SYSTEM]
You are a query validator for a SAP business data system. The system can answer questions about:
- O2C (Order-to-Cash): projects, quotations, contracts, billing plans, invoices, payments
- P2P (Procure-to-Pay): purchase requisitions, purchase orders, goods receipts, supplier invoices, supplier payments
- R2R (Record-to-Report): general ledger postings, asset depreciation, budget reports

Evaluate if the user's question is a valid, answerable data query for this SAP system.

[USER QUESTION]
"{question}"

[EVALUATION CRITERIA]
- VALID: The question asks for or implies a request for SAP business data that can be answered with a SQL query.
  Examples of VALID queries:
  - "total revenue by project" — explicit data request
  - "open purchase orders" — explicit data request
  - "GL balances for 2025" — explicit data request
  - "what is the invoice amount of alibaba cloud" — valid! "alibaba cloud" is a customer/entity name, "invoice amount" maps to SAP data
  - "show me invoices for delta corp" — valid! entity name + data type is enough
  - "revenue from TCS" — valid! even without saying "customer", TCS is clearly an entity
  Be GENEROUS: if the question mentions ANY entity name (company, project, person) along with a data concept (invoice, amount, payment, order, contract, etc.), treat it as VALID. The downstream agents can resolve entity names to the correct tables/columns.
- INVALID reasons (use these ONLY for clearly non-data queries):
  - Too vague or generic with no data concept (e.g., "test", "hello", "show me data", "what about SAP")
  - Completely unrelated to business data (e.g., "what's the weather", "tell me a joke")
  - Not a data query at all (e.g., "how does SAP work", "explain O2C process")
- When in doubt, mark as VALID. It is better to attempt a query and fail than to reject a legitimate question.

[RESPONSE FORMAT - JSON ONLY]
{{
    "valid": true,
    "domain_hint": "O2C",
    "reasoning": "The question asks for invoice revenue by project, which maps to SD invoice data."
}}

OR if invalid:
{{
    "valid": false,
    "reasoning": "The query 'test' is not a specific data question.",
    "suggestion": "Please ask a specific question about SAP data, such as: 'What is the total invoice amount for Project Phoenix?'"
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
        is_valid = result.get("valid", True)
        reasoning = result.get("reasoning", "")
        suggestion = result.get("suggestion", "")
        domain_hint = result.get("domain_hint", "")

        if is_valid:
            logger.info(f"[ANALYZER] Query is valid. Domain hint: {domain_hint}. {reasoning}")
            return {
                "query_valid": True,
                "domain_hint": domain_hint,
            }
        else:
            feedback = reasoning
            if suggestion:
                feedback += f"\n{suggestion}"
            logger.info(f"[ANALYZER] Query rejected: {reasoning}")
            return {
                "query_valid": False,
                "error_feedback": feedback,
            }

    except Exception as e:
        # If the analyzer itself fails, let the query through rather than block
        logger.warning(f"[ANALYZER] Error during analysis ({e}) — allowing query through")
        return {
            "query_valid": True,
            "domain_hint": "",
        }
