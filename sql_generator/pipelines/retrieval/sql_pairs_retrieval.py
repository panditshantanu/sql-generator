"""
SQL Pairs Retrieval Pipeline
Retrieves relevant SQL example pairs using LangGraph
"""

from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
import logging

logger = logging.getLogger(__name__)


# Define pipeline state
class SqlPairsRetrievalState(TypedDict):
    """State for SQL pairs retrieval pipeline"""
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
async def embed_query_node(state: SqlPairsRetrievalState) -> Dict:
    """Step 1: Embed the query"""
    logger.info(f"Embedding query for SQL pairs search: {state['query'][:50]}...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        encoder = SentenceTransformer("all-MiniLM-L6-v2")
        embedding = encoder.encode(state['query'])
        
        return {"query_embedding": embedding}
        
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return {"error": f"Embedding failed: {str(e)}"}


async def retrieve_sql_pairs_node(state: SqlPairsRetrievalState) -> Dict:
    """Step 2: Search for similar SQL pairs"""
    if state.get('error'):
        return {}
    
    logger.info("Searching for SQL pairs...")
    
    try:
        from sql_generator.mdl import SqlPairsRetrieval, ChunkRetrieval, ChunkStore
        from pathlib import Path
        
        # Initialize components
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        if not chunks_dir.exists():
            logger.warning(f"Chunks directory not found: {chunks_dir}")
            return {"raw_results": []}
        
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        pairs_retrieval = SqlPairsRetrieval(store, retrieval)
        
        # Search for relevant SQL pairs
        results = pairs_retrieval.get_relevant_examples(
            query=state['query'],
            limit=state.get('limit', 3)
        )
        
        logger.info(f"Found {len(results)} SQL pairs")
        return {"raw_results": results}
        
    except Exception as e:
        logger.error(f"SQL pairs retrieval failed: {e}")
        return {"error": f"SQL pairs retrieval failed: {str(e)}"}


async def filter_by_score_node(state: SqlPairsRetrievalState) -> Dict:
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


async def format_output_node(state: SqlPairsRetrievalState) -> Dict:
    """Step 4: Format output"""
    if state.get('error'):
        return {"formatted_output": {"documents": []}}
    
    results = state.get('filtered_results', [])
    logger.info(f"Formatting {len(results)} SQL pairs...")
    
    # Format documents
    documents = []
    for result in results:
        documents.append({
            "question": result.get('question', ''),
            "sql": result.get('sql', '')
        })
    
    return {"formatted_output": {"documents": documents}}


# Build the pipeline graph
def create_sql_pairs_retrieval_graph() -> StateGraph:
    """Create the SQL pairs retrieval workflow graph"""
    workflow = StateGraph(SqlPairsRetrievalState)
    
    # Add nodes
    workflow.add_node("embed_query", embed_query_node)
    workflow.add_node("retrieve_sql_pairs", retrieve_sql_pairs_node)
    workflow.add_node("filter_by_score", filter_by_score_node)
    workflow.add_node("format_output", format_output_node)
    
    # Define flow
    workflow.set_entry_point("embed_query")
    workflow.add_edge("embed_query", "retrieve_sql_pairs")
    workflow.add_edge("retrieve_sql_pairs", "filter_by_score")
    workflow.add_edge("filter_by_score", "format_output")
    workflow.add_edge("format_output", END)
    
    return workflow.compile()


# Pipeline class
class SqlPairsRetrievalPipeline:
    """
    SQL Pairs Retrieval Pipeline using LangGraph
    Retrieves similar question-SQL pair examples for few-shot learning
    """
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.app = create_sql_pairs_retrieval_graph()
    
    async def run(
        self,
        query: str,
        project_id: str,
        limit: int = 3,
        similarity_threshold: float = 0.7
    ) -> Dict[str, Any]:
        """
        Run the SQL pairs retrieval pipeline
        
        Args:
            query: User's natural language question
            project_id: Project/schema identifier
            limit: Maximum number of examples to retrieve
            similarity_threshold: Minimum similarity score (0-1)
            
        Returns:
            Dictionary with formatted_output containing documents list
        """
        self.logger.info(f"Running SQL Pairs Retrieval Pipeline for: {query[:50]}...")
        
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
