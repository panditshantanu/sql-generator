"""
Historical Question Retrieval Pipeline
Retrieves similar historical questions using LangGraph
"""

from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
import logging

logger = logging.getLogger(__name__)


# Define pipeline state
class HistoricalQuestionRetrievalState(TypedDict):
    """State for historical question retrieval pipeline"""
    # Inputs
    query: str
    project_id: str
    limit: int
    similarity_threshold: float
    
    # Intermediate results
    query_embedding: Optional[Any]
    raw_results: Optional[List[Dict]]
    filtered_results: Optional[List[Dict]]
    
    # Outputs
    formatted_output: Optional[Dict[str, Any]]
    error: Optional[str]


# Node functions
async def embed_query_node(state: HistoricalQuestionRetrievalState) -> Dict:
    """Step 1: Embed the query"""
    logger.info(f"Embedding query for historical search: {state['query'][:50]}...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        encoder = SentenceTransformer("all-MiniLM-L6-v2")
        embedding = encoder.encode(state['query'])
        
        return {"query_embedding": embedding}
        
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return {"error": f"Embedding failed: {str(e)}"}


async def retrieve_historical_node(state: HistoricalQuestionRetrievalState) -> Dict:
    """Step 2: Search for similar historical queries"""
    if state.get('error'):
        return {}
    
    logger.info("Searching for historical queries...")
    
    try:
        from sql_generator.mdl import HistoricalQueriesRetrieval, ChunkRetrieval, ChunkStore
        from pathlib import Path
        
        # Initialize components
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        if not chunks_dir.exists():
            logger.warning(f"Chunks directory not found: {chunks_dir}")
            return {"raw_results": []}
        
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        hist_retrieval = HistoricalQueriesRetrieval(store, retrieval)
        
        # Search for historical queries
        results = hist_retrieval.search_historical_queries(
            query=state['query'],
            limit=state.get('limit', 5)
        )
        
        logger.info(f"Found {len(results)} historical queries")
        return {"raw_results": results}
        
    except Exception as e:
        logger.error(f"Historical query retrieval failed: {e}")
        return {"error": f"Historical retrieval failed: {str(e)}"}


async def filter_by_score_node(state: HistoricalQuestionRetrievalState) -> Dict:
    """Step 3: Filter results by similarity threshold"""
    if state.get('error') or not state.get('raw_results'):
        return {"filtered_results": []}
    
    threshold = state.get('similarity_threshold', 0.7)
    logger.info(f"Filtering results with threshold: {threshold}")
    
    # Filter by similarity score
    filtered = [
        r for r in state['raw_results']
        if r.get('similarity', 0.0) >= threshold
    ]
    
    logger.info(f"Filtered to {len(filtered)} results (threshold: {threshold})")
    return {"filtered_results": filtered}


async def format_output_node(state: HistoricalQuestionRetrievalState) -> Dict:
    """Step 4: Format output"""
    if state.get('error'):
        return {"formatted_output": {"documents": []}}
    
    results = state.get('filtered_results', [])
    logger.info(f"Formatting {len(results)} historical queries...")
    
    # Format documents
    documents = []
    for result in results:
        metadata = result.get('metadata', {})
        documents.append({
            "question": metadata.get('question', result.get('content', '')),
            "summary": metadata.get('summary', ''),
            "statement": metadata.get('sql', ''),
            "viewId": metadata.get('viewId', '')
        })
    
    return {"formatted_output": {"documents": documents}}


# Build the pipeline graph
def create_historical_retrieval_graph() -> StateGraph:
    """Create the historical question retrieval workflow graph"""
    workflow = StateGraph(HistoricalQuestionRetrievalState)
    
    # Add nodes
    workflow.add_node("embed_query", embed_query_node)
    workflow.add_node("retrieve_historical", retrieve_historical_node)
    workflow.add_node("filter_by_score", filter_by_score_node)
    workflow.add_node("format_output", format_output_node)
    
    # Define flow
    workflow.set_entry_point("embed_query")
    workflow.add_edge("embed_query", "retrieve_historical")
    workflow.add_edge("retrieve_historical", "filter_by_score")
    workflow.add_edge("filter_by_score", "format_output")
    workflow.add_edge("format_output", END)
    
    return workflow.compile()


# Pipeline class
class HistoricalQuestionRetrievalPipeline:
    """
    Historical Question Retrieval Pipeline using LangGraph
    Retrieves cached query results for similar previous questions
    """
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.app = create_historical_retrieval_graph()
    
    async def run(
        self,
        query: str,
        project_id: str,
        limit: int = 5,
        similarity_threshold: float = 0.9  # High threshold for cached matches
    ) -> Dict[str, Any]:
        """
        Run the historical question retrieval pipeline
        
        Args:
            query: User's natural language question
            project_id: Project/schema identifier
            limit: Maximum number of results
            similarity_threshold: Minimum similarity score (0-1). Default 0.9 for high confidence.
            
        Returns:
            Dictionary with formatted_output containing documents list
        """
        self.logger.info(f"Running Historical Question Retrieval Pipeline for: {query[:50]}...")
        
        try:
            result = await self.app.ainvoke({
                "query": query,
                "project_id": project_id,
                "limit": limit,
                "similarity_threshold": similarity_threshold
            })
            
            self.logger.info("Pipeline completed successfully")
            return {
                "formatted_output": result.get('formatted_output', {"documents": []})
            }
            
        except Exception as e:
            self.logger.error(f"Pipeline failed: {e}")
            raise
