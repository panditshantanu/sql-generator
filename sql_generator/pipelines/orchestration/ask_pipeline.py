"""
Ask Pipeline - Main Orchestration
Coordinates all sub-pipelines for text-to-SQL generation:
1. Historical Check (early exit if match)
2. Intent Classification (filter non-SQL)
3. SQL Pairs Retrieval (examples)
4. Instructions Retrieval (rules)
5. DB Schema Retrieval (context)
6. SQL Reasoning (plan)
"""

from typing import TypedDict, Optional, List, Dict, Any, Literal
from langgraph.graph import StateGraph, END
import logging

logger = logging.getLogger(__name__)


# Define pipeline state
class AskPipelineState(TypedDict):
    """State for the main Ask pipeline"""
    # Input
    query: str
    project_id: str
    histories: Optional[List[Dict[str, str]]]
    enable_column_pruning: bool
    
    # Stage 1: Historical Check
    historical_result: Optional[Dict]
    should_exit_early: bool
    cached_sql: Optional[str]
    
    # Stage 2: Intent Classification
    intent: Optional[Literal["TEXT_TO_SQL", "MISLEADING_QUERY", "GENERAL", "USER_GUIDE"]]
    rephrased_question: Optional[str]
    intent_reasoning: Optional[str]
    
    # Stage 3: Retrieval (parallel in production, sequential here for simplicity)
    sql_samples: List[Dict]
    instructions: List[Dict]
    
    # Stage 4: DB Schema Retrieval
    table_names: List[str]
    table_ddls: List[str]
    
    # Stage 5: SQL Reasoning
    reasoning: Optional[str]
    
    # Status and error tracking
    status: Literal["understanding", "searching", "planning", "finished", "failed"]
    error: Optional[str]
    error_type: Optional[str]


# Node functions
async def historical_check_node(state: AskPipelineState) -> Dict:
    """Stage 1: Check for exact or similar historical queries"""
    logger.info("=" * 60)
    logger.info("STAGE 1: Historical Check")
    logger.info("=" * 60)
    
    try:
        from sql_generator.pipelines.retrieval import HistoricalQuestionRetrievalPipeline
        
        pipeline = HistoricalQuestionRetrievalPipeline()
        result = await pipeline.run(
            query=state['query'],
            project_id=state['project_id'],
            limit=1,  # Just need top 1
            similarity_threshold=0.9  # High threshold for exact match
        )
        
        historical_docs = result['formatted_output'].get('documents', [])
        
        if historical_docs and len(historical_docs) > 0:
            # Found a high-similarity match
            match = historical_docs[0]
            similarity = match.get('similarity', 0)
            
            if similarity >= 0.9:
                logger.info(f"✅ Found historical match (similarity: {similarity:.2f})")
                logger.info(f"   Cached SQL: {match.get('sql', '')[:100]}...")
                return {
                    "historical_result": match,
                    "should_exit_early": True,
                    "cached_sql": match.get('sql'),
                    "status": "finished"
                }
        
        logger.info("No high-similarity historical match found, continuing workflow...")
        return {
            "historical_result": None,
            "should_exit_early": False,
            "status": "understanding"
        }
        
    except Exception as e:
        logger.error(f"Historical check failed: {e}")
        return {
            "historical_result": None,
            "should_exit_early": False,
            "status": "understanding",
            "error": str(e)
        }


async def intent_classification_node(state: AskPipelineState) -> Dict:
    """Stage 2: Classify user intent"""
    logger.info("\n" + "=" * 60)
    logger.info("STAGE 2: Intent Classification")
    logger.info("=" * 60)
    
    try:
        from sql_generator.pipelines.generation import IntentClassificationPipeline
        
        pipeline = IntentClassificationPipeline()
        result = await pipeline.run(
            query=state['query'],
            project_id=state['project_id'],
            histories=state.get('histories', [])
        )
        
        intent = result.get('intent')
        rephrased = result.get('rephrased_question')
        reasoning = result.get('reasoning')
        
        logger.info(f"Intent: {intent}")
        logger.info(f"Rephrased: {rephrased}")
        logger.info(f"Reasoning: {reasoning}")
        
        if intent == "TEXT_TO_SQL":
            logger.info("✅ Intent is TEXT_TO_SQL, continuing to retrieval...")
            return {
                "intent": intent,
                "rephrased_question": rephrased,
                "intent_reasoning": reasoning,
                "status": "searching"
            }
        else:
            logger.info(f"⚠️ Intent is {intent}, stopping workflow (no SQL needed)")
            return {
                "intent": intent,
                "rephrased_question": rephrased,
                "intent_reasoning": reasoning,
                "status": "finished",
                "error_type": f"NON_SQL_INTENT_{intent}"
            }
        
    except Exception as e:
        logger.error(f"Intent classification failed: {e}")
        # Continue anyway on error
        return {
            "intent": "TEXT_TO_SQL",
            "status": "searching",
            "error": str(e)
        }


async def parallel_retrieval_node(state: AskPipelineState) -> Dict:
    """Stage 3: Retrieve SQL samples and instructions"""
    logger.info("\n" + "=" * 60)
    logger.info("STAGE 3: SQL Pairs & Instructions Retrieval")
    logger.info("=" * 60)
    
    try:
        from sql_generator.pipelines.retrieval import SqlPairsRetrievalPipeline, InstructionsRetrievalPipeline
        
        # Use rephrased question if available
        query = state.get('rephrased_question') or state['query']
        
        # SQL Pairs Retrieval
        logger.info("Retrieving SQL pairs...")
        pairs_pipeline = SqlPairsRetrievalPipeline()
        pairs_result = await pairs_pipeline.run(
            query=query,
            project_id=state['project_id'],
            limit=5,
            similarity_threshold=0.7
        )
        sql_samples = pairs_result['formatted_output'].get('documents', [])
        logger.info(f"✅ Retrieved {len(sql_samples)} SQL pair examples")
        
        # Instructions Retrieval
        logger.info("Retrieving instructions...")
        instructions_pipeline = InstructionsRetrievalPipeline()
        instructions_result = await instructions_pipeline.run(
            query=query,
            project_id=state['project_id'],
            scope="sql",
            limit=10,
            similarity_threshold=0.7
        )
        instructions = instructions_result['formatted_output'].get('documents', [])
        logger.info(f"✅ Retrieved {len(instructions)} instructions")
        
        return {
            "sql_samples": sql_samples,
            "instructions": instructions
        }
        
    except Exception as e:
        logger.error(f"Parallel retrieval failed: {e}")
        return {
            "sql_samples": [],
            "instructions": [],
            "error": str(e)
        }


async def db_schema_retrieval_node(state: AskPipelineState) -> Dict:
    """Stage 4: Retrieve relevant database schemas"""
    logger.info("\n" + "=" * 60)
    logger.info("STAGE 4: DB Schema Retrieval")
    logger.info("=" * 60)
    
    try:
        from sql_generator.pipelines.retrieval import DBSchemaRetrievalPipeline
        
        # Use rephrased question if available
        query = state.get('rephrased_question') or state['query']
        
        pipeline = DBSchemaRetrievalPipeline()
        result = await pipeline.run(
            query=query,
            project_id=state['project_id'],
            enable_column_pruning=state.get('enable_column_pruning', False),
            histories=state.get('histories', [])
        )
        
        retrieval_results = result.get('construct_retrieval_results', {}).get('retrieval_results', [])
        
        table_names = [r['table_name'] for r in retrieval_results]
        table_ddls = [r['table_ddl'] for r in retrieval_results]
        
        logger.info(f"✅ Retrieved {len(table_names)} tables: {', '.join(table_names)}")
        
        if not table_names:
            logger.warning("⚠️ No relevant tables found!")
            return {
                "table_names": [],
                "table_ddls": [],
                "status": "failed",
                "error_type": "NO_RELEVANT_DATA"
            }
        
        return {
            "table_names": table_names,
            "table_ddls": table_ddls,
            "status": "planning"
        }
        
    except Exception as e:
        logger.error(f"DB schema retrieval failed: {e}")
        return {
            "table_names": [],
            "table_ddls": [],
            "status": "failed",
            "error": str(e),
            "error_type": "RETRIEVAL_FAILED"
        }


async def sql_reasoning_node(state: AskPipelineState) -> Dict:
    """Stage 5: Generate step-by-step SQL reasoning"""
    logger.info("\n" + "=" * 60)
    logger.info("STAGE 5: SQL Reasoning Generation")
    logger.info("=" * 60)
    
    try:
        from sql_generator.pipelines.generation import SQLReasoningPipeline
        
        # Use rephrased question if available
        query = state.get('rephrased_question') or state['query']
        
        pipeline = SQLReasoningPipeline()
        result = await pipeline.run(
            query=query,
            contexts=state.get('table_ddls', []),
            sql_samples=state.get('sql_samples', []),
            instructions=state.get('instructions', []),
            histories=state.get('histories', [])
        )
        
        reasoning = result.get('reasoning', '')
        
        logger.info(f"✅ Generated reasoning plan ({len(reasoning)} chars)")
        logger.info(f"\n{reasoning}\n")
        
        return {
            "reasoning": reasoning,
            "status": "finished"
        }
        
    except Exception as e:
        logger.error(f"SQL reasoning failed: {e}")
        return {
            "reasoning": None,
            "status": "failed",
            "error": str(e),
            "error_type": "REASONING_FAILED"
        }


# Conditional edge functions
def should_exit_after_historical(state: AskPipelineState) -> str:
    """Decide if we should exit after historical check"""
    if state.get('should_exit_early'):
        return "exit"
    return "continue"


def should_exit_after_intent(state: AskPipelineState) -> str:
    """Decide if we should exit after intent classification"""
    intent = state.get('intent')
    if intent and intent != "TEXT_TO_SQL":
        return "exit"
    return "continue"


def should_exit_after_schema(state: AskPipelineState) -> str:
    """Decide if we should exit after schema retrieval"""
    if not state.get('table_ddls') or len(state.get('table_ddls', [])) == 0:
        return "exit"
    return "continue"


# Build the pipeline
def create_ask_pipeline():
    """Create the main Ask orchestration pipeline"""
    graph = StateGraph(AskPipelineState)
    
    # Add nodes for each stage
    graph.add_node("historical_check", historical_check_node)
    graph.add_node("intent_classification", intent_classification_node)
    graph.add_node("parallel_retrieval", parallel_retrieval_node)
    graph.add_node("db_schema_retrieval", db_schema_retrieval_node)
    graph.add_node("sql_reasoning", sql_reasoning_node)
    
    # Conditional edges with early exit logic
    graph.add_conditional_edges(
        "historical_check",
        should_exit_after_historical,
        {
            "exit": END,
            "continue": "intent_classification"
        }
    )
    
    graph.add_conditional_edges(
        "intent_classification",
        should_exit_after_intent,
        {
            "exit": END,
            "continue": "parallel_retrieval"
        }
    )
    
    graph.add_conditional_edges(
        "db_schema_retrieval",
        should_exit_after_schema,
        {
            "exit": END,
            "continue": "sql_reasoning"
        }
    )
    
    # Sequential edges
    graph.add_edge("parallel_retrieval", "db_schema_retrieval")
    graph.add_edge("sql_reasoning", END)
    
    # Set entry point
    graph.set_entry_point("historical_check")
    
    return graph.compile()


class AskPipeline:
    """
    Main orchestration pipeline for text-to-SQL generation
    """
    
    def __init__(self):
        self.pipeline = create_ask_pipeline()
    
    async def run(
        self,
        query: str,
        project_id: str,
        histories: Optional[List[Dict[str, str]]] = None,
        enable_column_pruning: bool = False
    ) -> Dict[str, Any]:
        """
        Run the complete Ask pipeline
        
        Args:
            query: User's question
            project_id: Project ID
            histories: Previous Q&A pairs (optional)
            enable_column_pruning: Enable LLM-based column pruning (optional)
            
        Returns:
            Complete pipeline results with all stages
        """
        logger.info("🚀 Starting Ask Pipeline")
        logger.info(f"Query: {query}")
        logger.info(f"Project: {project_id}")
        
        initial_state = {
            "query": query,
            "project_id": project_id,
            "histories": histories or [],
            "enable_column_pruning": enable_column_pruning,
            "historical_result": None,
            "should_exit_early": False,
            "cached_sql": None,
            "intent": None,
            "rephrased_question": None,
            "intent_reasoning": None,
            "sql_samples": [],
            "instructions": [],
            "table_names": [],
            "table_ddls": [],
            "reasoning": None,
            "status": "understanding",
            "error": None,
            "error_type": None
        }
        
        result = await self.pipeline.ainvoke(initial_state)
        
        logger.info("\n" + "=" * 60)
        logger.info("🎉 PIPELINE COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Final Status: {result.get('status')}")
        
        return result
