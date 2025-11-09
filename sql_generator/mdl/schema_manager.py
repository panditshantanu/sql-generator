"""
Schema Manager - Handles onboarding and management of database schemas
"""

import json
import logging
import os
import shutil
from pathlib import Path
from typing import Dict, Any, Optional


class SchemaManager:
    """
    Manages database schema onboarding and directory structure
    """

    def __init__(self, data_dir: str = "./data"):
        self.data_dir = Path(data_dir)
        self.logger = logging.getLogger(__name__)

        # Ensure data directory exists
        self.data_dir.mkdir(exist_ok=True)

    def onboard_schema(
        self,
        schema_name: str,
        source_dir: str,
        mdl_file: str = "mdl.json",
        historical_queries_file: str = "historical_queries.json",
        sql_pairs_file: Optional[str] = "sql_pairs.json"
    ) -> str:
        """
        Onboard a new database schema by creating the directory structure
        and copying the required files.

        Args:
            schema_name: Name of the schema (e.g., 'adventureworks', 'northwind')
            source_dir: Path to directory containing the schema files
            mdl_file: Name of the MDL file in source directory
            historical_queries_file: Name of historical queries file
            sql_pairs_file: Name of SQL pairs file (optional)

        Returns:
            Path to the created schema directory
        """
        source_path = Path(source_dir)
        if not source_path.exists():
            raise FileNotFoundError(f"Source directory not found: {source_path}")

        # Create schema directory
        schema_dir = self.data_dir / schema_name
        schema_dir.mkdir(exist_ok=True)

        self.logger.info(f"Onboarding schema '{schema_name}' to {schema_dir}")

        # Copy MDL file
        mdl_source = source_path / mdl_file
        mdl_dest = schema_dir / "mdl.json"
        if mdl_source.exists():
            shutil.copy2(mdl_source, mdl_dest)
            self.logger.info(f"Copied MDL file: {mdl_source} -> {mdl_dest}")
        else:
            raise FileNotFoundError(f"MDL file not found: {mdl_source}")

        # Copy historical queries file
        hist_source = source_path / historical_queries_file
        hist_dest = schema_dir / "historical_queries.json"
        if hist_source.exists():
            shutil.copy2(hist_source, hist_dest)
            self.logger.info(f"Copied historical queries: {hist_source} -> {hist_dest}")
        else:
            # Create empty historical queries file
            self._create_empty_historical_queries(hist_dest)
            self.logger.warning(f"Historical queries file not found, created empty: {hist_dest}")

        # Copy SQL pairs file if it exists
        if sql_pairs_file:
            sql_source = source_path / sql_pairs_file
            sql_dest = schema_dir / "sql_pairs.json"
            if sql_source.exists():
                shutil.copy2(sql_source, sql_dest)
                self.logger.info(f"Copied SQL pairs: {sql_source} -> {sql_dest}")
            else:
                self.logger.info(f"SQL pairs file not found (optional): {sql_source}")

        # Create chunks subdirectory for ChromaDB
        chunks_dir = schema_dir / "chunks"
        chunks_dir.mkdir(exist_ok=True)

        self.logger.info(f"Schema '{schema_name}' onboarded successfully")
        return str(schema_dir)

    def get_schema_dir(self, schema_name: str) -> Path:
        """Get the directory path for a schema"""
        return self.data_dir / schema_name

    def list_schemas(self) -> list[str]:
        """List all onboarded schemas"""
        return [d.name for d in self.data_dir.iterdir() if d.is_dir()]

    def get_schema_files(self, schema_name: str) -> Dict[str, Path]:
        """Get paths to all files for a schema"""
        schema_dir = self.get_schema_dir(schema_name)
        if not schema_dir.exists():
            raise FileNotFoundError(f"Schema not found: {schema_name}")

        files = {}
        mdl_file = schema_dir / "mdl.json"
        if mdl_file.exists():
            files["mdl"] = mdl_file

        hist_file = schema_dir / "historical_queries.json"
        if hist_file.exists():
            files["historical_queries"] = hist_file

        sql_file = schema_dir / "sql_pairs.json"
        if sql_file.exists():
            files["sql_pairs"] = sql_file

        chunks_dir = schema_dir / "chunks"
        if chunks_dir.exists():
            files["chunks"] = chunks_dir

        return files

    def remove_schema(self, schema_name: str) -> None:
        """Remove a schema and all its files"""
        schema_dir = self.get_schema_dir(schema_name)
        if schema_dir.exists():
            shutil.rmtree(schema_dir)
            self.logger.info(f"Removed schema: {schema_name}")
        else:
            self.logger.warning(f"Schema not found for removal: {schema_name}")

    def _create_empty_historical_queries(self, file_path: Path) -> None:
        """Create an empty historical queries file"""
        empty_data = {
            "queries": []
        }
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(empty_data, f, indent=2)