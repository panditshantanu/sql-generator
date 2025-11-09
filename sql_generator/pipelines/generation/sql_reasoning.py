"""
SQL Reasoning Pipeline  
Generates step-by-step reasoning plan before SQL generation (Chain-of-Thought)
"""

from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
import logging
from jinja2 import Template
from datetime import datetime

logger = logging.getLogger(__name__)


# Define pipeline state
class SQLReasoningState(TypedDict):
    """State for SQL reasoning pipeline"""
    # Inputs
    query: str
    contexts: List[str]  # DDL schemas
    sql_samples: List[Dict]
    instructions: List[Dict]
    histories: Optional[List[Dict[str, str]]]
    
    # Intermediate
    prompt: str
    llm_response: Optional[str]
    
    # Outputs
    reasoning: str
    error: Optional[str]


# Node functions
async def build_prompt_node(state: SQLReasoningState) -> Dict:
    """Step 1: Build the SQL reasoning prompt"""
    logger.info("Building SQL reasoning prompt...")
    
    try:
        from sql_generator.llm.prompts import SQL_REASONING_USER_TEMPLATE
        
        # Build user prompt with Jinja2
        template = Template(SQL_REASONING_USER_TEMPLATE)
        
        # Format instructions for prompt (just the instruction text)
        instructions_formatted = [instr.get('instruction', '') for instr in state.get('instructions', [])]
        
        # Get current time for context
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        user_prompt = template.render(
            query=state['query'],
            documents=state.get('contexts', []),
            sql_samples=state.get('sql_samples', []),
            instructions=instructions_formatted,
            current_time=current_time
        )
        
        logger.info("SQL reasoning prompt built successfully")
        return {"prompt": user_prompt}
        
    except Exception as e:
        logger.error(f"Failed to build prompt: {e}")
        return {"error": f"Prompt building failed: {str(e)}"}


async def generate_reasoning_node(state: SQLReasoningState) -> Dict:
    """Step 2: Call LLM to generate reasoning"""
    if state.get('error'):
        return {}
    
    logger.info("Generating SQL reasoning with LLM...")
    
    try:
        from sql_generator.llm import get_llm_provider
        from sql_generator.llm.prompts import SQL_REASONING_SYSTEM_PROMPT
        
        # Get LLM provider (using Ollama)
        llm = get_llm_provider("ollama", "llama2:7b")
        
        # Call LLM for reasoning (plain text, not structured)
        response = await llm.generate(
            prompt=state['prompt'],
            system_prompt=SQL_REASONING_SYSTEM_PROMPT,
            temperature=0.0,
            max_tokens=1000  # Reasoning can be longer
        )
        
        logger.info(f"Generated reasoning ({len(response)} chars)")
        return {"llm_response": response}
        
    except Exception as e:
        logger.error(f"Failed to generate reasoning: {e}")
        return {"error": f"Reasoning generation failed: {str(e)}"}


async def post_process_node(state: SQLReasoningState) -> Dict:
    """Step 3: Clean up and format reasoning"""
    if state.get('error'):
        return {}
    
    logger.info("Post-processing SQL reasoning...")
    
    try:
        reasoning = state.get('llm_response', '')
        
        # Clean up reasoning
        # Remove markdown code blocks if present
        reasoning = reasoning.replace('```markdown', '').replace('```', '')
        reasoning = reasoning.strip()
        
        logger.info("SQL reasoning formatted successfully")
        return {"reasoning": reasoning}
        
    except Exception as e:
        logger.error(f"Failed to post-process reasoning: {e}")
        return {"error": f"Post-processing failed: {str(e)}"}


# Build the pipeline
def create_sql_reasoning_pipeline():
    """Create the SQL reasoning LangGraph pipeline"""
    graph = StateGraph(SQLReasoningState)
    
    # Add nodes
    graph.add_node("build_prompt", build_prompt_node)
    graph.add_node("generate_reasoning", generate_reasoning_node)
    graph.add_node("post_process", post_process_node)
    
    # Define edges (sequential flow)
    graph.add_edge("build_prompt", "generate_reasoning")
    graph.add_edge("generate_reasoning", "post_process")
    graph.add_edge("post_process", END)
    
    # Set entry point
    graph.set_entry_point("build_prompt")
    
    return graph.compile()


class SQLReasoningPipeline:
    """
    High-level interface for SQL reasoning generation
    """
    
    def __init__(self):
        self.pipeline = create_sql_reasoning_pipeline()
    
    async def run(
        self,
        query: str,
        contexts: List[str],
        sql_samples: Optional[List[Dict]] = None,
        instructions: Optional[List[Dict]] = None,
        histories: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Run the SQL reasoning pipeline
        
        Args:
            query: User's question
            contexts: DDL schemas (from DB schema retrieval)
            sql_samples: SQL pair examples (optional)
            instructions: User instructions (optional)
            histories: Previous questions/SQLs (optional)
            
        Returns:
            Dict with reasoning plan
        """
        initial_state = {
            "query": query,
            "contexts": contexts,
            "sql_samples": sql_samples or [],
            "instructions": instructions or [],
            "histories": histories or [],
            "prompt": "",
            "llm_response": None,
            "reasoning": "",
            "error": None
        }
        
        result = await self.pipeline.ainvoke(initial_state)
        
        return {
            "reasoning": result.get("reasoning", ""),
            "error": result.get("error")
        }
