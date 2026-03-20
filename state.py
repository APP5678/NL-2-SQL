"""Simplified and corrected state for NL-to-SQL workflow."""

from typing import Optional, TypedDict, List, Dict, Any

class AgentState(TypedDict):
    """
    State that flows through the agent graph.
    Every node MUST return a dictionary with these keys to update the state.
    """
    # Input
    question: str

    # Mapper Outputs
    domain: str
    selected_skills: List[str]    # skill.*.md files — reasoning rules (loaded by Mapper, Planner)
    selected_knowledge: List[str] # sap.*.md files — reference facts (loaded by Planner, Coder)
    selected_tables: List[str]

    # Normalizer output
    normalized_question: str  # question after word substitution

    # Query Analyzer output
    query_valid: bool         # True if the query is a valid SAP data question
    domain_hint: str          # optional early domain guess from analyzer

    # Planning & Schema
    plan: Dict[str, Any]
    schema_dict: Dict[str, Any]
    relationships: List[Dict[str, Any]]
    enriched_schema_dict: Dict[str, Any]  # schema with business names + value examples

    # SQL Generation
    sql: str

    # Execution
    success: bool
    results: Optional[Dict[str, Any]] # Stores {'columns': [], 'rows': [], 'total': 0}
    error: str
    error_feedback: str  # Critical for the Coder to fix mistakes

    # Validator output
    validation_passed: bool
    validation_error: str

    # Retry control
    retry_count: int