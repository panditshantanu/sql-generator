"""
Instructions Indexing Pipeline
Indexes user instructions and default instructions into vector store
"""

import logging
import uuid
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class InstructionsIndexer:
    """
    Indexes instructions into ChromaDB for semantic retrieval
    """

    def __init__(self, chunks_dir: str):
        """
        Initialize indexer
        
        Args:
            chunks_dir: Directory for ChromaDB storage
        """
        self.chunks_dir = Path(chunks_dir)
        self.chunks_dir.mkdir(parents=True, exist_ok=True)
        
    def index_instructions(
        self,
        instructions: List[Dict[str, Any]],
        project_id: Optional[str] = None
    ) -> int:
        """
        Index a list of instructions
        
        Args:
            instructions: List of instruction dicts with keys:
                - instruction_id: Unique ID
                - instruction: The actual instruction text
                - content: Content for semantic search (question/context)
                - scope: "sql", "chat", etc.
                - is_default: True for default instructions
                - category: Optional category tag
            project_id: Optional project ID for multi-tenant support
            
        Returns:
            Number of instructions indexed
        """
        try:
            from sentence_transformers import SentenceTransformer
            from sql_generator.mdl import ChunkStore
            
            logger.info(f"Indexing {len(instructions)} instructions...")
            
            # Initialize store and encoder
            store = ChunkStore(str(self.chunks_dir))
            encoder = SentenceTransformer("all-MiniLM-L6-v2")
            
            # Prepare chunks and embeddings for batch indexing
            from sql_generator.mdl.chunker import Chunk, ChunkType
            import numpy as np
            
            chunks_objs = []
            embeddings_list = []
            
            for instr in instructions:
                # Generate embedding from content (the searchable text)
                content = instr.get("content", instr["instruction"])
                embedding = encoder.encode(content)
                
                # Build metadata
                metadata = {
                    "instruction_id": instr["instruction_id"],
                    "instruction": instr["instruction"],
                    "scope": instr.get("scope", "sql"),
                    "is_default": instr.get("is_default", False),
                    "chunk_type": "instruction",  # For filtering in retrieval
                }
                
                # Add optional fields
                if "category" in instr:
                    metadata["category"] = instr["category"]
                if project_id:
                    metadata["project_id"] = project_id
                    
                # Create Chunk object
                chunk_id = f"instruction.{instr['instruction_id']}"
                chunk = Chunk(
                    id=chunk_id,
                    content=content,
                    type=ChunkType.INSTRUCTION,  # Use INSTRUCTION type
                    metadata=metadata
                )
                
                chunks_objs.append(chunk)
                embeddings_list.append(embedding)
            
            # Store in batch
            store.store_chunks(chunks_objs, embeddings_list)
            
            logger.info(f"Successfully indexed {len(chunks_objs)} instructions")
            return len(chunks_objs)
            
        except Exception as e:
            logger.error(f"Failed to index instructions: {e}")
            raise
    
    def index_default_instructions(
        self,
        scope: str = "sql",
        project_id: Optional[str] = None
    ) -> int:
        """
        Index default instructions from prompts module
        
        Args:
            scope: Instruction scope ("sql" or "chat")
            project_id: Optional project ID
            
        Returns:
            Number of instructions indexed
        """
        from sql_generator.llm.prompts import (
            DEFAULT_SQL_INSTRUCTIONS,
            DEFAULT_CHAT_INSTRUCTIONS
        )
        
        if scope == "sql":
            instructions = DEFAULT_SQL_INSTRUCTIONS
        elif scope == "chat":
            instructions = DEFAULT_CHAT_INSTRUCTIONS
        else:
            logger.warning(f"Unknown scope: {scope}")
            return 0
            
        return self.index_instructions(instructions, project_id)
    
    def index_user_instructions(
        self,
        user_instructions: List[Dict[str, str]],
        project_id: str,
        scope: str = "sql"
    ) -> int:
        """
        Index user-provided instructions
        
        Args:
            user_instructions: List of dicts with 'instruction' and optional 'content'
            project_id: Project ID for multi-tenant support
            scope: Instruction scope
            
        Returns:
            Number of instructions indexed
        """
        # Format user instructions
        formatted_instructions = []
        
        for idx, instr in enumerate(user_instructions):
            # Generate ID if not provided
            instr_id = instr.get("instruction_id", f"user-{project_id}-{idx}")
            
            formatted_instructions.append({
                "instruction_id": instr_id,
                "instruction": instr["instruction"],
                "content": instr.get("content", instr["instruction"]),
                "scope": scope,
                "is_default": False,
                "category": instr.get("category", "user")
            })
        
        return self.index_instructions(formatted_instructions, project_id)
    
    def delete_instructions(
        self,
        instruction_ids: Optional[List[str]] = None,
        project_id: Optional[str] = None,
        is_default: Optional[bool] = None
    ) -> int:
        """
        Delete instructions from the vector store
        
        Args:
            instruction_ids: Specific instruction IDs to delete
            project_id: Delete all instructions for this project
            is_default: Delete default (True) or user (False) instructions
            
        Returns:
            Number of instructions deleted
        """
        try:
            from sql_generator.mdl import ChunkStore
            
            store = ChunkStore(str(self.chunks_dir))
            
            # Build filter criteria
            filters = {"type": "instruction"}
            
            if instruction_ids:
                # Delete specific instructions
                deleted = 0
                for instr_id in instruction_ids:
                    chunk_id = f"instruction.{instr_id}"
                    try:
                        store.delete_chunk(chunk_id)
                        deleted += 1
                    except:
                        pass
                return deleted
            
            # TODO: Implement batch delete by filters
            # For now, we'd need to get all matching chunks and delete individually
            logger.warning("Batch delete by filters not fully implemented yet")
            return 0
            
        except Exception as e:
            logger.error(f"Failed to delete instructions: {e}")
            raise
    
    def count_instructions(
        self,
        project_id: Optional[str] = None,
        scope: Optional[str] = None,
        is_default: Optional[bool] = None
    ) -> int:
        """
        Count instructions in the store
        
        Args:
            project_id: Filter by project
            scope: Filter by scope
            is_default: Filter by default/user
            
        Returns:
            Count of matching instructions
        """
        try:
            from sql_generator.mdl import ChunkStore
            
            store = ChunkStore(str(self.chunks_dir))
            
            # Get all instruction chunks
            all_chunks = store.get_chunks_by_type("instruction")
            
            # Apply filters
            filtered = all_chunks
            
            if project_id is not None:
                filtered = [c for c in filtered if c.get("metadata", {}).get("project_id") == project_id]
            
            if scope is not None:
                filtered = [c for c in filtered if c.get("metadata", {}).get("scope") == scope]
            
            if is_default is not None:
                filtered = [c for c in filtered if c.get("metadata", {}).get("is_default") == is_default]
            
            return len(filtered)
            
        except Exception as e:
            logger.error(f"Failed to count instructions: {e}")
            return 0
