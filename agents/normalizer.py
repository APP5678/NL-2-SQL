"""
Normalizer Node: Pure Python, no LLM call.

Applies SAP word substitutions from word_substitution.xlsx to the raw user question.
Expands abbreviations (TB, P&L, BS, GL, WHT) before domain classification.
Falls back to original question if MapperStore is not available.
"""

from mapper_store import MapperStore
from memory import memory
from logger import logger


def _get_or_load_mapper_store() -> MapperStore:
    """Return cached MapperStore, loading from disk if needed."""
    store = memory.get_mapper_store()
    if store is None:
        store = MapperStore()
        memory.set_mapper_store(store)
    return store


def normalizer_node(state: dict) -> dict:
    """
    Normalize the user question by expanding SAP abbreviations.
    Writes normalized_question to state; does not modify original question.
    """
    logger.info("-" * 50)
    logger.info("[NORMALIZER] Expanding SAP abbreviations in question")

    question = state.get("question", "")
    if not question:
        return {"normalized_question": ""}

    try:
        store = _get_or_load_mapper_store()
        normalized = store.substitute_words(question)
        if normalized != question:
            logger.info(f"[NORMALIZER] Original:   {question}")
            logger.info(f"[NORMALIZER] Normalized: {normalized}")
        else:
            logger.info(f"[NORMALIZER] No substitutions needed: {question}")
        return {"normalized_question": normalized}
    except Exception as e:
        logger.warning(f"[NORMALIZER] Word substitution failed: {e} — using original question")
        return {"normalized_question": question}
