"""Check metadata fields in TABLE chunks"""

from sql_generator.mdl import ChunkStore

store = ChunkStore('data/adventureworks/chunks')

# Get all TABLE chunks
table_chunks = store.get_chunks_by_type('TABLE')
print(f"Found {len(table_chunks)} TABLE chunks")
print("=" * 70)

for i, chunk in enumerate(table_chunks, 1):
    metadata = chunk['metadata']
    print(f"\n{i}. Chunk ID: {chunk['id']}")
    print(f"   Table: {metadata.get('table', 'MISSING')}")
    print(f"   Type: {metadata.get('type', 'MISSING')}")
    print(f"   Chunk Type: {metadata.get('chunk_type')}")
    print(f"   All metadata keys: {list(metadata.keys())}")
    
    # Check if this is an overview chunk
    is_overview = metadata.get('type') == 'overview'
    print(f"   Is Overview: {is_overview}")
