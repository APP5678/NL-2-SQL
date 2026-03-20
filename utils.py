import re
import json
from logger import logger

def clean_llm_json(raw_text: str) -> dict:
    """
    Extracts JSON from LLM output. 
    Handles <think> tags, markdown blocks, and leading/trailing text.
    """
    try:
        # 1. Remove DeepSeek/Reasoning <think> blocks
        clean_text = re.sub(r'<think>.*?</think>', '', raw_text, flags=re.DOTALL)
        
        # 2. Extract content between ```json and ```
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', clean_text, re.DOTALL)
        if json_match:
            clean_text = json_match.group(1)
        else:
            # 3. Fallback: Find the first '{' and last '}'
            brace_match = re.search(r'(\{.*\})', clean_text, re.DOTALL)
            if brace_match:
                clean_text = brace_match.group(1)

        # 4. Parse and return
        return json.loads(clean_text)
    except Exception as e:
        logger.error(f"[UTILS] JSON Parse Error: {e} | Raw Snippet: {raw_text[:100]}...")
        return {}

def clean_llm_sql(raw_text: str) -> str:
    """
    Extracts pure SQL. 
    Removes <think> blocks, markdown code fences, and 'sql' labels.
    """
    # 1. Remove DeepSeek/Reasoning <think> blocks
    clean_text = re.sub(r'<think>.*?</think>', '', raw_text, flags=re.DOTALL)
    
    # 2. Extract content between ```sql and ```
    sql_match = re.search(r'```(?:sql)?\s*(.*?)\s*```', clean_text, re.DOTALL)
    if sql_match:
        sql = sql_match.group(1).strip()
    else:
        # 3. Fallback: Remove any backticks and take the raw text
        sql = clean_text.replace('```', '').strip()
    
    # 4. Final safety: remove 'sql' word if it appeared right at the start
    if sql.lower().startswith('sql'):
        sql = sql[3:].strip()

    return sql


def format_enriched_schema_for_prompt(enriched_schema_dict: dict) -> str:
    """
    Render the enriched schema dict into a readable tabular format for LLM prompts.

    Input format (from MapperStore.get_enriched_schema):
    {
      "zvsdinvdetail": {
        "business_name": "CUSTOMER_INVOICE_DETAILS",
        "domain": "O2C",
        "description": "...",
        "columns": [
          {"column": "totalinvoiceamountdc", "business_name": "Total Invoice Amount (DC)", "value_examples": []}
        ]
      }
    }

    Output (human-readable for LLM):
    Table: "zvsdinvdetail" (CUSTOMER_INVOICE_DETAILS - O2C)
      - totalinvoiceamountdc   | Total Invoice Amount (DC)
      - wbsuserstatuscode      | WBS Status  [E0001=Opportunity Created, E0002=...]
    """
    lines = []
    for table, meta in enriched_schema_dict.items():
        biz_name = meta.get("business_name", table.upper())
        domain = meta.get("domain", "")
        desc = meta.get("description", "")
        header = f'Table: "{table}" ({biz_name}'
        if domain:
            header += f" - {domain}"
        header += ")"
        if desc:
            header += f"\n  -- {desc[:120]}"
        lines.append(header)
        for col_meta in meta.get("columns", []):
            col = col_meta.get("column", "")
            col_biz = col_meta.get("business_name", col)
            value_examples = col_meta.get("value_examples", [])
            line = f'  - {col:<40} | {col_biz}'
            if value_examples:
                # Show up to 4 examples inline
                shown = value_examples[:4]
                examples_str = ", ".join(f"{v['code']}={v['label']}" for v in shown)
                if len(value_examples) > 4:
                    examples_str += f", ... ({len(value_examples)} total)"
                line += f"  [{examples_str}]"
            lines.append(line)
        lines.append("")  # blank line between tables
    return "\n".join(lines)