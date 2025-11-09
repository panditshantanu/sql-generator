"""
DB Schema Retrieval Pipeline
Retrieves relevant database schema information using LangGraph
"""

from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
import logging

logger = logging.getLogger(__name__)


# Define pipeline state
class DBSchemaRetrievalState(TypedDict):
    """State for DB schema retrieval pipeline"""
    # Inputs
    query: str
    project_id: str
    enable_column_pruning: bool
    histories: Optional[List[Dict[str, str]]]
    
    # Intermediate results
    query_embedding: Optional[Any]
    table_results: Optional[List[Dict]]
    table_names: Optional[List[str]]
    schema_ddls: Optional[List[str]]
    pruned_ddls: Optional[List[str]]
    
    # Outputs
    retrieval_results: Optional[List[Dict[str, str]]]
    has_calculated_field: bool
    has_metric: bool
    has_json_field: bool
    error: Optional[str]


# Node functions
async def embed_query_node(state: DBSchemaRetrievalState) -> Dict:
    """Step 1: Embed the user query"""
    logger.info(f"Embedding query: {state['query'][:50]}...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        # Combine history with current query if present
        query_text = state['query']
        if state.get('histories'):
            previous_queries = [h['question'] for h in state['histories']]
            query_text = "\n".join(previous_queries) + "\n" + query_text
        
        encoder = SentenceTransformer("all-MiniLM-L6-v2")
        embedding = encoder.encode(query_text)
        
        logger.info("Query embedded successfully")
        return {"query_embedding": embedding}
        
    except Exception as e:
        logger.error(f"Failed to embed query: {e}")
        return {"error": f"Embedding failed: {str(e)}"}


async def retrieve_tables_node(state: DBSchemaRetrievalState) -> Dict:
    """Step 2: Retrieve relevant tables based on query"""
    if state.get('error'):
        return {}
    
    logger.info("Retrieving relevant tables...")
    
    try:
        from sql_generator.mdl import ChunkRetrieval, ChunkStore
        from sql_generator.config import get_config
        from pathlib import Path
        
        # Get configuration
        config = get_config()
        
        # Initialize store and retrieval
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        if not chunks_dir.exists():
            raise FileNotFoundError(f"Chunks directory not found: {chunks_dir}")
        
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        
        # Find relevant tables with similarity threshold
        tables = retrieval.find_tables(
            state['query'], 
            limit=config.retrieval.table_retrieval_size,
            similarity_threshold=config.retrieval.table_similarity_threshold
        )
        
        # Extract table names
        table_names = []
        for t in tables:
            if t.get('metadata', {}).get('type') == 'overview':
                table_name = t['metadata'].get('table')
                if table_name:
                    table_names.append(table_name)
        
        logger.info(f"Found {len(table_names)} relevant tables (threshold: {config.retrieval.table_similarity_threshold})")
        return {
            "table_results": tables,
            "table_names": table_names
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve tables: {e}")
        return {"error": f"Table retrieval failed: {str(e)}"}


async def retrieve_schemas_node(state: DBSchemaRetrievalState) -> Dict:
    """Step 3: Get full DDL schemas for retrieved tables"""
    if state.get('error') or not state.get('table_names'):
        return {}
    
    logger.info(f"Retrieving schemas for {len(state['table_names'])} tables...")
    
    try:
        from sql_generator.mdl import ChunkRetrieval, ChunkStore
        from pathlib import Path
        
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        
        # Get DDLs for the tables
        ddls = retrieval.get_ddls_for_tables(state['table_names'])
        
        logger.info(f"Retrieved {len(ddls)} schema DDLs")
        return {
            "schema_ddls": ddls,
            "has_calculated_field": False,  # TODO: Detect calculated fields
            "has_metric": False,            # TODO: Detect metrics
            "has_json_field": False         # TODO: Detect JSON fields
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve schemas: {e}")
        return {"error": f"Schema retrieval failed: {str(e)}"}


async def prune_columns_node(state: DBSchemaRetrievalState) -> Dict:
    """Step 4: Prune unnecessary columns using LLM (optional)"""
    if state.get('error') or not state.get('schema_ddls'):
        return {}
    
    if not state.get('enable_column_pruning'):
        logger.info("Column pruning disabled, using full schemas")
        return {"pruned_ddls": state['schema_ddls']}
    
    logger.info("Pruning columns with LLM...")
    
    try:
        from sql_generator.llm import get_llm_provider
        from sql_generator.mdl import ChunkRetrieval, ChunkStore
        from pathlib import Path
        
        llm = get_llm_provider("ollama", "codellama:7b")
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        
        # Prune columns
        pruned = retrieval.prune_columns_sync(
            query=state['query'],
            table_ddls=state['schema_ddls'],
            llm_provider=llm,
            table_names=state['table_names']
        )
        
        logger.info("Column pruning completed")
        return {"pruned_ddls": pruned}
        
    except Exception as e:
        logger.warning(f"Column pruning failed, falling back to full schemas: {e}")
        return {"pruned_ddls": state['schema_ddls']}


async def format_output_node(state: DBSchemaRetrievalState) -> Dict:
    """Step 5: Format final output"""
    if state.get('error'):
        return {"retrieval_results": []}
    
    logger.info("Formatting retrieval results...")
    
    # Use pruned DDLs if available, otherwise use original schemas
    final_ddls = state.get('pruned_ddls') or state.get('schema_ddls', [])
    table_names = state.get('table_names', [])
    
    # Format results
    retrieval_results = []
    for table_name, ddl in zip(table_names, final_ddls):
        retrieval_results.append({
            "table_name": table_name,
            "table_ddl": ddl
        })
    
    logger.info(f"Formatted {len(retrieval_results)} retrieval results")
    return {"retrieval_results": retrieval_results}


# Decision function
def should_prune_columns(state: DBSchemaRetrievalState) -> str:
    """Decide whether to prune columns"""
    if state.get('error'):
        return "format"
    if state.get('enable_column_pruning') and state.get('schema_ddls'):
        return "prune"
    return "format"


# Build the pipeline graph
def create_db_schema_retrieval_graph() -> StateGraph:
    """Create the DB schema retrieval workflow graph"""
    workflow = StateGraph(DBSchemaRetrievalState)
    
    # Add nodes
    workflow.add_node("embed_query", embed_query_node)
    workflow.add_node("retrieve_tables", retrieve_tables_node)
    workflow.add_node("retrieve_schemas", retrieve_schemas_node)
    workflow.add_node("prune_columns", prune_columns_node)
    workflow.add_node("format_output", format_output_node)
    
    # Define flow
    workflow.set_entry_point("embed_query")
    workflow.add_edge("embed_query", "retrieve_tables")
    workflow.add_edge("retrieve_tables", "retrieve_schemas")
    
    # Conditional edge: prune or skip
    workflow.add_conditional_edges(
        "retrieve_schemas",
        should_prune_columns,
        {
            "prune": "prune_columns",
            "format": "format_output"
        }
    )
    workflow.add_edge("prune_columns", "format_output")
    workflow.add_edge("format_output", END)
    
    return workflow.compile()


# Pipeline class
class DBSchemaRetrievalPipeline:
    """
    DB Schema Retrieval Pipeline using LangGraph
    Semantic search for relevant database tables and columns
    """
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.app = create_db_schema_retrieval_graph()
    
    async def run(
        self,
        query: str,
        project_id: str,
        enable_column_pruning: bool = False,
        histories: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Run the DB schema retrieval pipeline
        
        Args:
            query: User's natural language question
            project_id: Project/schema identifier
            enable_column_pruning: Whether to use LLM for column pruning
            histories: Previous conversation history
            
        Returns:
            Dictionary with retrieval_results and metadata
        """
        self.logger.info(f"Running DB Schema Retrieval Pipeline for: {query[:50]}...")
        
        try:
            result = await self.app.ainvoke({
                "query": query,
                "project_id": project_id,
                "enable_column_pruning": enable_column_pruning,
                "histories": histories or [],
                "has_calculated_field": False,
                "has_metric": False,
                "has_json_field": False
            })
            
            self.logger.info("Pipeline completed successfully")
            return {
                "construct_retrieval_results": {
                    "retrieval_results": result.get('retrieval_results', []),
                    "has_calculated_field": result.get('has_calculated_field', False),
                    "has_metric": result.get('has_metric', False),
                    "has_json_field": result.get('has_json_field', False)
                }
            }
            
        except Exception as e:
            self.logger.error(f"Pipeline failed: {e}")
            raise
