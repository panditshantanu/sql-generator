"""
Intent Classification Pipeline
Classifies user queries to determine if they need SQL generation
"""

from typing import TypedDict, Optional, List, Dict, Any, Literal
from langgraph.graph import StateGraph, END
import logging
from jinja2 import Template

logger = logging.getLogger(__name__)


# Define pipeline state
class IntentClassificationState(TypedDict):
    """State for intent classification pipeline"""
    # Inputs
    query: str
    histories: Optional[List[Dict[str, str]]]  # [{question, sql}]
    project_id: str
    
    # Intermediate
    sample_tables: List[str]
    sample_ddls: List[str]
    sql_samples: List[Dict]
    instructions: List[Dict]
    prompt: str
    llm_response: Optional[Dict[str, Any]]
    
    # Outputs
    intent: Optional[Literal["TEXT_TO_SQL", "MISLEADING_QUERY", "GENERAL", "USER_GUIDE"]]
    rephrased_question: Optional[str]
    reasoning: Optional[str]
    error: Optional[str]


# Node functions
async def retrieve_sample_schema_node(state: IntentClassificationState) -> Dict:
    """Step 1: Get 3 sample tables for context"""
    logger.info("Retrieving sample schema for intent classification...")
    
    try:
        from pathlib import Path
        from sql_generator.mdl import ChunkRetrieval, ChunkStore
        
        chunks_dir = Path(f"data/{state['project_id']}/chunks")
        if not chunks_dir.exists():
            logger.warning(f"Chunks directory not found: {chunks_dir}")
            return {"sample_tables": [], "sample_ddls": []}
        
        store = ChunkStore(str(chunks_dir))
        retrieval = ChunkRetrieval(store)
        
        # Get 3 relevant tables for context (not exhaustive, just examples)
        tables = retrieval.find_tables(state['query'], limit=3, similarity_threshold=0.5)
        
        # Get table names and DDLs
        table_names = [t.get('metadata', {}).get('table', '') for t in tables if t.get('metadata', {}).get('type') == 'overview']
        table_names = [t for t in table_names if t]  # Filter empty
        
        # Get DDLs for these tables
        ddls = retrieval.get_ddls_for_tables(table_names[:3])
        
        logger.info(f"Retrieved {len(table_names)} sample tables for context")
        return {
            "sample_tables": table_names,
            "sample_ddls": ddls
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve sample schema: {e}")
        return {"sample_tables": [], "sample_ddls": [], "error": str(e)}


async def retrieve_context_node(state: IntentClassificationState) -> Dict:
    """Step 2: Retrieve SQL samples and instructions (parallel would be better, but simplified here)"""
    logger.info("Retrieving SQL samples and instructions...")
    
    try:
        from sql_generator.pipelines.retrieval import SqlPairsRetrievalPipeline, InstructionsRetrievalPipeline
        
        # Retrieve SQL pairs (few-shot examples)
        pairs_pipeline = SqlPairsRetrievalPipeline()
        pairs_result = await pairs_pipeline.run(
            query=state['query'],
            project_id=state['project_id'],
            limit=3,  # Just 3 examples for intent classification
            similarity_threshold=0.7
        )
        sql_samples = pairs_result['formatted_output'].get('documents', [])
        
        # Retrieve instructions
        instructions_pipeline = InstructionsRetrievalPipeline()
        instructions_result = await instructions_pipeline.run(
            query=state['query'],
            project_id=state['project_id'],
            scope="sql",
            limit=5,
            similarity_threshold=0.7
        )
        instructions = instructions_result['formatted_output'].get('documents', [])
        
        logger.info(f"Retrieved {len(sql_samples)} SQL samples and {len(instructions)} instructions")
        return {
            "sql_samples": sql_samples,
            "instructions": instructions
        }
        
    except Exception as e:
        logger.error(f"Failed to retrieve context: {e}")
        return {"sql_samples": [], "instructions": [], "error": str(e)}


async def build_prompt_node(state: IntentClassificationState) -> Dict:
    """Step 3: Build the intent classification prompt"""
    logger.info("Building intent classification prompt...")
    
    try:
        from sql_generator.llm.prompts import INTENT_CLASSIFICATION_USER_TEMPLATE
        
        # Build user prompt with Jinja2
        template = Template(INTENT_CLASSIFICATION_USER_TEMPLATE)
        
        # Format instructions for prompt (just the instruction text)
        instructions_formatted = [instr.get('instruction', '') for instr in state.get('instructions', [])]
        
        user_prompt = template.render(
            query=state['query'],
            db_schemas=state.get('sample_ddls', []),
            sql_samples=state.get('sql_samples', []),
            instructions=instructions_formatted,
            histories=state.get('histories', [])
        )
        
        logger.info("Intent classification prompt built successfully")
        return {"prompt": user_prompt}
        
    except Exception as e:
        logger.error(f"Failed to build prompt: {e}")
        return {"error": f"Prompt building failed: {str(e)}"}


async def classify_intent_node(state: IntentClassificationState) -> Dict:
    """Step 4: Call LLM to classify intent"""
    if state.get('error'):
        return {}
    
    logger.info("Classifying intent with LLM...")
    
    try:
        from sql_generator.llm import get_llm_provider
        from sql_generator.llm.prompts import INTENT_CLASSIFICATION_SYSTEM_PROMPT
        
        # Get LLM provider (using Ollama)
        llm = get_llm_provider("ollama", "llama2:7b")
        
        # Define response schema
        response_schema = {
            "type": "object",
            "properties": {
                "rephrased_question": {"type": "string"},
                "reasoning": {"type": "string"},
                "intent": {
                    "type": "string",
                    "enum": ["TEXT_TO_SQL", "MISLEADING_QUERY", "GENERAL", "USER_GUIDE"]
                }
            },
            "required": ["rephrased_question", "reasoning", "intent"]
        }
        
        # Call LLM with structured output
        response = await llm.generate_structured(
            prompt=state['prompt'],
            response_schema=response_schema,
            system_prompt=INTENT_CLASSIFICATION_SYSTEM_PROMPT,
            temperature=0.0,
            max_tokens=500
        )
        
        logger.info(f"Intent classified as: {response.get('intent')}")
        return {"llm_response": response}
        
    except Exception as e:
        logger.error(f"Failed to classify intent: {e}")
        return {"error": f"Intent classification failed: {str(e)}"}


async def post_process_node(state: IntentClassificationState) -> Dict:
    """Step 5: Extract and format results"""
    if state.get('error'):
        return {}
    
    logger.info("Post-processing intent classification results...")
    
    try:
        llm_response = state.get('llm_response', {})
        
        return {
            "intent": llm_response.get('intent'),
            "rephrased_question": llm_response.get('rephrased_question'),
            "reasoning": llm_response.get('reasoning')
        }
        
    except Exception as e:
        logger.error(f"Failed to post-process results: {e}")
        return {"error": f"Post-processing failed: {str(e)}"}


# Build the pipeline
def create_intent_classification_pipeline():
    """Create the intent classification LangGraph pipeline"""
    graph = StateGraph(IntentClassificationState)
    
    # Add nodes
    graph.add_node("retrieve_sample_schema", retrieve_sample_schema_node)
    graph.add_node("retrieve_context", retrieve_context_node)
    graph.add_node("build_prompt", build_prompt_node)
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("post_process", post_process_node)
    
    # Define edges (sequential flow)
    graph.add_edge("retrieve_sample_schema", "retrieve_context")
    graph.add_edge("retrieve_context", "build_prompt")
    graph.add_edge("build_prompt", "classify_intent")
    graph.add_edge("classify_intent", "post_process")
    graph.add_edge("post_process", END)
    
    # Set entry point
    graph.set_entry_point("retrieve_sample_schema")
    
    return graph.compile()


class IntentClassificationPipeline:
    """
    High-level interface for intent classification
    """
    
    def __init__(self):
        self.pipeline = create_intent_classification_pipeline()
    
    async def run(
        self,
        query: str,
        project_id: str,
        histories: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Run the intent classification pipeline
        
        Args:
            query: User's question
            project_id: Project ID
            histories: Previous questions/SQLs (optional)
            
        Returns:
            Dict with intent, rephrased_question, and reasoning
        """
        initial_state = {
            "query": query,
            "histories": histories or [],
            "project_id": project_id,
            "sample_tables": [],
            "sample_ddls": [],
            "sql_samples": [],
            "instructions": [],
            "prompt": "",
            "llm_response": None,
            "intent": None,
            "rephrased_question": None,
            "reasoning": None,
            "error": None
        }
        
        result = await self.pipeline.ainvoke(initial_state)
        
        return {
            "intent": result.get("intent"),
            "rephrased_question": result.get("rephrased_question"),
            "reasoning": result.get("reasoning"),
            "sample_ddls": result.get("sample_ddls", []),
            "error": result.get("error")
        }
