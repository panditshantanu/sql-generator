"""Check what chunks were created and their metadata"""

from sql_generator.mdl import ChunkStore

store = ChunkStore('data/adventureworks/chunks')

# Get all chunk types
print("Checking all chunk types in the store...")
print("=" * 70)

# Check TABLE chunks
table_chunks = store.get_chunks_by_type('TABLE')
print(f"\nTABLE chunks: {len(table_chunks)}")
for i, chunk in enumerate(table_chunks[:5], 1):
    metadata = chunk['metadata']
    print(f"  {i}. Table: {metadata.get('table', 'MISSING')}")
    print(f"     Chunk Type: {metadata.get('chunk_type')}")
    print(f"     Content: {chunk['content'][:100]}...")
    print()

# Check TABLE_SCHEMA chunks
schema_chunks = store.get_chunks_by_type('TABLE_SCHEMA')
print(f"\nTABLE_SCHEMA chunks: {len(schema_chunks)}")
for i, chunk in enumerate(schema_chunks[:5], 1):
    metadata = chunk['metadata']
    print(f"  {i}. Table: {metadata.get('table', 'MISSING')}")
    print(f"     Chunk Type: {metadata.get('chunk_type')}")
    print(f"     Content: {chunk['content'][:100]}...")
    print()

# Check TABLE_COLUMNS chunks
column_chunks = store.get_chunks_by_type('TABLE_COLUMNS')
print(f"\nTABLE_COLUMNS chunks: {len(column_chunks)}")
for i, chunk in enumerate(column_chunks[:5], 1):
    metadata = chunk['metadata']
    print(f"  {i}. Table: {metadata.get('table', 'MISSING')}")
    print(f"     Chunk Type: {metadata.get('chunk_type')}")
    print(f"     Content: {chunk['content'][:100]}...")
    print()

# Check all unique chunk types
print("\n" + "=" * 70)
print("Total chunks by type:")
all_chunk_types = set()
results = store.collection.get(include=["metadatas"])
for metadata in results['metadatas']:
    all_chunk_types.add(metadata.get('chunk_type'))

for chunk_type in sorted(all_chunk_types):
    count = len(store.get_chunks_by_type(chunk_type))
    print(f"  {chunk_type}: {count}")
