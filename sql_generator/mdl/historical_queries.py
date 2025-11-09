"""
Historical Queries Indexing
Manages indexing of historical question-SQL pairs for semantic search
"""

import logging
import os
import json
import uuid
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

from .chunker import Chunk, ChunkType
from .store import ChunkStore

logger = logging.getLogger("sql_generator")


@dataclass
class HistoricalQuery:
    id: str
    question: str = ""
    sql: str = ""
    variations: List[str] = field(default_factory=list)
    tables_used: List[str] = field(default_factory=list)
    category: str = ""
    popularity: int = 0
    last_used: str = ""
    confidence: float = 0.0


class HistoricalQueriesConverter:
    """
    Converts historical queries to document chunks
    """

    def convert_to_chunks(self, queries: List[HistoricalQuery], project_id: str = "") -> List[Chunk]:
        """Convert historical queries to chunks"""
        chunks = []

        for query in queries:
            # Create main chunk from primary question
            main_chunk = Chunk(
                id=f"hist_{query.id}",
                type=ChunkType.HISTORICAL_QUERY,  # Use dedicated HISTORICAL_QUERY type
                content=f"Query: {query.question}\nSQL: {query.sql}",
                metadata={
                    "query_id": query.id,
                    "sql": query.sql,
                    "tables_used": query.tables_used,
                    "category": query.category,
                    "popularity": query.popularity,
                    "confidence": query.confidence,
                    "type": "historical_query",
                    "project_id": project_id,
                }
            )
            chunks.append(main_chunk)

            # Create chunks for variations
            for i, variation in enumerate(query.variations):
                variation_chunk = Chunk(
                    id=f"hist_{query.id}_var_{i}",
                    type=ChunkType.HISTORICAL_QUERY,  # Use HISTORICAL_QUERY for variations too
                    content=f"Query: {variation}\nSQL: {query.sql}",
                    metadata={
                        "query_id": query.id,
                        "sql": query.sql,
                        "tables_used": query.tables_used,
                        "category": query.category,
                        "popularity": query.popularity,
                        "confidence": query.confidence,
                        "type": "historical_query_variation",
                        "variation_index": i,
                        "project_id": project_id,
                    }
                )
                chunks.append(variation_chunk)

        return chunks


class HistoricalQueriesIndexer:
    """
    Indexes historical queries for semantic search and retrieval
    """

    def __init__(self, store: ChunkStore, queries_file: str = "data/historical_queries.json"):
        self.store = store
        self.queries_file = queries_file
        self.converter = HistoricalQueriesConverter()
        # Import here to avoid circular dependency
        from .retrieval import ChunkRetrieval
        self.retrieval = ChunkRetrieval(store)

    def index_queries(self, project_id: str = "") -> Dict[str, Any]:
        """
        Index historical queries from file
        """
        logger.info("Starting historical queries indexing...")

        # Load queries
        queries = self._load_historical_queries()

        if not queries:
            logger.warning("No historical queries to index")
            return {"status": "no_queries"}

        # Convert to chunks
        chunks = self.converter.convert_to_chunks(queries, project_id)

        # Generate embeddings
        contents = [chunk.content for chunk in chunks]
        embeddings = self.retrieval.encoder.encode(contents)

        # Store chunks with embeddings
        self.store.store_chunks(chunks, embeddings)

        logger.info(f"Indexed {len(chunks)} historical query chunks")

        return {
            "status": "success",
            "queries_indexed": len(queries),
            "chunks_created": len(chunks)
        }

    def _load_historical_queries(self) -> List[HistoricalQuery]:
        """Load historical queries from JSON file"""
        if not os.path.exists(self.queries_file):
            logger.warning(f"Historical queries file not found: {self.queries_file}")
            return []

        try:
            with open(self.queries_file, "r", encoding="utf-8") as file:
                data = json.load(file)

            queries = []
            for query_data in data.get("queries", []):
                query = HistoricalQuery(**query_data)
                queries.append(query)

            logger.info(f"Loaded {len(queries)} historical queries")
            return queries
        except Exception as e:
            logger.error(f"Error loading historical queries file: {e}")
            return []