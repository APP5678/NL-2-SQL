"""
Validator Node: Two-layer SQL validation (no LLM call).

Layer 1 — Syntax check (sqlparse):
  - SQL parses without error
  - Statement type is SELECT (blocks DDL/DML)
  - Balanced parentheses
  - Non-empty result

Layer 2 — Schema name check:
  - Extracts double-quoted identifiers from the SQL
  - Verifies each table name exists in schema_dict
  - Verifies table.column references exist (conservative — skips aliases/CTEs)

On failure: sets validation_passed=False and populates error_feedback for the Coder retry.
On success: sets validation_passed=True and passes through to Executor.
"""

import re

import sqlparse
import sqlparse.tokens as T
from sqlparse.sql import Identifier, IdentifierList

from join_registry import validate_joins_in_sql
from logger import logger
from schema import load_schema


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _check_syntax(sql: str) -> tuple[bool, str]:
    """
    Basic syntax checks using sqlparse.
    Returns (is_valid, error_message).
    """
    if not sql or not sql.strip():
        return False, "SQL is empty"

    try:
        parsed = sqlparse.parse(sql.strip())
    except Exception as e:
        return False, f"sqlparse failed to parse: {e}"

    if not parsed or not parsed[0].tokens:
        return False, "sqlparse returned empty result"

    stmt = parsed[0]
    stmt_type = stmt.get_type()

    # Block anything that isn't a SELECT
    if stmt_type is not None and stmt_type not in ("SELECT", "UNKNOWN"):
        return False, f"Unsafe statement type '{stmt_type}' — only SELECT is allowed"

    # Also catch common DML/DDL keywords at start of statement
    first_keyword = sql.strip().split()[0].upper()
    if first_keyword in ("INSERT", "UPDATE", "DELETE", "DROP", "CREATE", "ALTER", "TRUNCATE", "GRANT", "REVOKE"):
        return False, f"Unsafe statement starting with '{first_keyword}' — only SELECT is allowed"

    # Balanced parentheses
    if sql.count("(") != sql.count(")"):
        return False, f"Unbalanced parentheses: {sql.count('(')} opening, {sql.count(')')} closing"

    return True, ""


def _extract_quoted_identifiers(sql: str) -> list[str]:
    """
    Extract all double-quoted identifiers from the SQL string.
    Returns a flat list of identifier strings (without quotes).
    Also handles multi-part: "schema"."table"."column" → ["schema", "table", "column"]
    """
    # Match sequences of "quoted"."parts" anywhere in the SQL
    # Pattern: one or more "word" groups optionally chained with dots
    pattern = r'"([^"]+)"'
    return re.findall(pattern, sql)


def _check_schema_names(sql: str, schema_dict: dict[str, list[str]]) -> tuple[bool, str]:
    """
    Extract quoted identifiers and verify table names exist in schema_dict.
    Also checks table.column pairs when clearly identifiable.

    Conservative: aliases, CTEs, subquery aliases are NOT flagged.
    Returns (is_valid, error_message).
    """
    if not schema_dict:
        # Schema not available — skip schema check
        return True, ""

    identifiers = _extract_quoted_identifiers(sql)
    if not identifiers:
        return True, ""

    known_tables = set(schema_dict.keys())
    # Also include the schema name itself as valid
    known_non_tables = {"1WAVDY30JV"}

    # Walk through the SQL to find "table"."column" patterns
    # Pattern: "something"."something" where first part is a known table
    pair_pattern = r'"([^"]+)"\."([^"]+)"'
    pairs = re.findall(pair_pattern, sql)

    for left, right in pairs:
        left_lower = left.lower()
        right_lower = right.lower()

        # Skip schema.table patterns (left is schema name)
        if left_lower in {s.lower() for s in known_non_tables}:
            continue

        # If left part is a known table, verify the column exists
        if left_lower in known_tables:
            table_cols = [c.lower() for c in schema_dict.get(left_lower, [])]
            if right_lower not in table_cols:
                # Search other tables for this column to provide a helpful hint
                found_in = [
                    t for t, cols in schema_dict.items()
                    if t != left_lower and right_lower in [c.lower() for c in cols]
                ]
                hint = ""
                if found_in:
                    hint = (
                        f' HINT: Column "{right}" was found in table(s): {found_in}. '
                        f'Use "{found_in[0]}"."{right}" instead and remove the JOIN to "{left_lower}" '
                        f'if it was only added to access this column.'
                    )
                return False, (
                    f'Column "{right}" does not exist in table "{left_lower}". '
                    f'Available columns: {", ".join(schema_dict.get(left_lower, [])[:10])}...'
                    f'{hint}'
                )

    # Check standalone quoted identifiers that look like table names
    # (avoid flagging things that appear after AS keyword — those are aliases)
    # Simple heuristic: if a quoted identifier matches exactly a known name that
    # is NOT in the actual schema, flag it
    # We only flag if it looks like it could be a table reference (appears in FROM or JOIN)
    # Match FROM/JOIN as table references, but skip FROM inside functions like EXTRACT(YEAR FROM ...)
    from_join_pattern = r'(?:FROM|JOIN)\s+"([^"]+)"(?:\."([^"]+)")?'
    # Pattern to detect function-context FROM: EXTRACT(... FROM, TRIM(... FROM, etc.
    func_from_pattern = re.compile(r'\b(?:EXTRACT|TRIM|OVERLAY|POSITION)\s*\([^)]*$', re.IGNORECASE)
    for match in re.finditer(from_join_pattern, sql, re.IGNORECASE):
        # Check if this FROM is inside a function call (not a real FROM clause)
        text_before = sql[:match.start()]
        if func_from_pattern.search(text_before):
            continue

        left = match.group(1)
        right = match.group(2)
        left_lower = left.lower()

        # If left is schema name, check the right part (table)
        if left_lower in {s.lower() for s in known_non_tables}:
            if right:
                right_lower = right.lower()
                if right_lower not in known_tables:
                    return False, (
                        f'Table "{right_lower}" does not exist in schema "{left}". '
                        f'Known tables: {", ".join(sorted(known_tables)[:10])}...'
                    )
        # If left looks like a table name directly (no schema prefix)
        elif left_lower not in known_tables and left_lower not in {s.lower() for s in known_non_tables}:
            # Only flag if it's clearly intended as a table (not an alias collision)
            # Conservative: only flag if it doesn't appear elsewhere as an alias
            alias_pattern = rf'AS\s+"{re.escape(left)}"'
            if not re.search(alias_pattern, sql, re.IGNORECASE):
                return False, (
                    f'Table "{left_lower}" does not exist in schema. '
                    f'Known tables: {", ".join(sorted(known_tables)[:10])}...'
                )

    # Check for "table"."column" references where the table is NOT in the FROM/JOIN clause
    # This catches: SELECT "zvprj_overview"."col" ... FROM "zvsdinvdetail" (missing JOIN)
    # Find all table names referenced as "table"."column" in the SQL
    referenced_tables = set()
    for left, right in pairs:
        left_lower = left.lower()
        if left_lower in known_tables and left_lower not in {s.lower() for s in known_non_tables}:
            referenced_tables.add(left_lower)

    # Find all table names actually declared in FROM/JOIN clauses (with or without schema prefix)
    from_tables = set()
    # Match: FROM/JOIN "schema"."table" OR FROM/JOIN "table"
    for match in re.finditer(from_join_pattern, sql, re.IGNORECASE):
        text_before = sql[:match.start()]
        if func_from_pattern.search(text_before):
            continue
        left = match.group(1).lower()
        right = match.group(2)
        if left in {s.lower() for s in known_non_tables} and right:
            from_tables.add(right.lower())
        elif left in known_tables:
            from_tables.add(left)
    # Also match short aliases: FROM "schema"."table" alias OR AS alias
    alias_ref_pattern = r'(?:FROM|JOIN)\s+"[^"]+"\."([^"]+)"\s+(?:AS\s+)?"?(\w+)"?'
    for match in re.finditer(alias_ref_pattern, sql, re.IGNORECASE):
        tbl = match.group(1).lower()
        if tbl in known_tables:
            from_tables.add(tbl)

    # Flag any table referenced in SELECT/WHERE but missing from FROM/JOIN
    for tbl in referenced_tables:
        if tbl not in from_tables:
            return False, (
                f'Table "{tbl}" is referenced as "{tbl}"."column" but is NOT in the FROM or JOIN clause. '
                f'Add a JOIN to "{tbl}" or remove references to it. '
                f'Tables in FROM/JOIN: {sorted(from_tables)}'
            )

    return True, ""


# ---------------------------------------------------------------------------
# Node
# ---------------------------------------------------------------------------

def validator_node(state: dict) -> dict:
    """
    Validates the generated SQL before it is sent to the executor.
    Increments retry_count on failure and populates error_feedback.
    """
    logger.info("-" * 50)
    logger.info("[VALIDATOR] Checking generated SQL")

    sql = state.get("sql", "")
    retry_count = state.get("retry_count", 0)

    # Layer 1: Syntax check
    syntax_ok, syntax_err = _check_syntax(sql)
    if not syntax_ok:
        logger.warning(f"[VALIDATOR] Syntax check FAILED: {syntax_err}")
        return {
            "validation_passed": False,
            "validation_error": syntax_err,
            "error_feedback": f"SQL syntax error: {syntax_err}. Please fix and regenerate.",
            "retry_count": retry_count + 1,
            "success": False,
        }

    # Layer 2: Schema name check
    try:
        full_schema, _ = load_schema()
        schema_ok, schema_err = _check_schema_names(sql, full_schema)
    except Exception as e:
        logger.warning(f"[VALIDATOR] Schema check skipped (could not load schema): {e}")
        schema_ok, schema_err = True, ""

    if not schema_ok:
        logger.warning(f"[VALIDATOR] Schema check FAILED: {schema_err}")
        return {
            "validation_passed": False,
            "validation_error": schema_err,
            "error_feedback": (
                f"Invalid column/table reference: {schema_err}. "
                "Use exact lowercase names from the schema. Do not invent column names."
            ),
            "retry_count": retry_count + 1,
            "success": False,
        }

    # Layer 3: Join path validation against the registry
    selected_tables = state.get("selected_tables", [])
    join_ok, join_err = validate_joins_in_sql(sql, selected_tables)
    if not join_ok:
        logger.warning(f"[VALIDATOR] Join check FAILED: {join_err}")
        return {
            "validation_passed": False,
            "validation_error": join_err,
            "error_feedback": (
                f"{join_err}\n"
                "Use ONLY the exact ON clauses from the MANDATORY JOIN PATHS. "
                "Do NOT guess join conditions from column name similarity."
            ),
            "retry_count": retry_count + 1,
            "success": False,
        }

    logger.info("[VALIDATOR] SQL passed all checks")
    return {
        "validation_passed": True,
        "validation_error": "",
        "error_feedback": "",
    }
