"""Check ChromaDB distance function"""
from sql_generator.mdl import ChunkStore

store = ChunkStore('data/adventureworks/chunks')
print(f"Collection metadata: {store.collection.metadata}")
print(f"Distance function: {store.collection.metadata.get('hnsw:space', 'NOT SET')}")
