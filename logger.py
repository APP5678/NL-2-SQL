"""Logging configuration for NL-to-SQL system."""

import logging
import sys
from datetime import datetime

# Create logger
logger = logging.getLogger("nl2sql")
logger.setLevel(logging.DEBUG)

# Console handler - INFO level
console = logging.StreamHandler(sys.stdout)
console.setLevel(logging.INFO)
console_fmt = logging.Formatter("%(message)s")
console.setFormatter(console_fmt)

# File handler - DEBUG level (includes LLM details)
log_file = f"nl2sql_{datetime.now().strftime('%Y%m%d')}.log"
file_handler = logging.FileHandler(log_file)
file_handler.setLevel(logging.DEBUG)
file_fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
file_handler.setFormatter(file_fmt)

logger.addHandler(console)
logger.addHandler(file_handler)


def log_llm_call(agent: str, model: str, prompt: str):
    """Log an LLM API call."""
    logger.info(f"[{agent}] Calling {model}")
    logger.debug(f"[{agent}] Prompt:\n{prompt[:500]}{'...' if len(prompt) > 500 else ''}")


def log_llm_response(agent: str, response: str, duration: float = None):
    """Log an LLM response."""
    time_str = f" ({duration:.1f}s)" if duration else ""
    logger.info(f"[{agent}] Response received{time_str}")
    logger.debug(f"[{agent}] Response:\n{response[:500]}{'...' if len(response) > 500 else ''}")


def log_error(agent: str, error: str):
    """Log an error."""
    logger.error(f"[{agent}] {error}")


def log_sql(sql: str):
    """Log generated SQL."""
    logger.info(f"[SQL] {sql[:100]}{'...' if len(sql) > 100 else ''}")
    logger.debug(f"[SQL] Full query:\n{sql}")


def log_result(success: bool, rows: int = 0, error: str = None):
    """Log execution result."""
    if success:
        logger.info(f"[EXECUTOR] Success: {rows} rows")
    else:
        logger.error(f"[EXECUTOR] Failed: {error}")
