# WrenAI-Style MDL Processing System

A simple, clean implementation of WrenAI's DDL chunking approach for processing Model Definition Language (MDL) files.

## Overview

This system transforms MDL JSON files into focused document chunks, enabling intelligent semantic search across database schemas. Instead of embedding entire JSON objects, it creates multiple specialized chunks per table/model for better retrieval.

## Architecture

### Components

1. **DDLChunker** (`chunker.py`)
   - Converts MDL JSON to document chunks
   - Creates different chunk types: TABLE, TABLE_SCHEMA, TABLE_COLUMNS, RELATIONSHIP, METRIC

2. **ChunkStore** (`store.py`)
   - Vector storage using ChromaDB
   - Stores chunks with embeddings for fast retrieval

3. **ChunkRetrieval** (`retrieval.py`)
   - Intelligent search across chunks
   - Supports filtered searches by chunk type

4. **MDLProcessor** (`processor.py`)
   - Main orchestrator
   - Processes MDL files end-to-end

## Chunk Types

- **TABLE**: Table overview and description
- **TABLE_SCHEMA**: Complete DDL structure
- **TABLE_COLUMNS**: Individual column details
- **RELATIONSHIP**: Foreign key relationships
- **METRIC**: Business metric definitions

## Usage

```python
from sql_generator.mdl import MDLProcessor

# Initialize processor
processor = MDLProcessor()

# Process MDL file
processor.process_mdl_file("data/adventureworks_mdl.json")

# Search for information
results = processor.search("customer sales data")

# Get table information
table_info = processor.get_table_info("Customer")
```

## Installation

```bash
pip install chromadb sentence-transformers
```

## Testing

Run the test script:

```bash
python test_new_mdl_system.py
```

This will process the AdventureWorks MDL file and demonstrate various search capabilities.

## Key Benefits

1. **Focused Search**: Each chunk contains specific, relevant information
2. **Better Retrieval**: Multiple chunks per table enable precise matching
3. **Scalable**: Efficient storage and search across large schemas
4. **Simple**: Clean, easy-to-understand code structure