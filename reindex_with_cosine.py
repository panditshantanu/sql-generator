"""
Re-index AdventureWorks data with cosine similarity
This will delete the old vector database and recreate it with proper settings
"""

import asyncio
from pathlib import Path
import shutil

async def reindex_adventureworks():
    print("="*60)
    print("RE-INDEXING ADVENTUREWORKS WITH COSINE SIMILARITY")
    print("="*60)
    
    project_id = "adventureworks"
    chunks_dir = Path(f"data/{project_id}/chunks")
    
    # Step 1: Delete old vector database
    print("\n1. Deleting old vector database...")
    if chunks_dir.exists():
        # Keep the directory but remove ChromaDB files
        chroma_db = chunks_dir / "chroma.sqlite3"
        if chroma_db.exists():
            chroma_db.unlink()
            print(f"   ✅ Deleted {chroma_db}")
        
        # Remove any other chroma files
        for item in chunks_dir.glob("*"):
            if item.name.startswith(".") or item.suffix in [".parquet", ".bin"]:
                continue
            if item.is_dir():
                shutil.rmtree(item)
                print(f"   ✅ Deleted directory {item}")
    else:
        chunks_dir.mkdir(parents=True, exist_ok=True)
        print(f"   Created new chunks directory")
    
    # Step 2: Re-index MDL (tables, columns, etc.)
    print("\n2. Re-indexing MDL schema...")
    from sql_generator.pipelines.indexing.mdl_indexer import MDLIndexer
    
    mdl_file = Path(f"data/{project_id}/mdl.json")
    if not mdl_file.exists():
        print(f"   ❌ MDL file not found: {mdl_file}")
        return False
    
    indexer = MDLIndexer(str(chunks_dir))
    count = indexer.index_mdl(str(mdl_file))
    print(f"   ✅ Indexed {count} MDL chunks")
    
    # Step 3: Re-index SQL pairs (if available)
    print("\n3. Re-indexing SQL pairs...")
    sql_pairs_file = Path(f"data/{project_id}/sql_pairs.json")
    if sql_pairs_file.exists():
        from sql_generator.pipelines.indexing.sql_pairs_indexer import SQLPairsIndexer
        
        pairs_indexer = SQLPairsIndexer(str(chunks_dir))
        pairs_count = pairs_indexer.index_sql_pairs_file(str(sql_pairs_file), project_id)
        print(f"   ✅ Indexed {pairs_count} SQL pairs")
    else:
        print(f"   ⚠️ No SQL pairs file found (optional)")
    
    # Step 4: Re-index historical queries (if available)
    print("\n4. Re-indexing historical queries...")
    history_file = Path(f"data/{project_id}/historical_queries.json")
    if history_file.exists():
        from sql_generator.pipelines.indexing.historical_queries_indexer import HistoricalQueriesIndexer
        
        history_indexer = HistoricalQueriesIndexer(str(chunks_dir))
        history_count = history_indexer.index_historical_queries_file(str(history_file), project_id)
        print(f"   ✅ Indexed {history_count} historical queries")
    else:
        print(f"   ⚠️ No historical queries file found (optional)")
    
    # Step 5: Re-index instructions
    print("\n5. Re-indexing default SQL instructions...")
    from sql_generator.pipelines.indexing.instructions import InstructionsIndexer
    
    instr_indexer = InstructionsIndexer(str(chunks_dir))
    instr_count = instr_indexer.index_default_instructions(scope="sql", project_id=project_id)
    print(f"   ✅ Indexed {instr_count} instructions")
    
    # Step 6: Verify with a test search
    print("\n6. Testing semantic search...")
    from sql_generator.mdl import ChunkRetrieval, ChunkStore
    
    store = ChunkStore(str(chunks_dir))
    retrieval = ChunkRetrieval(store)
    
    test_query = "What are the top 5 products by total sales revenue?"
    results = retrieval.search(test_query, chunk_types=['TABLE'], limit=5)
    
    print(f"   Query: {test_query}")
    print(f"   Found {len(results)} tables:")
    for r in results:
        table_name = r['metadata'].get('table_name', r['metadata'].get('table', 'unknown'))
        similarity = r['similarity']
        print(f"      - {table_name} (similarity: {similarity:.3f})")
    
    print("\n" + "="*60)
    print("✅ RE-INDEXING COMPLETE!")
    print("="*60)
    
    return True


if __name__ == "__main__":
    success = asyncio.run(reindex_adventureworks())
    if not success:
        exit(1)
