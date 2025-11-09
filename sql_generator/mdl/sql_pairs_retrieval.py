"""
SQL Pairs Retrieval - Retrieve relevant few-shot examples for SQL generation
"""

import json
import logging
from typing import List, Dict, Any, Optional

from .store import ChunkStore
from .retrieval import ChunkRetrieval
from .sql_pairs import SqlPair

logger = logging.getLogger(__name__)


class SqlPairsRetrieval:
    """
    Retrieves relevant SQL pairs for use as few-shot examples in LLM prompts
    """

    def __init__(self, store: ChunkStore, retrieval: ChunkRetrieval):
        self.store = store
        self.retrieval = retrieval

    def get_relevant_examples(
        self,
        query: str,
        limit: int = 3,
        difficulty: Optional[str] = None,
        concepts: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get relevant SQL pair examples for a given query

        Args:
            query: The user's natural language question
            limit: Maximum number of examples to return (default: 3 for few-shot)
            difficulty: Filter by difficulty (easy, medium, hard)
            concepts: Filter by SQL concepts (e.g., ['JOIN', 'GROUP BY'])

        Returns:
            List of SQL pair examples with question, SQL, and reasoning
        """
        # Search for similar questions in SQL pairs (using generic search)
        # Note: SQL pairs are stored with type="sql_pair" in metadata
        results = self.retrieval.search(query, limit=limit * 2)

        # Filter to only SQL pairs
        results = [r for r in results if r.get("metadata", {}).get("type") == "sql_pair"]

        # Filter by difficulty if specified
        if difficulty:
            results = [r for r in results if r.get("metadata", {}).get("difficulty") == difficulty]

        # Filter by concepts if specified
        if concepts:
            results = [
                r for r in results
                if any(concept in r.get("metadata", {}).get("concepts", []) for concept in concepts)
            ]

        # Limit results
        results = results[:limit]

        # Format as few-shot examples
        examples = []
        for result in results:
            metadata = result.get("metadata", {})
            
            # Parse JSON-serialized lists
            import json
            concepts = metadata.get("concepts", [])
            if isinstance(concepts, str):
                try:
                    concepts = json.loads(concepts)
                except:
                    concepts = []
            
            tables = metadata.get("tables", [])
            if isinstance(tables, str):
                try:
                    tables = json.loads(tables)
                except:
                    tables = []
            
            examples.append({
                "id": metadata.get("sql_pair_id", ""),
                "question": metadata.get("question", ""),
                "sql": metadata.get("sql", ""),
                "reasoning": metadata.get("reasoning", ""),
                "difficulty": metadata.get("difficulty", ""),
                "tables": tables,
                "concepts": concepts,
                "similarity": result.get("similarity", 0.0)
            })

        logger.info(f"Retrieved {len(examples)} SQL pair examples for query: '{query[:50]}...'")
        return examples

    def get_examples_by_tables(
        self,
        table_names: List[str],
        limit: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Get SQL pair examples that use specific tables

        Args:
            table_names: List of table names to match
            limit: Maximum number of examples to return

        Returns:
            List of SQL pair examples using those tables
        """
        # Get all SQL pair chunks
        all_chunks = self.store.get_chunks_by_type("sql_pair")

        # Filter by tables
        matching_examples = []
        for chunk_data in all_chunks:
            metadata = chunk_data.get("metadata", {})
            chunk_tables = metadata.get("tables", [])
            
            # Parse if JSON string
            if isinstance(chunk_tables, str):
                try:
                    chunk_tables = json.loads(chunk_tables)
                except:
                    chunk_tables = []

            # Check if any of the requested tables are used in this example
            if any(table in chunk_tables for table in table_names):
                concepts = metadata.get("concepts", [])
                if isinstance(concepts, str):
                    try:
                        concepts = json.loads(concepts)
                    except:
                        concepts = []
                
                matching_examples.append({
                    "id": metadata.get("sql_pair_id", ""),
                    "question": metadata.get("question", ""),
                    "sql": metadata.get("sql", ""),
                    "reasoning": metadata.get("reasoning", ""),
                    "difficulty": metadata.get("difficulty", ""),
                    "tables": chunk_tables,
                    "concepts": concepts
                })

        # Sort by number of matching tables (more matches = more relevant)
        matching_examples.sort(
            key=lambda x: sum(1 for t in table_names if t in x["tables"]),
            reverse=True
        )

        return matching_examples[:limit]

    def get_examples_by_difficulty(
        self,
        difficulty: str,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get SQL pair examples filtered by difficulty level

        Args:
            difficulty: Difficulty level (easy, medium, hard)
            limit: Maximum number of examples to return

        Returns:
            List of SQL pair examples at the specified difficulty
        """
        # Get all SQL pair chunks
        all_chunks = self.store.get_chunks_by_type("sql_pair")

        # Filter by difficulty
        filtered_examples = []
        for chunk_data in all_chunks:
            metadata = chunk_data.get("metadata", {})
            if metadata.get("difficulty") == difficulty:
                filtered_examples.append({
                    "id": metadata.get("sql_pair_id", ""),
                    "question": metadata.get("question", ""),
                    "sql": metadata.get("sql", ""),
                    "reasoning": metadata.get("reasoning", ""),
                    "difficulty": metadata.get("difficulty", ""),
                    "tables": metadata.get("tables", []),
                    "concepts": metadata.get("concepts", [])
                })

        return filtered_examples[:limit]

    def get_examples_by_concepts(
        self,
        concepts: List[str],
        limit: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Get SQL pair examples that demonstrate specific SQL concepts

        Args:
            concepts: List of SQL concepts (e.g., ['JOIN', 'GROUP BY', 'HAVING'])
            limit: Maximum number of examples to return

        Returns:
            List of SQL pair examples demonstrating those concepts
        """
        # Get all SQL pair chunks
        all_chunks = self.store.get_chunks_by_type("sql_pair")

        # Filter by concepts
        matching_examples = []
        for chunk_data in all_chunks:
            metadata = chunk_data.get("metadata", {})
            example_concepts = metadata.get("concepts", [])

            # Check if any of the requested concepts are in this example
            if any(concept in example_concepts for concept in concepts):
                matching_examples.append({
                    "id": metadata.get("sql_pair_id", ""),
                    "question": metadata.get("question", ""),
                    "sql": metadata.get("sql", ""),
                    "reasoning": metadata.get("reasoning", ""),
                    "difficulty": metadata.get("difficulty", ""),
                    "tables": metadata.get("tables", []),
                    "concepts": example_concepts,
                    "matching_concepts": [c for c in concepts if c in example_concepts]
                })

        # Sort by number of matching concepts
        matching_examples.sort(
            key=lambda x: len(x.get("matching_concepts", [])),
            reverse=True
        )

        return matching_examples[:limit]

    def get_all_examples(self) -> List[Dict[str, Any]]:
        """
        Get all available SQL pair examples

        Returns:
            List of all SQL pair examples
        """
        all_chunks = self.store.get_chunks_by_type("sql_pair")

        examples = []
        for chunk_data in all_chunks:
            metadata = chunk_data.get("metadata", {})
            examples.append({
                "id": metadata.get("sql_pair_id", ""),
                "question": metadata.get("question", ""),
                "sql": metadata.get("sql", ""),
                "reasoning": metadata.get("reasoning", ""),
                "difficulty": metadata.get("difficulty", ""),
                "tables": metadata.get("tables", []),
                "concepts": metadata.get("concepts", [])
            })

        return examples
