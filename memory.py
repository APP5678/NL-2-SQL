"""
Memory module for caching expensive operations across agent invocations.

Provides session-level caching for:
- Database schema
- Skill file contents
- Query history (for context)
"""

import os
from typing import Optional


class SessionMemory:
    """Singleton cache for session-level data."""

    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not SessionMemory._initialized:
            self._schema_cache: Optional[tuple] = None
            self._skill_cache: dict[str, str] = {}
            self._query_history: list[dict] = []
            self._mapper_store = None  # MapperStore instance (typed as Any to avoid circular import)
            SessionMemory._initialized = True

    def get_schema(self) -> Optional[tuple]:
        """Get cached schema (schema_dict, relationships)."""
        return self._schema_cache

    def set_schema(self, schema_dict: dict, relationships: list):
        """Cache schema."""
        self._schema_cache = (schema_dict, relationships)

    def get_skill(self, skill_path: str) -> Optional[str]:
        """Get cached skill file content."""
        return self._skill_cache.get(skill_path)

    def set_skill(self, skill_path: str, content: str):
        """Cache skill file content."""
        self._skill_cache[skill_path] = content

    def load_skill(self, skill_path: str) -> str:
        """Load skill file with caching."""
        # Check cache first
        cached = self.get_skill(skill_path)
        if cached is not None:
            return cached

        # Load from disk
        if os.path.exists(skill_path):
            with open(skill_path, "r") as f:
                content = f.read()
            self.set_skill(skill_path, content)
            return content

        return ""

    def get_mapper_store(self):
        """Get the cached MapperStore instance (or None if not loaded yet)."""
        return self._mapper_store

    def set_mapper_store(self, store) -> None:
        """Cache the MapperStore instance."""
        self._mapper_store = store

    def add_query(self, question: str, sql: str, success: bool):
        """Add query to history for context."""
        self._query_history.append({
            "question": question,
            "sql": sql,
            "success": success,
        })
        # Keep last 10 queries
        if len(self._query_history) > 10:
            self._query_history.pop(0)

    def get_query_history(self) -> list[dict]:
        """Get recent query history."""
        return self._query_history.copy()

    def clear(self):
        """Clear all cached data."""
        self._schema_cache = None
        self._skill_cache.clear()
        self._query_history.clear()
        self._mapper_store = None


# Global singleton instance
memory = SessionMemory()
