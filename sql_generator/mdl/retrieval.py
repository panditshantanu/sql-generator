"""
Retrieval System for MDL Chunks
Intelligent search across document chunks
"""

import json
import logging
from typing import List, Dict, Any, Optional
import numpy as np

try:
    from sentence_transformers import SentenceTransformer
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

from .store import ChunkStore
from .chunker import ChunkType


class ChunkRetrieval:
    """
    Retrieves relevant information from MDL chunks
    """

    def __init__(self, store: ChunkStore, model_name: str = "all-MiniLM-L6-v2"):
        if not HAS_TRANSFORMERS:
            raise ImportError("Install sentence-transformers: pip install sentence-transformers")

        self.store = store
        self.encoder = SentenceTransformer(model_name)
        self.logger = logging.getLogger(__name__)

    def search(self, query: str, chunk_types: Optional[List[str]] = None,
               limit: int = 10, similarity_threshold: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Search for relevant chunks
        
        Args:
            query: Search query string
            chunk_types: Filter by chunk types
            limit: Maximum number of results
            similarity_threshold: Minimum similarity score (0-1). Results below this are filtered out.
        """
        # Encode query
        query_embedding = self.encoder.encode(query)

        # Search chunks
        results = self.store.search_chunks(query_embedding, chunk_types, limit)

        # Sort by similarity
        results.sort(key=lambda x: x["similarity"], reverse=True)

        # Apply similarity threshold filter if specified
        if similarity_threshold is not None:
            results = [r for r in results if r["similarity"] >= similarity_threshold]

        return results

    def find_tables(self, query: str, limit: int = 5, similarity_threshold: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Find relevant tables
        
        Args:
            query: Search query
            limit: Maximum number of tables
            similarity_threshold: Minimum similarity score to include table
        """
        return self.search(query, [ChunkType.TABLE.value], limit, similarity_threshold)

    def find_columns(self, query: str, limit: int = 10, similarity_threshold: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Find relevant columns
        
        Args:
            query: Search query
            limit: Maximum number of columns
            similarity_threshold: Minimum similarity score
        """
        return self.search(query, [ChunkType.TABLE_COLUMNS.value], limit, similarity_threshold)

    def find_relationships(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find relevant relationships"""
        return self.search(query, [ChunkType.RELATIONSHIP.value], limit)

    def find_metrics(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Find relevant metrics"""
        return self.search(query, [ChunkType.METRIC.value], limit)

    def get_table_info(self, table_name: str) -> Optional[Dict[str, Any]]:
        """Get complete information about a table"""
        # Get table overview
        table_chunk = self.store.get_chunk(f"table.{table_name}")
        if not table_chunk:
            return None

        # Get table schema
        schema_chunk = self.store.get_chunk(f"schema.{table_name}")

        # Get columns
        columns = self.store.get_chunks_by_type(ChunkType.TABLE_COLUMNS.value)
        table_columns = [c for c in columns if c["metadata"].get("table") == table_name]

        return {
            "overview": table_chunk,
            "schema": schema_chunk,
            "columns": table_columns
        }

    def get_related_tables(self, table_name: str) -> List[Dict[str, Any]]:
        """Find tables related to the given table"""
        relationships = self.store.get_chunks_by_type(ChunkType.RELATIONSHIP.value)

        related = []
        for rel in relationships:
            meta = rel["metadata"]
            if meta.get("from_table") == table_name or meta.get("to_table") == table_name:
                related.append(rel)

        return related

    def contextual_search(self, query: str) -> Dict[str, Any]:
        """
        Perform contextual search returning structured results
        """
        # Search across all chunk types
        all_results = self.search(query, limit=20)

        # Organize by type
        organized = {
            "tables": [],
            "columns": [],
            "relationships": [],
            "metrics": [],
            "schemas": []
        }

        for result in all_results:
            chunk_type = result["chunk_type"]
            if chunk_type == ChunkType.TABLE.value:
                organized["tables"].append(result)
            elif chunk_type == ChunkType.TABLE_COLUMNS.value:
                organized["columns"].append(result)
            elif chunk_type == ChunkType.RELATIONSHIP.value:
                organized["relationships"].append(result)
            elif chunk_type == ChunkType.METRIC.value:
                organized["metrics"].append(result)
            elif chunk_type == ChunkType.TABLE_SCHEMA.value:
                organized["schemas"].append(result)

        return organized

    def get_table_ddls_from_query(
        self,
        query: str,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Complete DB Schema Retrieval workflow with semantic search
        
        Steps:
        1. Embed user query
        2. Semantic search for relevant tables
        3. Retrieve TABLE_SCHEMA chunks for those tables
        4. Build full DDL strings
        
        Args:
            query: User's natural language query
            limit: Maximum number of tables to retrieve
            
        Returns:
            {
                "table_names": ["customers", "orders"],
                "table_ddls": ["CREATE TABLE customers...", "CREATE TABLE orders..."],
                "tables": [table_chunk_1, table_chunk_2],
                "schemas": [schema_chunk_1, schema_chunk_2]
            }
        """
        # Step 1 & 2: Embed query and semantic search for tables
        table_chunks = self.find_tables(query, limit)
        
        # Step 3: Extract table names (filter out non-table chunks like historical queries)
        table_names = []
        filtered_tables = []
        
        for t in table_chunks:
            metadata = t.get("metadata", {})
            # Only include actual table chunks (not historical queries or other types)
            if metadata.get("type") == "overview" and "table" in metadata:
                table_names.append(metadata["table"])
                filtered_tables.append(t)
        
        # Step 4: Retrieve TABLE_SCHEMA chunks and build DDLs
        schema_chunks = []
        table_ddls = []
        
        for name in table_names:
            schema_chunk = self.store.get_chunk(f"schema.{name}")
            if schema_chunk:
                schema_chunks.append(schema_chunk)
                table_ddls.append(schema_chunk["content"])
        
        return {
            "table_names": table_names,
            "table_ddls": table_ddls,
            "tables": filtered_tables,
            "schemas": schema_chunks
        }

    def get_ddls_for_tables(self, table_names: List[str]) -> List[str]:
        """
        Get DDL strings for specific tables
        
        Args:
            table_names: List of table names to retrieve DDLs for
            
        Returns:
            List of DDL strings in same order as input table names
        """
        ddls = []
        for name in table_names:
            schema_chunk = self.store.get_chunk(f"schema.{name}")
            if schema_chunk:
                ddls.append(schema_chunk["content"])
            else:
                self.logger.warning(f"Schema chunk not found for table: {name}")
        return ddls

    async def prune_columns(
        self,
        query: str,
        table_ddls: List[str],
        llm_provider,
        table_names: Optional[List[str]] = None
    ) -> List[str]:
        """
        Use LLM to select only relevant columns for answering the query
        Intelligent column pruning to reduce token usage
        
        Args:
            query: User's natural language query
            table_ddls: List of full DDL strings for tables
            llm_provider: LLM provider instance (from sql_generator.llm)
            table_names: Optional list of table names (for reconstruction)
            
        Returns:
            List of pruned DDL strings with only relevant columns
        """
        if not table_ddls:
            return []
        
        # Build prompt for LLM
        ddl_text = "\n\n".join(table_ddls)
        
        system_prompt = """You are a database expert. Given a user's question and database schema, 
identify which columns are necessary to answer the question.

Return a JSON object mapping table names to their required columns.

Example output:
{
  "customers": ["customer_id", "name", "email"],
  "orders": ["order_id", "customer_id", "total_amount", "order_date"]
}

Only include columns that are directly needed for the query. Include:
1. Columns mentioned in the question
2. Columns needed for JOINs (foreign keys, primary keys)
3. Columns needed for WHERE/GROUP BY/ORDER BY clauses

Exclude columns that are not relevant to answering the question."""

        user_prompt = f"""### DATABASE SCHEMA ###
{ddl_text}

### QUESTION ###
{query}

### TASK ###
Identify which columns from each table are necessary to answer this question.
Return only a JSON object with table names as keys and arrays of column names as values."""

        try:
            # Call LLM
            response = await llm_provider.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.0,
                max_tokens=2000
            )
            
            # Parse JSON response
            response = response.strip()
            # Extract JSON from markdown code blocks if present
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].split("```")[0].strip()
            
            pruned_columns = json.loads(response)
            
            # Rebuild DDLs with only selected columns
            pruned_ddls = self._rebuild_ddls_with_columns(
                table_ddls,
                pruned_columns,
                table_names
            )
            
            self.logger.info(f"Column pruning: {len(table_ddls)} tables, "
                           f"reduced columns in {len(pruned_columns)} tables")
            
            return pruned_ddls
            
        except Exception as e:
            self.logger.error(f"Column pruning failed: {e}")
            self.logger.warning("Falling back to original DDLs without pruning")
            return table_ddls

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
            table_ddls: List of full DDL strings for tables
            llm_provider: LLM provider instance (from sql_generator.llm)
            table_names: Optional list of table names (for reconstruction)
            
        Returns:
            List of pruned DDL strings with only relevant columns
        """
        if not table_ddls:
            return []
        
        # Build prompt for LLM
        ddl_text = "\n\n".join(table_ddls)
        
        system_prompt = """You are a database expert. Given a user's question and database schema, 
identify which columns are necessary to answer the question.

Return a JSON object mapping table names to their required columns.

Example output:
{
  "customers": ["customer_id", "name", "email"],
  "orders": ["order_id", "customer_id", "total_amount", "order_date"]
}

Only include columns that are directly needed for the query. Include:
1. Columns mentioned in the question
2. Columns needed for JOINs (foreign keys, primary keys)
3. Columns needed for WHERE/GROUP BY/ORDER BY clauses

Exclude columns that are not relevant to answering the question."""

        user_prompt = f"""### DATABASE SCHEMA ###
{ddl_text}

### QUESTION ###
{query}

### TASK ###
Identify which columns from each table are necessary to answer this question.
Return only a JSON object with table names as keys and arrays of column names as values."""

        try:
            # Call LLM (sync)
            response = llm_provider.generate_sync(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.0,
                max_tokens=2000
            )
            
            # Parse JSON response
            response = response.strip()
            # Extract JSON from markdown code blocks if present
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].split("```")[0].strip()
            
            pruned_columns = json.loads(response)
            
            # Rebuild DDLs with only selected columns
            pruned_ddls = self._rebuild_ddls_with_columns(
                table_ddls,
                pruned_columns,
                table_names
            )
            
            self.logger.info(f"Column pruning: {len(table_ddls)} tables, "
                           f"reduced columns in {len(pruned_columns)} tables")
            
            return pruned_ddls
            
        except Exception as e:
            self.logger.error(f"Column pruning failed: {e}")
            self.logger.warning("Falling back to original DDLs without pruning")
            return table_ddls

    def _rebuild_ddls_with_columns(
        self,
        original_ddls: List[str],
        pruned_columns: Dict[str, List[str]],
        table_names: Optional[List[str]] = None
    ) -> List[str]:
        """
        Rebuild DDL strings with only the specified columns
        
        Args:
            original_ddls: Original full DDL strings
            pruned_columns: Dict mapping table names to column lists
            table_names: Optional list of table names in same order as DDLs
            
        Returns:
            List of pruned DDL strings
        """
        pruned_ddls = []
        
        for idx, ddl in enumerate(original_ddls):
            # Extract table name from DDL
            if table_names and idx < len(table_names):
                table_name = table_names[idx]
            else:
                # Parse table name from CREATE TABLE statement
                table_name = self._extract_table_name_from_ddl(ddl)
            
            if not table_name or table_name not in pruned_columns:
                # If not in pruned list, keep original
                pruned_ddls.append(ddl)
                continue
            
            # Get selected columns for this table
            selected_columns = pruned_columns[table_name]
            
            # Rebuild DDL with only selected columns
            pruned_ddl = self._rebuild_single_ddl(ddl, table_name, selected_columns)
            pruned_ddls.append(pruned_ddl)
        
        return pruned_ddls

    def _extract_table_name_from_ddl(self, ddl: str) -> Optional[str]:
        """Extract table name from CREATE TABLE statement"""
        try:
            # Look for "CREATE TABLE table_name"
            if "CREATE TABLE" in ddl:
                parts = ddl.split("CREATE TABLE")[1].split("(")[0].strip()
                return parts.strip()
        except:
            pass
        return None

    def _rebuild_single_ddl(
        self,
        original_ddl: str,
        table_name: str,
        selected_columns: List[str]
    ) -> str:
        """
        Rebuild a single DDL with only selected columns
        
        Args:
            original_ddl: Original CREATE TABLE statement
            table_name: Table name
            selected_columns: List of column names to include
            
        Returns:
            Pruned CREATE TABLE statement
        """
        try:
            # Parse columns from original DDL
            if "(" not in original_ddl or ")" not in original_ddl:
                return original_ddl
            
            # Extract column definitions
            col_section = original_ddl.split("(", 1)[1].rsplit(")", 1)[0]
            lines = [line.strip() for line in col_section.split("\n") if line.strip()]
            
            # Filter columns
            selected_lines = []
            for line in lines:
                # Get column name (first word)
                col_name = line.split()[0].strip()
                if col_name in selected_columns:
                    selected_lines.append(line)
            
            if not selected_lines:
                # If no columns selected, return original
                return original_ddl
            
            # Rebuild DDL
            rebuilt = f"CREATE TABLE {table_name} (\n"
            rebuilt += ",\n".join(f"  {line}" for line in selected_lines)
            rebuilt += "\n);"
            
            # Add description if present in original
            if "--" in original_ddl:
                description = original_ddl.split("--", 1)[1].strip()
                rebuilt += f"\n-- {description}"
            
            return rebuilt
            
        except Exception as e:
            self.logger.error(f"Failed to rebuild DDL for {table_name}: {e}")
            return original_ddl