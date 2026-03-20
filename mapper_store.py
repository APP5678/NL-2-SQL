"""
MapperStore: Semantic layer between natural language and SAP schema.

Loads all 4 Excel mapper files at startup and provides lookup methods
used by the Normalizer and Mapper agents.

Excel naming convention: db_table values are UPPERCASE with leading 'V' prefix
(e.g., VZVPRJ_OVERVIEW). Strip the leading 'V' and lowercase to get the
actual PostgreSQL table name (zvprj_overview).
"""

import re
from pathlib import Path
from typing import Optional

import pandas as pd

from logger import logger


# SAP domain → list of actual PostgreSQL table names
DOMAIN_TABLE_MAP = {
    "O2C": [
        "zvwbs_overview",
        "zvprj_overview",
        "zvquotationdet",
        "zv_contract",
        "zvbillplandet",
        "zv_ar_invc_det",
        "zvsdinvdetail",
        "zv_pay_coll_sum",
    ],
    "P2P": [
        "zvpurreqdet",
        "zv_purch_order",
        "zv_goods_receipt",
        "zv_matdoc_ser",
        "zmm_invc_det",
        "zv_ap_invc_det",
        "zv_ap_payment",
    ],
    "R2R": [
        "zgldetailvw",
        "zbudgavalrpt",
        "zbudgtplnrpt",
        "zfaatpvalview",
        "zassest_det_rep",
    ],
}

# Reverse lookup: table → domain
TABLE_DOMAIN_MAP = {
    tbl: domain
    for domain, tables in DOMAIN_TABLE_MAP.items()
    for tbl in tables
}


def _excel_to_db_table(excel_name: str) -> str:
    """
    Convert Excel table name to actual PostgreSQL table name.
    Excel names have 1–2 leading 'V' characters before the actual table prefix (Z).

    Examples:
      VZVPRJ_OVERVIEW    → zvprj_overview
      VVZVQUOTATIONDET   → zvquotationdet
      VZVSDINVDETAIL     → zvsdinvdetail
      VZGLDETAILVW       → zgldetailvw

    Rule: strip all leading V's that precede Z, then lowercase.
    """
    name = excel_name.strip()
    # Strip one or more leading V's only when immediately followed by Z
    name = re.sub(r"^V+(?=[Zz])", "", name)
    return name.lower()


class MapperStore:
    """
    Loads and indexes all 4 SAP mapper Excel files.
    Provides semantic lookup methods for the Normalizer and Mapper agents.
    Designed to be instantiated once and cached in memory.py.
    """

    def __init__(self, mappers_dir: str = "mappers"):
        self._dir = Path(mappers_dir)

        # {tech_table: {business_name, domain, description}}
        self.table_map: dict[str, dict] = {}

        # {(tech_table, tech_col): business_name}
        self.field_map: dict[tuple[str, str], str] = {}

        # {(tech_table, tech_col): [{code, label}, ...]}
        self.value_map: dict[tuple[str, str], list[dict]] = {}

        # {abbreviation_upper: full_phrase}
        self.word_subs: dict[str, str] = {}

        self._load()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Load all 4 Excel files. Silently skips files that don't exist."""
        self._load_table_mapping()
        self._load_field_mapping()
        self._load_value_mapping()
        self._load_word_substitutions()
        logger.info(
            f"[MapperStore] Loaded: {len(self.table_map)} tables, "
            f"{len(self.field_map)} fields, "
            f"{len(self.value_map)} value-mapped fields, "
            f"{len(self.word_subs)} word substitutions"
        )

    def _load_table_mapping(self) -> None:
        path = self._dir / "table_mapping.xlsx"
        if not path.exists():
            logger.warning(f"[MapperStore] {path} not found — table mapping skipped")
            return
        df = pd.read_excel(path)
        for _, row in df.iterrows():
            tech = _excel_to_db_table(str(row.get("db_table", "")))
            if not tech:
                continue
            self.table_map[tech] = {
                "business_name": str(row.get("ai_table", tech)).strip(),
                "description": str(row.get("description", "")).strip(),
                "domain": TABLE_DOMAIN_MAP.get(tech, "UNKNOWN"),
            }
        # Ensure all known domain tables have an entry even if not in Excel
        for domain, tables in DOMAIN_TABLE_MAP.items():
            for tbl in tables:
                if tbl not in self.table_map:
                    self.table_map[tbl] = {
                        "business_name": tbl.upper(),
                        "description": "",
                        "domain": domain,
                    }

    def _load_field_mapping(self) -> None:
        path = self._dir / "field_mapping.xlsx"
        if not path.exists():
            logger.warning(f"[MapperStore] {path} not found — field mapping skipped")
            return
        df = pd.read_excel(path)
        for _, row in df.iterrows():
            tech_table = _excel_to_db_table(str(row.get("db_table", "")))
            tech_col = str(row.get("db_field", "")).strip().lower()
            business_name = str(row.get("ai_field", "")).strip()
            if not tech_table or not tech_col or not business_name:
                continue
            self.field_map[(tech_table, tech_col)] = business_name

    def _load_value_mapping(self) -> None:
        path = self._dir / "field_value_mapping.xlsx"
        if not path.exists():
            logger.warning(f"[MapperStore] {path} not found — value mapping skipped")
            return
        df = pd.read_excel(path)
        for _, row in df.iterrows():
            tech_table = _excel_to_db_table(str(row.get("db_table", "")))
            tech_col = str(row.get("db_field", "")).strip().lower()
            db_value = str(row.get("db_value", "")).strip()
            ai_value = str(row.get("ai_value", "")).strip()
            if not tech_table or not tech_col or not db_value:
                continue
            key = (tech_table, tech_col)
            if key not in self.value_map:
                self.value_map[key] = []
            self.value_map[key].append({"code": db_value, "label": ai_value})

    def _load_word_substitutions(self) -> None:
        path = self._dir / "word_substitution.xlsx"
        if not path.exists():
            logger.warning(f"[MapperStore] {path} not found — word substitution skipped")
            return
        df = pd.read_excel(path)
        for _, row in df.iterrows():
            old_val = str(row.get("old_value", "")).strip()
            new_val = str(row.get("new_value", "")).strip()
            if old_val and new_val:
                self.word_subs[old_val.upper()] = new_val

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def substitute_words(self, text: str) -> str:
        """
        Replace known SAP abbreviations in text with their full descriptions.
        Uses word-boundary matching (case-insensitive).

        Example: "Show GL P&L balances" → "Show General ledger All Profit and Loss account types... balances"
        """
        if not self.word_subs:
            return text
        result = text
        for abbrev, expansion in self.word_subs.items():
            # Use word boundary; also handle special chars like & in P&L
            escaped = re.escape(abbrev)
            pattern = rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])"
            result = re.sub(pattern, expansion, result, flags=re.IGNORECASE)
        return result

    def score_tables_for_question(self, question: str, top_n: int = 8) -> list[tuple[str, float]]:
        """
        Score all known tables by keyword overlap between the question and
        each table's business name + field business names.

        Returns list of (table_name, score) sorted descending.
        Used by Mapper to give the LLM a pre-ranked candidate list.
        """
        question_tokens = set(re.findall(r"[a-z0-9]+", question.lower()))
        if not question_tokens:
            return []

        scores: dict[str, float] = {}

        for tech_table, meta in self.table_map.items():
            score = 0.0
            table_text = (
                meta.get("business_name", "") + " " + meta.get("description", "")
            ).lower()
            table_tokens = set(re.findall(r"[a-z0-9]+", table_text))
            score += len(question_tokens & table_tokens) * 2.0

            # Add weight for matching field business names
            field_match_count = 0
            for (t, col), biz_name in self.field_map.items():
                if t != tech_table:
                    continue
                field_tokens = set(re.findall(r"[a-z0-9]+", biz_name.lower()))
                if question_tokens & field_tokens:
                    field_match_count += 1
            score += min(field_match_count * 0.5, 3.0)  # cap field contribution

            if score > 0:
                scores[tech_table] = score

        sorted_tables = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_tables[:top_n]

    def get_enriched_schema(
        self,
        selected_tables: list[str],
        full_schema_dict: dict[str, list[str]],
    ) -> dict[str, dict]:
        """
        For each selected table, produce enriched metadata combining:
        - Technical column names (from full_schema_dict)
        - Business names (from field_map)
        - Value examples (from value_map)
        - Table-level business name and domain

        Returns:
        {
          "zvsdinvdetail": {
            "business_name": "CUSTOMER_INVOICE_DETAILS",
            "domain": "O2C",
            "description": "...",
            "columns": [
              {
                "column": "totalinvoiceamountdc",
                "business_name": "Total Invoice Amount (DC)",
                "value_examples": []
              },
              ...
            ]
          }
        }
        """
        enriched: dict[str, dict] = {}
        for table in selected_tables:
            table_meta = self.table_map.get(table, {
                "business_name": table.upper(),
                "description": "",
                "domain": TABLE_DOMAIN_MAP.get(table, "UNKNOWN"),
            })
            cols = full_schema_dict.get(table, [])
            enriched_cols = []
            for col in cols:
                biz_name = self.field_map.get((table, col), col)
                value_examples = self.value_map.get((table, col), [])
                enriched_cols.append({
                    "column": col,
                    "business_name": biz_name,
                    "value_examples": value_examples,
                })
            enriched[table] = {
                "business_name": table_meta.get("business_name", table.upper()),
                "domain": table_meta.get("domain", "UNKNOWN"),
                "description": table_meta.get("description", ""),
                "columns": enriched_cols,
            }
        return enriched

    def get_table_business_name(self, table_name: str) -> str:
        """Return business-friendly name for a table, or table_name if not found."""
        meta = self.table_map.get(table_name)
        return meta["business_name"] if meta else table_name.upper()

    def get_field_business_name(self, table_name: str, col_name: str) -> str:
        """Return business-friendly name for a field, or col_name if not found."""
        return self.field_map.get((table_name, col_name), col_name)

    def get_value_examples(self, table_name: str, col_name: str) -> list[dict]:
        """Return value code→label mappings for a field, or [] if none."""
        return self.value_map.get((table_name, col_name), [])

    def get_domain_for_table(self, table_name: str) -> str:
        """Return domain (O2C/P2P/R2R) for a table, or 'UNKNOWN'."""
        return TABLE_DOMAIN_MAP.get(table_name, "UNKNOWN")

    def get_tables_for_domain(self, domain: str) -> list[str]:
        """Return all table names for a given domain."""
        return DOMAIN_TABLE_MAP.get(domain.upper(), [])

    def get_domains_for_tables(self, table_names: list[str]) -> list[str]:
        """
        Return sorted list of unique domains for the given tables.
        Used by mapper to determine which skill files to load.
        """
        domains = set()
        for tbl in table_names:
            d = TABLE_DOMAIN_MAP.get(tbl)
            if d:
                domains.add(d)
        return sorted(domains)

    def get_all_tables_summary(self) -> str:
        """
        Return a formatted summary of ALL tables across all domains.
        Used by the table-first mapper prompt so the LLM can select freely.
        """
        lines = []
        for domain in ("O2C", "P2P", "R2R"):
            lines.append(f"\n[{domain} Tables]")
            for tbl in DOMAIN_TABLE_MAP.get(domain, []):
                biz_name = self.get_table_business_name(tbl)
                desc = self.table_map.get(tbl, {}).get("description", "")
                desc_part = f" — {desc}" if desc else ""
                lines.append(f"  - {tbl:35s} ({biz_name}){desc_part}")
        return "\n".join(lines)


# Quick self-test when run directly
if __name__ == "__main__":
    store = MapperStore()
    print(f"Tables loaded: {len(store.table_map)}")
    print(f"Fields loaded: {len(store.field_map)}")
    print(f"Value maps:    {len(store.value_map)}")
    print(f"Word subs:     {len(store.word_subs)}")

    # Test word substitution
    test_q = "Show me P&L and BS for all GL accounts"
    print(f"\nOriginal:     {test_q}")
    print(f"Substituted:  {store.substitute_words(test_q)}")

    # Test table scoring
    print("\nTable scores for 'total invoice revenue by project':")
    for tbl, score in store.score_tables_for_question("total invoice revenue by project"):
        print(f"  {tbl:30s}  {score:.1f}  [{store.get_domain_for_table(tbl)}]")

    # Test enriched schema for a couple of tables
    fake_schema = {
        "zvsdinvdetail": ["invoicenumber", "totalinvoiceamountdc", "projectdefinition", "wbsuserstatuscode"],
        "zvprj_overview": ["projectdefinition", "projectdescription", "userstatuscode"],
    }
    enriched = store.get_enriched_schema(["zvsdinvdetail", "zvprj_overview"], fake_schema)
    print("\nEnriched schema (zvsdinvdetail):")
    for col_meta in enriched["zvsdinvdetail"]["columns"]:
        examples = col_meta["value_examples"][:2]
        print(f"  {col_meta['column']:35s} | {col_meta['business_name']:40s}", end="")
        if examples:
            print(f"  [e.g. {examples[0]['code']}={examples[0]['label']}]", end="")
        print()
