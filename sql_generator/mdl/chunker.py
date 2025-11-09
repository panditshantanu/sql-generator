"""
DDL Chunker - Converts MDL JSON to document chunks
Semantic chunking approach for database schemas
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum


class ChunkType(Enum):
    """Types of document chunks we create"""
    TABLE = "TABLE"
    TABLE_SCHEMA = "TABLE_SCHEMA"
    TABLE_COLUMNS = "TABLE_COLUMNS"
    RELATIONSHIP = "RELATIONSHIP"
    METRIC = "METRIC"
    CONSTRUCT = "CONSTRUCT"  # For broader constructs like metrics
    INSTRUCTION = "INSTRUCTION"  # For SQL instructions/best practices
    HISTORICAL_QUERY = "HISTORICAL_QUERY"  # For historical query examples
    SQL_PAIR = "SQL_PAIR"  # For question-SQL pair examples


@dataclass
class Chunk:
    """A document chunk ready for embedding"""
    id: str
    type: ChunkType
    content: str
    metadata: Dict[str, Any]


class DDLChunker:
    """
    Converts MDL JSON to focused document chunks
    Each chunk contains specific, searchable information
    """

    def chunk_mdl(self, mdl_data: Dict[str, Any]) -> List[Chunk]:
        """Convert complete MDL to chunks"""
        chunks = []

        # Process each model (table)
        for model in mdl_data.get("models", []):
            model_chunks = self._chunk_model(model)
            chunks.extend(model_chunks)

        # Process relationships
        for relationship in mdl_data.get("relationships", []):
            rel_chunk = self._chunk_relationship(relationship)
            chunks.append(rel_chunk)

        # Process metrics
        for metric in mdl_data.get("metrics", []):
            metric_chunk = self._chunk_metric(metric)
            chunks.append(metric_chunk)

        return chunks

    def _chunk_model(self, model: Dict[str, Any]) -> List[Chunk]:
        """Create chunks for a single model"""
        chunks = []
        name = model["name"]

        # TABLE chunk - overview
        table_chunk = Chunk(
            id=f"table.{name}",
            type=ChunkType.TABLE,
            content=f"Table {name}: {model.get('description', 'No description')}",
            metadata={"table": name, "type": "overview"}
        )
        chunks.append(table_chunk)

        # TABLE_SCHEMA chunk - DDL structure
        schema_content = self._generate_ddl(model)
        schema_chunk = Chunk(
            id=f"schema.{name}",
            type=ChunkType.TABLE_SCHEMA,
            content=schema_content,
            metadata={"table": name, "type": "schema"}
        )
        chunks.append(schema_chunk)

        # TABLE_COLUMNS chunks - one per column
        for column in model.get("columns", []):
            col_chunk = self._chunk_column(name, column)
            chunks.append(col_chunk)

        return chunks

    def _chunk_column(self, table_name: str, column: Dict[str, Any]) -> Chunk:
        """Create chunk for a single column"""
        col_name = column["name"]
        col_type = column.get("type", "unknown")

        content_parts = [
            f"Column {col_name} in {table_name}",
            f"Type: {col_type}"
        ]

        if "description" in column:
            content_parts.append(f"Description: {column['description']}")

        if column.get("notNull"):
            content_parts.append("Required field")

        if column.get("isCalculated"):
            content_parts.append("Calculated field")

        content = ". ".join(content_parts)

        return Chunk(
            id=f"column.{table_name}.{col_name}",
            type=ChunkType.TABLE_COLUMNS,
            content=content,
            metadata={
                "table": table_name,
                "column": col_name,
                "data_type": col_type,
                "required": column.get("notNull", False)
            }
        )

    def _chunk_relationship(self, relationship: Dict[str, Any]) -> Chunk:
        """Create chunk for a relationship"""
        name = relationship["name"]
        from_table = relationship["fromModel"]
        to_table = relationship["toModel"]
        rel_type = relationship["type"]

        content = f"Relationship {name}: {from_table} {rel_type} {to_table}"

        if "description" in relationship:
            content += f". {relationship['description']}"

        return Chunk(
            id=f"relationship.{name}",
            type=ChunkType.RELATIONSHIP,
            content=content,
            metadata={
                "name": name,
                "from_table": from_table,
                "to_table": to_table,
                "type": rel_type
            }
        )

    def _chunk_metric(self, metric: Dict[str, Any]) -> Chunk:
        """Create chunk for a metric"""
        name = metric["name"]
        expression = metric.get("expression", "")

        content = f"Metric {name}: {expression}"

        if "description" in metric:
            content += f". {metric['description']}"

        return Chunk(
            id=f"metric.{name}",
            type=ChunkType.METRIC,
            content=content,
            metadata={
                "name": name,
                "expression": expression,
                "model": metric.get("modelName")
            }
        )

    def _generate_ddl(self, model: Dict[str, Any]) -> str:
        """Generate simple DDL representation"""
        name = model["name"]
        lines = [f"CREATE TABLE {name} ("]

        columns = model.get("columns", [])
        if columns:
            col_defs = []
            for col in columns:
                col_name = col["name"]
                col_type = col.get("type", "VARCHAR")
                col_def = f"  {col_name} {col_type}"

                if col.get("notNull"):
                    col_def += " NOT NULL"

                col_defs.append(col_def)

            lines.append(",\n".join(col_defs))

        lines.append(");")

        if "description" in model:
            lines.append(f"-- {model['description']}")

        return "\n".join(lines)