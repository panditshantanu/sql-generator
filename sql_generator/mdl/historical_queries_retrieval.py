"""
Historical Queries Retrieval
Retrieves relevant historical queries for semantic search
"""

import logging
from typing import Any, Dict, List, Optional

from .store import ChunkStore
from .retrieval import ChunkRetrieval

logger = logging.getLogger("sql_generator")


class HistoricalQueriesRetrieval:
    """
    Retrieves relevant historical queries based on semantic similarity
    """

    def __init__(self, store: ChunkStore, retrieval: ChunkRetrieval):
        self.store = store
        self.retrieval = retrieval

    def search_historical_queries(
        self,
        query: str,
        limit: int = 5,
        category: Optional[str] = None,
        min_popularity: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant historical queries
        """
        # Search for chunks with historical query metadata
        all_results = self.retrieval.search(query, limit=limit * 2)  # Get more results to filter

        # Filter for historical queries only
        historical_results = []
        for result in all_results:
            if result.get("metadata", {}).get("type") == "historical_query":
                # Apply additional filters
                if category and result["metadata"].get("category") != category:
                    continue
                if result["metadata"].get("popularity", 0) < min_popularity:
                    continue

                historical_results.append(result)

                if len(historical_results) >= limit:
                    break

        logger.info(f"Found {len(historical_results)} relevant historical queries for: '{query}'")
        return historical_results

    def get_exact_match(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Try to find an exact match for the query
        """
        results = self.search_historical_queries(query, limit=10)

        # Look for exact or very close matches
        for result in results:
            query_content = result.get("content", "").lower()
            search_query = query.lower()

            # Check if it's a close match
            if search_query in query_content or query_content in search_query:
                logger.info(f"Found exact/near match for query: '{query}'")
                return result

        return None

    def get_popular_queries(self, category: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get most popular historical queries
        """
        # This is a simplified implementation
        # In a full system, we'd have a way to rank by popularity
        all_historical = self._get_all_historical_queries()

        # Sort by popularity
        sorted_queries = sorted(
            all_historical,
            key=lambda x: x.get("metadata", {}).get("popularity", 0),
            reverse=True
        )

        # Filter by category if specified
        if category:
            sorted_queries = [
                q for q in sorted_queries
                if q.get("metadata", {}).get("category") == category
            ]

        return sorted_queries[:limit]

    def get_queries_by_tables(self, table_names: List[str], limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get historical queries that use specific tables
        """
        all_historical = self._get_all_historical_queries()

        matching_queries = []
        for query in all_historical:
            tables_used = query.get("metadata", {}).get("tables_used", [])
            if any(table in tables_used for table in table_names):
                matching_queries.append(query)

        logger.info(f"Found {len(matching_queries)} queries using tables: {table_names}")
        return matching_queries[:limit]

    def _get_all_historical_queries(self) -> List[Dict[str, Any]]:
        """
        Get all historical query chunks (simplified implementation)
        """
        # In a real implementation, we'd query the vector store
        # For now, return empty list as we haven't indexed anything yet
        return []

    def get_query_suggestions(self, partial_query: str, limit: int = 5) -> List[str]:
        """
        Get query completion suggestions based on historical queries
        """
        results = self.search_historical_queries(partial_query, limit=limit * 2)

        suggestions = []
        for result in results:
            content = result.get("content", "")
            # Extract just the question part
            if "Query: " in content:
                question = content.split("Query: ")[1].split("\n")[0]
                if question not in suggestions:
                    suggestions.append(question)

        return suggestions[:limit]

    def get_similar_queries(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Find queries similar to the given one
        """
        return self.search_historical_queries(query, limit=limit)