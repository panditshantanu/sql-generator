"""
MDL Processor - Main orchestrator for schema processing
Simple, clean interface for processing MDL files
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

from .chunker import DDLChunker, Chunk
from .store import ChunkStore
from .retrieval import ChunkRetrieval
from .historical_queries import HistoricalQueriesIndexer
from .historical_queries_retrieval import HistoricalQueriesRetrieval
from .sql_pairs import SqlPairsIndexer
from .sql_pairs_retrieval import SqlPairsRetrieval


class MDLProcessor:
    """
    Main processor for MDL files with semantic chunking
    """

    def __init__(self, schema_dir: str):
        """
        Initialize processor for a specific schema

        Args:
            schema_dir: Path to the schema directory containing mdl.json, historical_queries.json, etc.
        """
        self.schema_dir = Path(schema_dir)
        self.logger = logging.getLogger(__name__)

        # Schema-specific paths
        chunks_dir = self.schema_dir / "chunks"
        historical_queries_file = self.schema_dir / "historical_queries.json"
        sql_pairs_file = self.schema_dir / "sql_pairs.json"

        # Initialize components
        self.chunker = DDLChunker()
        self.store = ChunkStore(str(chunks_dir))
        self.retrieval = ChunkRetrieval(self.store)

        # Initialize historical queries components
        self.historical_indexer = HistoricalQueriesIndexer(self.store, str(historical_queries_file))
        self.historical_retrieval = HistoricalQueriesRetrieval(self.store, self.retrieval)

        # Initialize SQL pairs components
        self.sql_pairs_indexer = SqlPairsIndexer(self.store, str(sql_pairs_file))
        self.sql_pairs_retrieval = SqlPairsRetrieval(self.store, self.retrieval)

    def process_mdl_file(self, mdl_path: Optional[str] = None) -> None:
        """
        Process an MDL file: chunk it and store the chunks

        Args:
            mdl_path: Path to MDL file. If None, uses schema's mdl.json
        """
        if mdl_path is None:
            mdl_path = self.schema_dir / "mdl.json"
        else:
            mdl_path = Path(mdl_path)

        if not mdl_path.exists():
            raise FileNotFoundError(f"MDL file not found: {mdl_path}")

        self.logger.info(f"Processing MDL file: {mdl_path}")

        # Load MDL
        with open(mdl_path, 'r', encoding='utf-8') as f:
            mdl_data = json.load(f)

        # Chunk the MDL
        chunks = self.chunker.chunk_mdl(mdl_data)
        self.logger.info(f"Created {len(chunks)} chunks")

        # Generate embeddings
        contents = [chunk.content for chunk in chunks]
        embeddings = self.retrieval.encoder.encode(contents)

        # Store chunks
        self.store.store_chunks(chunks, embeddings)

        self.logger.info("MDL processing complete")

    def process_schema(self) -> Dict[str, Any]:
        """
        Process the complete schema: MDL file, historical queries, and SQL pairs
        """
        results = {}

        # Process MDL file
        try:
            self.process_mdl_file()
            results["mdl_processed"] = True
        except Exception as e:
            self.logger.error(f"Failed to process MDL: {e}")
            results["mdl_processed"] = False
            results["mdl_error"] = str(e)

        # Index historical queries
        try:
            hist_result = self.index_historical_queries()
            results["historical_queries_indexed"] = True
            results["historical_stats"] = hist_result
        except Exception as e:
            self.logger.error(f"Failed to index historical queries: {e}")
            results["historical_queries_indexed"] = False
            results["historical_error"] = str(e)

        # Index SQL pairs
        try:
            pairs_result = self.index_sql_pairs()
            results["sql_pairs_indexed"] = True
            results["sql_pairs_stats"] = pairs_result
        except Exception as e:
            self.logger.error(f"Failed to index SQL pairs: {e}")
            results["sql_pairs_indexed"] = False
            results["sql_pairs_error"] = str(e)

        return results
        """
        Process MDL data directly
        """
        # Chunk the MDL
        chunks = self.chunker.chunk_mdl(mdl_data)

        # Generate embeddings
        contents = [chunk.content for chunk in chunks]
        embeddings = self.retrieval.encoder.encode(contents)

        # Store chunks
        self.store.store_chunks(chunks, embeddings)

    def search(self, query: str) -> Dict[str, Any]:
        """
        Search across all chunks
        """
        return self.retrieval.contextual_search(query)

    def find_tables(self, query: str) -> List[Dict[str, Any]]:
        """Find relevant tables"""
        return self.retrieval.find_tables(query)

    def find_columns(self, query: str) -> List[Dict[str, Any]]:
        """Find relevant columns"""
        return self.retrieval.find_columns(query)

    def get_table_info(self, table_name: str) -> Optional[Dict[str, Any]]:
        """Get complete table information"""
        return self.retrieval.get_table_info(table_name)

    def get_related_tables(self, table_name: str) -> List[Dict[str, Any]]:
        """Get tables related to the given table"""
        return self.retrieval.get_related_tables(table_name)

    def clear_store(self) -> None:
        """Clear all stored chunks"""
        self.store.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get storage statistics"""
        total_chunks = self.store.count()

        # Count by type
        type_counts = {}
        for chunk_type in ["TABLE", "TABLE_SCHEMA", "TABLE_COLUMNS", "RELATIONSHIP", "METRIC"]:
            chunks = self.store.get_chunks_by_type(chunk_type)
            type_counts[chunk_type] = len(chunks)

        return {
            "total_chunks": total_chunks,
            "chunks_by_type": type_counts
        }

    # Historical Queries Methods
    def index_historical_queries(self, project_id: str = "") -> Dict[str, Any]:
        """Index historical queries from file"""
        return self.historical_indexer.index_queries(project_id)

    def search_historical_queries(
        self,
        query: str,
        limit: int = 5,
        category: Optional[str] = None,
        min_popularity: int = 0
    ) -> List[Dict[str, Any]]:
        """Search for relevant historical queries"""
        return self.historical_retrieval.search_historical_queries(query, limit, category, min_popularity)

    def get_exact_historical_match(self, query: str) -> Optional[Dict[str, Any]]:
        """Try to find an exact match in historical queries"""
        return self.historical_retrieval.get_exact_match(query)

    def get_popular_historical_queries(self, category: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most popular historical queries"""
        return self.historical_retrieval.get_popular_queries(category, limit)

    def get_historical_queries_by_tables(self, table_names: List[str], limit: int = 10) -> List[Dict[str, Any]]:
        """Get historical queries that use specific tables"""
        return self.historical_retrieval.get_queries_by_tables(table_names, limit)

    def get_query_suggestions(self, partial_query: str, limit: int = 5) -> List[str]:
        """Get query completion suggestions"""
        return self.historical_retrieval.get_query_suggestions(partial_query, limit)

    # SQL Pairs Methods
    def index_sql_pairs(self, project_id: str = "") -> Dict[str, Any]:
        """Index SQL pairs (few-shot examples) from file"""
        return self.sql_pairs_indexer.index_pairs(project_id)

    def get_relevant_examples(
        self,
        query: str,
        limit: int = 3,
        difficulty: Optional[str] = None,
        concepts: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Get relevant SQL pair examples for few-shot learning"""
        return self.sql_pairs_retrieval.get_relevant_examples(query, limit, difficulty, concepts)

    def get_examples_by_tables(self, table_names: List[str], limit: int = 3) -> List[Dict[str, Any]]:
        """Get SQL pair examples that use specific tables"""
        return self.sql_pairs_retrieval.get_examples_by_tables(table_names, limit)

    def get_examples_by_difficulty(self, difficulty: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Get SQL pair examples by difficulty level"""
        return self.sql_pairs_retrieval.get_examples_by_difficulty(difficulty, limit)

    def get_examples_by_concepts(self, concepts: List[str], limit: int = 3) -> List[Dict[str, Any]]:
        """Get SQL pair examples demonstrating specific SQL concepts"""
        return self.sql_pairs_retrieval.get_examples_by_concepts(concepts, limit)

    def get_all_sql_examples(self) -> List[Dict[str, Any]]:
        """Get all available SQL pair examples"""
        return self.sql_pairs_retrieval.get_all_examples()

    # DB Schema Retrieval Methods
    def get_table_ddls_from_query(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """
        Complete DB Schema Retrieval workflow with semantic search
        
        Steps:
        1. Embed user query
        2. Semantic search for relevant tables
        3. Retrieve TABLE_SCHEMA chunks
        4. Build full DDL strings
        
        Args:
            query: User's natural language query
            limit: Maximum number of tables to retrieve
            
        Returns:
            Dict with table_names, table_ddls, tables, schemas
        """
        return self.retrieval.get_table_ddls_from_query(query, limit)

    def get_ddls_for_tables(self, table_names: List[str]) -> List[str]:
        """
        Get DDL strings for specific tables
        
        Args:
            table_names: List of table names
            
        Returns:
            List of DDL strings
        """
        return self.retrieval.get_ddls_for_tables(table_names)

    async def prune_columns(
        self,
        query: str,
        table_ddls: List[str],
        llm_provider,
        table_names: Optional[List[str]] = None
    ) -> List[str]:
        """
        Use LLM to prune columns to only those relevant for the query
        Intelligent column selection to reduce token usage
        
        Args:
            query: User's natural language query
            table_ddls: List of full DDL strings
            llm_provider: LLM provider instance
            table_names: Optional list of table names
            
        Returns:
            List of pruned DDL strings
        """
        return await self.retrieval.prune_columns(query, table_ddls, llm_provider, table_names)

    def prune_columns_sync(
        self,
        query: str,
        table_ddls: List[str],
        llm_provider,
        table_names: Optional[List[str]] = None
    ) -> List[str]:
        """
        Synchronous version of prune_columns
        
        Args:
            query: User's natural language query
            table_ddls: List of full DDL strings
            llm_provider: LLM provider instance
            table_names: Optional list of table names
            
        Returns:
            List of pruned DDL strings
        """
        return self.retrieval.prune_columns_sync(query, table_ddls, llm_provider, table_names)