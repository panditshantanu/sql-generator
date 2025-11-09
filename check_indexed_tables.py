"""Check what tables are indexed in the vector store"""
from sql_generator.mdl import ChunkStore

store = ChunkStore('data/adventureworks/chunks')
tables = store.get_chunks_by_type('TABLE')

print(f'Total tables indexed: {len(tables)}')
print('\nIndexed tables:')
for t in tables:
    table_name = t['metadata'].get('table_name', 'unknown')
    print(f"  - {table_name}")

print('\n' + '='*60)
print('Testing semantic search for "products by sales revenue"')
print('='*60)

from sql_generator.mdl import ChunkRetrieval
retrieval = ChunkRetrieval(store)

query = "What are the top 5 products by total sales revenue?"
results = retrieval.search(query, chunk_types=['TABLE'], limit=10)

print(f'\nFound {len(results)} tables:')
for r in results:
    print(f"  - {r['metadata'].get('table_name')} (similarity: {r['similarity']:.3f})")
    print(f"    Content: {r['content'][:100]}...")
