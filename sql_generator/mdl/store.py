"""
Vector Store for Document Chunks
Simple ChromaDB-based storage for MDL chunks
"""

import os
import json
import logging
from typing import List, Optional, Dict, Any
import numpy as np

try:
    import chromadb
    from chromadb.config import Settings
    HAS_CHROMA = True
except ImportError:
    HAS_CHROMA = False

from .chunker import Chunk, ChunkType


class ChunkStore:
    """
    Stores and retrieves document chunks using ChromaDB
    """

    def __init__(self, persist_dir: str = "./data/chunks"):
        if not HAS_CHROMA:
            raise ImportError("Install chromadb: pip install chromadb")

        self.persist_dir = persist_dir
        self.logger = logging.getLogger(__name__)

        # Ensure directory exists
        os.makedirs(persist_dir, exist_ok=True)

        # Initialize ChromaDB
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False)
        )

        # Get or create collection with cosine similarity
        try:
            self.collection = self.client.get_collection("mdl_chunks")
        except:
            self.collection = self.client.create_collection(
                "mdl_chunks",
                metadata={"hnsw:space": "cosine"}  # Use cosine similarity
            )

    def store_chunks(self, chunks: List[Chunk], embeddings: List[np.ndarray]) -> None:
        """Store chunks with their embeddings"""
        if len(chunks) != len(embeddings):
            raise ValueError("Chunks and embeddings must have same length")

        ids = []
        documents = []
        metadatas = []
        vectors = []

        for chunk, embedding in zip(chunks, embeddings):
            ids.append(chunk.id)
            documents.append(chunk.content)
            vectors.append(embedding.tolist())

            # Prepare metadata
            metadata = {
                "chunk_type": chunk.type.value,
                "chunk_id": chunk.id
            }

            # Add chunk metadata
            for key, value in chunk.metadata.items():
                if isinstance(value, (str, int, float, bool)):
                    metadata[key] = value
                else:
                    metadata[key] = json.dumps(value)

            metadatas.append(metadata)

        # Store in batch
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=vectors
        )

        self.logger.info(f"Stored {len(chunks)} chunks")

    def search_chunks(self, query_embedding: np.ndarray,
                     chunk_types: Optional[List[str]] = None,
                     limit: int = 10) -> List[Dict[str, Any]]:
        """Search for similar chunks"""
        where = None
        if chunk_types:
            where = {"chunk_type": {"$in": chunk_types}}

        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=limit,
            where=where,
            include=["metadatas", "documents", "distances"]
        )

        search_results = []
        if results["ids"] and results["ids"][0]:
            for i, chunk_id in enumerate(results["ids"][0]):
                distance = results["distances"][0][i]
                metadata = results["metadatas"][0][i]
                document = results["documents"][0][i]

                # Convert distance to similarity
                # For cosine distance: similarity = 1 - distance (range 0-1)
                # For L2 distance: would need different formula
                similarity = 1.0 - distance

                search_results.append({
                    "id": chunk_id,
                    "content": document,
                    "metadata": metadata,
                    "similarity": similarity,
                    "chunk_type": metadata.get("chunk_type")
                })

        return search_results

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific chunk by ID"""
        try:
            result = self.collection.get(
                ids=[chunk_id],
                include=["metadatas", "documents"]
            )

            if result["ids"]:
                return {
                    "id": result["ids"][0],
                    "content": result["documents"][0],
                    "metadata": result["metadatas"][0]
                }
        except:
            pass

        return None

    def get_chunks_by_type(self, chunk_type: str) -> List[Dict[str, Any]]:
        """Get all chunks of a specific type"""
        results = self.collection.get(
            where={"chunk_type": chunk_type},
            include=["metadatas", "documents"]
        )

        chunks = []
        for i, chunk_id in enumerate(results["ids"]):
            chunks.append({
                "id": chunk_id,
                "content": results["documents"][i],
                "metadata": results["metadatas"][i]
            })

        return chunks

    def clear(self) -> None:
        """Clear all chunks"""
        self.client.delete_collection("mdl_chunks")
        self.collection = self.client.create_collection("mdl_chunks")

    def count(self) -> int:
        """Get total number of chunks"""
        return self.collection.count()