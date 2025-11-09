"""
MDL Processing System
Simple, clean implementation of DDL chunking and retrieval
"""

from .processor import MDLProcessor
from .chunker import DDLChunker, Chunk, ChunkType
from .store import ChunkStore
from .retrieval import ChunkRetrieval
from .historical_queries import HistoricalQueriesIndexer, HistoricalQuery
from .historical_queries_retrieval import HistoricalQueriesRetrieval
from .sql_pairs import SqlPairsIndexer, SqlPair, SqlPairsConverter
from .sql_pairs_retrieval import SqlPairsRetrieval
from .schema_manager import SchemaManager

__version__ = "1.0.0"
__all__ = [
    "MDLProcessor",
    "DDLChunker",
    "ChunkStore",
    "ChunkRetrieval",
    "Chunk",
    "ChunkType",
    "HistoricalQueriesIndexer",
    "HistoricalQueriesRetrieval",
    "HistoricalQuery",
    "SqlPairsIndexer",
    "SqlPairsRetrieval",
    "SqlPair",
    "SqlPairsConverter",
    "SchemaManager"
]