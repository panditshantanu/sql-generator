"""
Instructions Retrieval Pipeline
Retrieves relevant user instructions using LangGraph
"""

from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
import logging

logger = logging.getLogger(__name__)


# Define pipeline state
class InstructionsRetrievalState(TypedDict):
    """State for instructions retrieval pipeline"""
    # Inputs
    query: str
    project_id: str
    scope: str  # "sql", "chat", etc.
    limit: int
    similarity_threshold: float
    
    # Intermediate results
    query_embedding: Optional[Any]
    document_count: int
    retrieved_docs: Optional[List[Dict]]
    default_docs: Optional[List[Dict]]
    filtered_docs: Optional[List[Dict]]
    
    # Outputs
    instructions: List[Dict]  # [{instruction_id, instruction, question}]
    error: Optional[str]


# Node functions
async def count_documents_node(state: InstructionsRetrievalState) -> Dict:
    """Step 1: Check if instructions exist in the store"""
    logger.info(f"Checking for instructions (scope: {state['scope']}, project: {state.get('project_id', 'none')})")
    
    try:
        from pathlib import Path
        from sql_generator.mdl import ChunkStore
        
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        if not chunks_dir.exists():
            logger.warning(f"Chunks directory not found: {chunks_dir}")
            return {"document_count": 0}
        
        store = ChunkStore(str(chunks_dir))
        
        # Count instruction chunks for this project/scope
        all_instructions = store.get_chunks_by_type("instruction")
        
        # Filter by project_id if specified
        if state.get('project_id'):
            all_instructions = [
                c for c in all_instructions 
                if c.get("metadata", {}).get("project_id") == state['project_id']
                or c.get("metadata", {}).get("is_default") == True  # Include defaults
            ]
        
        # Filter by scope
        if state.get('scope'):
            all_instructions = [
                c for c in all_instructions 
                if c.get("metadata", {}).get("scope") == state['scope']
            ]
        
        count = len(all_instructions)
        logger.info(f"Found {count} instructions in store")
        return {"document_count": count}
        
    except Exception as e:
        logger.error(f"Failed to count instructions: {e}")
        return {"document_count": 0, "error": str(e)}


async def embed_query_node(state: InstructionsRetrievalState) -> Dict:
    """Step 2: Embed the user query"""
    if state.get('document_count', 0) == 0:
        logger.info("No instructions in store, skipping embedding")
        return {}
    
    logger.info("Embedding query for instruction search...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        encoder = SentenceTransformer("all-MiniLM-L6-v2")
        embedding = encoder.encode(state['query'])
        
        return {"query_embedding": embedding}
        
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return {"error": f"Embedding failed: {str(e)}"}


async def retrieve_instructions_node(state: InstructionsRetrievalState) -> Dict:
    """Step 3: Retrieve non-default instructions via semantic search"""
    if state.get('query_embedding') is None:
        return {"retrieved_docs": []}
    
    if state.get('document_count', 0) == 0:
        return {"retrieved_docs": []}
    
    logger.info("Retrieving user instructions...")
    
    try:
        from pathlib import Path
        from sql_generator.mdl import ChunkRetrieval, ChunkStore
        
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        
        # Search for instructions (non-default only)
        results = retrieval.search(
            state['query'],
            chunk_types=["instruction"],
            limit=state.get('limit', 10) * 2  # Get more to filter
        )
        
        # Filter to non-default instructions
        user_instructions = [
            r for r in results
            if not r.get('metadata', {}).get('is_default', False)
        ]
        
        # Filter by scope
        scope = state.get('scope', 'sql')
        user_instructions = [
            r for r in user_instructions
            if r.get('metadata', {}).get('scope') == scope
        ]
        
        logger.info(f"Retrieved {len(user_instructions)} user instructions")
        return {"retrieved_docs": user_instructions}
        
    except Exception as e:
        logger.error(f"Failed to retrieve instructions: {e}")
        return {"error": f"Retrieval failed: {str(e)}"}


async def retrieve_defaults_node(state: InstructionsRetrievalState) -> Dict:
    """Step 4: Get default instructions"""
    if state.get('document_count', 0) == 0:
        return {"default_docs": []}
    
    logger.info("Retrieving default instructions...")
    
    try:
        from pathlib import Path
        from sql_generator.mdl import ChunkStore
        
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        store = ChunkStore(str(chunks_dir))
        
        # Get all default instructions for this scope
        all_instructions = store.get_chunks_by_type("instruction")
        
        scope = state.get('scope', 'sql')
        default_instructions = [
            c for c in all_instructions
            if c.get("metadata", {}).get("is_default") == True
            and c.get("metadata", {}).get("scope") == scope
        ]
        
        # Format as retrieval results
        formatted_defaults = []
        for doc in default_instructions:
            formatted_defaults.append({
                "content": doc.get("content", ""),
                "metadata": doc.get("metadata", {}),
                "similarity": 1.0  # Defaults always included
            })
        
        logger.info(f"Retrieved {len(formatted_defaults)} default instructions")
        return {"default_docs": formatted_defaults}
        
    except Exception as e:
        logger.error(f"Failed to retrieve defaults: {e}")
        return {"error": f"Default retrieval failed: {str(e)}"}


async def filter_and_combine_node(state: InstructionsRetrievalState) -> Dict:
    """Step 5: Filter by similarity and combine with defaults"""
    logger.info("Filtering and combining instructions...")
    
    try:
        # Get retrieved and default docs
        retrieved = state.get('retrieved_docs', [])
        defaults = state.get('default_docs', [])
        
        # Filter retrieved by similarity threshold
        threshold = state.get('similarity_threshold', 0.7)
        filtered_retrieved = [
            doc for doc in retrieved
            if doc.get('similarity', 0) >= threshold
        ]
        
        # Combine: defaults + filtered retrieved
        combined = defaults + filtered_retrieved
        
        # Sort by similarity (defaults first, then by score)
        combined.sort(
            key=lambda x: (
                0 if x.get('metadata', {}).get('is_default') else 1,
                -x.get('similarity', 0)
            )
        )
        
        # Limit total results
        limit = state.get('limit', 10)
        combined = combined[:limit]
        
        logger.info(f"Combined {len(combined)} instructions (defaults + filtered)")
        return {"filtered_docs": combined}
        
    except Exception as e:
        logger.error(f"Failed to filter and combine: {e}")
        return {"error": f"Filtering failed: {str(e)}"}


async def format_output_node(state: InstructionsRetrievalState) -> Dict:
    """Step 6: Format final output"""
    logger.info("Formatting instructions output...")
    
    try:
        filtered_docs = state.get('filtered_docs', [])
        
        # Format for output
        instructions = []
        for doc in filtered_docs:
            metadata = doc.get('metadata', {})
            instructions.append({
                "instruction_id": metadata.get('instruction_id', ''),
                "instruction": metadata.get('instruction', ''),
                "question": doc.get('content', ''),  # The searchable content
                "scope": metadata.get('scope', 'sql'),
                "is_default": metadata.get('is_default', False),
                "category": metadata.get('category', ''),
                "similarity": doc.get('similarity', 0)
            })
        
        logger.info(f"Formatted {len(instructions)} instructions for output")
        return {"instructions": instructions}
        
    except Exception as e:
        logger.error(f"Failed to format output: {e}")
        return {"error": f"Formatting failed: {str(e)}"}


# Build the pipeline
def create_instructions_retrieval_pipeline():
    """Create the instructions retrieval LangGraph pipeline"""
    graph = StateGraph(InstructionsRetrievalState)
    
    # Add nodes
    graph.add_node("count_documents", count_documents_node)
    graph.add_node("embed_query", embed_query_node)
    graph.add_node("retrieve_instructions", retrieve_instructions_node)
    graph.add_node("retrieve_defaults", retrieve_defaults_node)
    graph.add_node("filter_and_combine", filter_and_combine_node)
    graph.add_node("format_output", format_output_node)
    
    # Define edges (sequential flow)
    graph.add_edge("count_documents", "embed_query")
    graph.add_edge("embed_query", "retrieve_instructions")
    graph.add_edge("retrieve_instructions", "retrieve_defaults")
    graph.add_edge("retrieve_defaults", "filter_and_combine")
    graph.add_edge("filter_and_combine", "format_output")
    graph.add_edge("format_output", END)
    
    # Set entry point
    graph.set_entry_point("count_documents")
    
    return graph.compile()


class InstructionsRetrievalPipeline:
    """
    High-level interface for instructions retrieval
    """
    
    def __init__(self):
        self.pipeline = create_instructions_retrieval_pipeline()
    
    async def run(
        self,
        query: str,
        project_id: str,
        scope: str = "sql",
        limit: int = 10,
        similarity_threshold: float = 0.7
    ) -> Dict[str, Any]:
        """
        Run the instructions retrieval pipeline
        
        Args:
            query: User's question
            project_id: Project ID
            scope: Instruction scope ("sql", "chat", etc.)
            limit: Maximum number of instructions to return
            similarity_threshold: Minimum similarity score
            
        Returns:
            Dict with 'formatted_output' containing list of instructions
        """
        initial_state = {
            "query": query,
            "project_id": project_id,
            "scope": scope,
            "limit": limit,
            "similarity_threshold": similarity_threshold,
            "query_embedding": None,
            "document_count": 0,
            "retrieved_docs": None,
            "default_docs": None,
            "filtered_docs": None,
            "instructions": [],
            "error": None
        }
        
        result = await self.pipeline.ainvoke(initial_state)
        
        # Return in same format as other pipelines
        return {
            "formatted_output": {
                "documents": result.get("instructions", [])
            },
            "error": result.get("error")
        }
