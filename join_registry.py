"""
Join Registry: Single source of truth for all verified SAP table join paths.

Prevents LLM join hallucination by providing exact ON clauses that are:
1. Injected into Planner and Coder prompts as mandatory constraints
2. Validated against generated SQL in the Validator (Layer 3)
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class JoinPath:
    left_table: str
    right_table: str
    on_clause: str  # exact SQL ON clause with double-quoted identifiers
    join_type: str = "INNER JOIN"
    note: str = ""


# ---------------------------------------------------------------------------
# All verified join paths extracted from skill files
# ---------------------------------------------------------------------------

REGISTRY: list[JoinPath] = [
    # ── O2C: Project Joins ──────────────────────────────────────────────
    JoinPath(
        "zvsdinvdetail",
        "zvprj_overview",
        '"zvsdinvdetail"."projectdefinition" = "zvprj_overview"."projectdefinition"',
        note="SD Invoice -> Project",
    ),
    JoinPath(
        "zv_ar_invc_det",
        "zvprj_overview",
        '"zv_ar_invc_det"."projectdefinition" = "zvprj_overview"."projectdefinition"',
        note="AR Invoice -> Project",
    ),
    JoinPath(
        "zv_contract",
        "zvprj_overview",
        '"zv_contract"."projectdefinition" = "zvprj_overview"."projectdefinition"',
        note="Contract -> Project",
    ),
    JoinPath(
        "zvquotationdet",
        "zvprj_overview",
        '"zvquotationdet"."projectdefinition" = "zvprj_overview"."projectdefinition"',
        note="Quotation -> Project",
    ),
    JoinPath(
        "zvbillplandet",
        "zvprj_overview",
        '"zvbillplandet"."projectdefinition" = "zvprj_overview"."projectdefinition"',
        note="Billing Plan -> Project",
    ),
    # ── O2C: Document Chain ─────────────────────────────────────────────
    JoinPath(
        "zvsdinvdetail",
        "zv_ar_invc_det",
        '"zvsdinvdetail"."invoicenumber" = "zv_ar_invc_det"."invoicenumber"',
        note="SD Invoice -> AR Invoice (billing doc link)",
    ),
    JoinPath(
        "zv_pay_coll_sum",
        "zv_ar_invc_det",
        '"zv_pay_coll_sum"."refdocument" = "zv_ar_invc_det"."accountinginvoicenumber"',
        note="Customer Payment -> AR Invoice",
    ),
    JoinPath(
        "zvbillplandet",
        "zv_contract",
        '"zvbillplandet"."documentnumber" = "zv_contract"."contractnumber"',
        note="Billing Plan -> Contract",
    ),
    JoinPath(
        "zvquotationdet",
        "zv_contract",
        '"zvquotationdet"."quotationnumber" = "zv_contract"."quotationnumber"',
        note="Quotation -> Contract",
    ),
    # ── O2C: WBS ────────────────────────────────────────────────────────
    JoinPath(
        "zvquotationdet",
        "zvwbs_overview",
        '"zvquotationdet"."wbselement" = "zvwbs_overview"."wbselement"',
        note="Quotation -> WBS",
    ),
    JoinPath(
        "zvwbs_overview",
        "zvprj_overview",
        '"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"',
        note="WBS -> Project (projectexternalid on WBS matches projectdefinition on Project)",
    ),
    # ── P2P: Procurement Chain ──────────────────────────────────────────
    JoinPath(
        "zvpurreqdet",
        "zv_purch_order",
        '"zvpurreqdet"."purchaseorder" = "zv_purch_order"."purchasingdocument" '
        'AND "zvpurreqdet"."purchaseorderitem" = "zv_purch_order"."item"',
        note="Purchase Requisition -> Purchase Order",
    ),
    JoinPath(
        "zv_purch_order",
        "zv_goods_receipt",
        '"zv_purch_order"."purchasingdocument" = "zv_goods_receipt"."purchaseorder"',
        note="Purchase Order -> Goods Receipt",
    ),
    JoinPath(
        "zv_purch_order",
        "zmm_invc_det",
        '"zv_purch_order"."purchasingdocument" = "zmm_invc_det"."purchasingdocument"',
        note="Purchase Order -> MM Invoice",
    ),
    JoinPath(
        "zmm_invc_det",
        "zv_ap_invc_det",
        '"zmm_invc_det"."invoicedocumentno" = "zv_ap_invc_det"."referencedocument"',
        note="MM Invoice -> AP Invoice",
    ),
    JoinPath(
        "zv_ap_invc_det",
        "zv_ap_payment",
        '"zv_ap_invc_det"."accountinginvoicenumber" = "zv_ap_payment"."referencedocument"',
        note="AP Invoice -> AP Payment",
    ),
    JoinPath(
        "zv_goods_receipt",
        "zv_matdoc_ser",
        '"zv_goods_receipt"."materialdocument" = "zv_matdoc_ser"."materialdocument" '
        'AND "zv_goods_receipt"."materialdocitem" = "zv_matdoc_ser"."materialdocitem" '
        'AND "zv_goods_receipt"."materialdocyear" = "zv_matdoc_ser"."materialdocyear"',
        note="Goods Receipt -> Material Serial Numbers",
    ),
    # ── Cross-domain: Project/WBS -> GL ─────────────────────────────────
    JoinPath(
        "zvprj_overview",
        "zgldetailvw",
        '"zvprj_overview"."projectdefinition"::TEXT = "zgldetailvw"."projectdefinition"::TEXT',
        note="Project -> GL (cross-domain, requires ::TEXT cast — GL projectdefinition is INTEGER)",
    ),
    JoinPath(
        "zvwbs_overview",
        "zgldetailvw",
        '"zvwbs_overview"."wbselement"::TEXT = "zgldetailvw"."wbselement"::TEXT',
        note="WBS -> GL (cross-domain, requires ::TEXT cast)",
    ),
]


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def get_joins_for_tables(tables: list[str]) -> list[JoinPath]:
    """Return all registered JoinPaths where both tables are in the given list."""
    table_set = {t.lower() for t in tables}
    return [
        jp
        for jp in REGISTRY
        if jp.left_table.lower() in table_set and jp.right_table.lower() in table_set
    ]


def format_joins_for_prompt(joins: list[JoinPath]) -> str:
    """Render join paths as structured text suitable for LLM prompts."""
    if not joins:
        return "No registered join paths for the selected tables."
    lines = []
    for jp in joins:
        lines.append(f"  {jp.left_table} -> {jp.right_table}:")
        lines.append(f"    {jp.join_type} ON {jp.on_clause}")
        if jp.note:
            lines.append(f"    -- {jp.note}")
        lines.append("")
    return "\n".join(lines)


def _normalize_on_clause(clause: str) -> set[str]:
    """
    Break an ON clause into a set of normalized equality conditions
    for comparison. Strips quotes, whitespace, lowercases everything,
    and sorts each side of '=' so that A=B matches B=A.
    """
    conditions = set()
    # Split on AND (case-insensitive)
    parts = re.split(r"\bAND\b", clause, flags=re.IGNORECASE)
    for part in parts:
        part = part.strip()
        if "=" not in part:
            continue
        sides = part.split("=", 1)
        if len(sides) != 2:
            continue
        left = re.sub(r'["\s;]', "", sides[0]).lower()
        right = re.sub(r'["\s;]', "", sides[1]).lower()
        # Normalize order so (a=b) == (b=a)
        normalized = tuple(sorted([left, right]))
        conditions.add(normalized)
    return conditions


def _build_alias_map(sql: str) -> dict[str, str]:
    """
    Build a mapping of alias -> table_name from FROM and JOIN clauses.
    Handles patterns like:
      FROM "schema"."table" alias
      FROM "schema"."table" AS alias
      JOIN "schema"."table" alias
      FROM "table" alias
    """
    alias_map: dict[str, str] = {}
    # Match FROM/JOIN + optional schema + table + optional alias
    pattern = re.compile(
        r"(?:FROM|JOIN)\s+"
        r'(?:"[^"]+"\s*\.\s*)?'  # optional schema
        r'"([^"]+)"'  # table name
        r"(?:\s+(?:AS\s+)?(\w+))?",  # optional alias
        re.IGNORECASE,
    )
    for match in pattern.finditer(sql):
        table = match.group(1).lower()
        alias = match.group(2)
        if alias and alias.upper() not in (
            "ON",
            "WHERE",
            "LEFT",
            "RIGHT",
            "INNER",
            "CROSS",
            "FULL",
            "JOIN",
            "GROUP",
            "ORDER",
            "LIMIT",
            "HAVING",
            "AND",
            "OR",
        ):
            alias_map[alias.lower()] = table
        # Table name itself maps to itself
        alias_map[table] = table
    return alias_map


def _resolve_alias_in_condition(condition: str, alias_map: dict[str, str]) -> str:
    """
    Replace alias references with full table names in an ON condition.
    Handles both alias."col" and "alias"."col" patterns.
    """

    def replace_ref(m: re.Match) -> str:
        prefix = m.group(1).lower().strip('"')
        col = m.group(2)
        resolved = alias_map.get(prefix, prefix)
        return f'"{resolved}"."{col}"'

    # Match: identifier."column" where identifier may or may not be quoted
    result = re.sub(
        r'(?:"?(\w+)"?)\s*\.\s*"([^"]+)"',
        replace_ref,
        condition,
    )
    return result


def validate_joins_in_sql(sql: str, selected_tables: list[str]) -> tuple[bool, str]:
    """
    Extract JOIN ... ON clauses from SQL and verify each against the registry.
    Resolves table aliases before comparing with registered join paths.
    Returns (is_valid, error_message).
    """
    # Build alias map for resolving short aliases to full table names
    alias_map = _build_alias_map(sql)

    # Find all JOIN ... ON ... patterns
    join_pattern = re.compile(
        r"(?:LEFT\s+|RIGHT\s+|INNER\s+|CROSS\s+|FULL\s+(?:OUTER\s+)?)?"
        r"JOIN\s+"
        r'(?:"[^"]+"\s*\.\s*)?'  # optional schema prefix
        r'"([^"]+)"'  # table name (captured)
        r"(?:\s+(?:AS\s+)?\w+)?"  # optional alias
        r"\s+ON\s+"
        r"(.+?)"  # ON clause (captured, non-greedy)
        r"(?=\s+(?:LEFT|RIGHT|INNER|CROSS|FULL|JOIN|WHERE|GROUP|ORDER|LIMIT|HAVING)|$)",
        re.IGNORECASE | re.DOTALL,
    )

    matches = join_pattern.findall(sql)
    if not matches:
        return True, ""  # No joins to validate

    # Build a quick lookup of registered joins (bidirectional)
    registered: dict[tuple[str, str], JoinPath] = {}
    for jp in REGISTRY:
        key_fwd = (jp.left_table.lower(), jp.right_table.lower())
        key_rev = (jp.right_table.lower(), jp.left_table.lower())
        registered[key_fwd] = jp
        registered[key_rev] = jp

    errors = []
    for joined_table, on_clause in matches:
        joined_table_lower = joined_table.lower()

        # Resolve aliases in the ON clause to full table names
        resolved_on = _resolve_alias_in_condition(on_clause, alias_map)

        # Extract all table names mentioned in the resolved ON clause
        on_tables = set(re.findall(r'"([^"]+)"\s*\.\s*"[^"]+"', resolved_on))
        on_tables_lower = {t.lower() for t in on_tables}
        on_tables_lower.add(joined_table_lower)

        # Find which pair of tables this join connects
        found_valid = False
        for t1 in on_tables_lower:
            for t2 in on_tables_lower:
                if t1 >= t2:
                    continue
                key = (t1, t2)
                rev_key = (t2, t1)
                jp = registered.get(key) or registered.get(rev_key)
                if jp:
                    # Check if the resolved ON clause matches the registered one
                    sql_conditions = _normalize_on_clause(resolved_on)
                    reg_conditions = _normalize_on_clause(jp.on_clause)
                    if reg_conditions.issubset(sql_conditions):
                        found_valid = True
                        break
            if found_valid:
                break

        if not found_valid:
            # Find what the valid join should be for helpful error feedback
            all_tables = on_tables_lower | {joined_table_lower}
            valid_paths = get_joins_for_tables(list(all_tables))
            if not valid_paths:
                # Try with selected_tables to give broader hints
                valid_paths = get_joins_for_tables(selected_tables)
                valid_paths = [
                    vp
                    for vp in valid_paths
                    if vp.left_table.lower() in all_tables
                    or vp.right_table.lower() in all_tables
                ]
            if valid_paths:
                hint = "Valid join path(s):\n"
                for vp in valid_paths:
                    hint += f"  {vp.join_type} ON {vp.on_clause}  -- {vp.note}\n"
            else:
                hint = (
                    f"No registered join path exists for tables: "
                    f"{', '.join(sorted(all_tables))}. "
                    "Do NOT join these tables."
                )
            errors.append(f"Invalid JOIN ON clause: {on_clause.strip()}\n{hint}")

    if errors:
        return False, "JOIN VALIDATION FAILED:\n" + "\n".join(errors)
    return True, ""
