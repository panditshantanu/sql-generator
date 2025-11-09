"""
SQL Pairs - Index curated few-shot SQL examples for LLM prompt construction
"""

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, List, Optional

from .store import ChunkStore
from .chunker import Chunk, ChunkType

logger = logging.getLogger(__name__)


@dataclass
class SqlPair:
    """
    A curated question-SQL pair for few-shot learning
    """
    id: str
    question: str
    sql: str
    reasoning: str = ""
    difficulty: str = "medium"  # easy, medium, hard
    tables: List[str] = field(default_factory=list)
    concepts: List[str] = field(default_factory=list)


class SqlPairsConverter:
    """
    Converts SQL pairs to chunks for vector storage
    """

    def convert_to_chunks(self, sql_pairs: List[SqlPair], project_id: str = "") -> List[Chunk]:
        """
        Convert SQL pairs to searchable chunks
        Each pair becomes a chunk with the question as content
        """
        chunks = []

        for pair in sql_pairs:
            # Create chunk with question as content (for semantic search)
            chunk_content = self._build_chunk_content(pair)

            chunk = Chunk(
                id=f"sqlpair.{pair.id}",
                type=ChunkType.SQL_PAIR,  # Use dedicated SQL_PAIR type
                content=chunk_content,
                metadata={
                    "sql_pair_id": pair.id,
                    "question": pair.question,
                    "sql": pair.sql,
                    "reasoning": pair.reasoning,
                    "difficulty": pair.difficulty,
                    "tables": pair.tables,
                    "concepts": pair.concepts,
                    "project_id": project_id,
                    "type": "sql_pair"
                }
            )
            chunks.append(chunk)

        return chunks

    def _build_chunk_content(self, pair: SqlPair) -> str:
        """
        Build searchable content for the SQL pair
        Includes question, concepts, and tables for better matching
        """
        content_parts = [
            f"Question: {pair.question}",
            f"SQL Concepts: {', '.join(pair.concepts)}" if pair.concepts else "",
            f"Tables Used: {', '.join(pair.tables)}" if pair.tables else "",
        ]

        return " ".join(filter(None, content_parts))


class SqlPairsIndexer:
    """
    Indexes SQL pairs for retrieval during SQL generation
    """

    def __init__(self, store: ChunkStore, sql_pairs_file: str = "data/sql_pairs.json"):
        self.store = store
        self.sql_pairs_file = sql_pairs_file
        self.converter = SqlPairsConverter()
        # Import here to avoid circular dependency
        from .retrieval import ChunkRetrieval
        self.retrieval = ChunkRetrieval(store)

    def index_pairs(self, project_id: str = "") -> Dict[str, Any]:
        """
        Index SQL pairs from file
        """
        logger.info("Starting SQL pairs indexing...")

        # Load SQL pairs
        sql_pairs = self._load_sql_pairs()

        if not sql_pairs:
            logger.warning("No SQL pairs to index")
            return {"status": "no_pairs"}

        # Convert to chunks
        chunks = self.converter.convert_to_chunks(sql_pairs, project_id)

        # Generate embeddings
        contents = [chunk.content for chunk in chunks]
        embeddings = self.retrieval.encoder.encode(contents)

        # Store chunks with embeddings
        self.store.store_chunks(chunks, embeddings)

        logger.info(f"Indexed {len(chunks)} SQL pair chunks")

        return {
            "status": "success",
            "pairs_indexed": len(sql_pairs),
            "chunks_created": len(chunks)
        }

    def _load_sql_pairs(self) -> List[SqlPair]:
        """Load SQL pairs from JSON file"""
        if not os.path.exists(self.sql_pairs_file):
            logger.warning(f"SQL pairs file not found: {self.sql_pairs_file}")
            return []

        try:
            with open(self.sql_pairs_file, "r", encoding="utf-8") as file:
                data = json.load(file)

            sql_pairs = []
            for pair_data in data.get("sql_pairs", []):
                pair = SqlPair(**pair_data)
                sql_pairs.append(pair)

            logger.info(f"Loaded {len(sql_pairs)} SQL pairs")
            return sql_pairs
        except Exception as e:
            logger.error(f"Error loading SQL pairs file: {e}")
            return []


def load_sql_pairs(file_path: str) -> List[SqlPair]:
    """
    Helper function to load SQL pairs from a JSON file
    """
    if not os.path.exists(file_path):
        return []

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return [SqlPair(**pair) for pair in data.get("sql_pairs", [])]
