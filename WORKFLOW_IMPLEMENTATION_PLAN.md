# 🎯 Workflow Implementation Plan - Match Wren AI Flow

**Goal:** Implement the complete Wren AI workflow up to SQL Reasoning (excluding SQL generation)

**Date:** November 10, 2025

---

## 📋 Target Workflow

```
Query → Historical Check (early exit if match) ✅ 85% Done
     → Intent Classification (filter non-SQL) ❌ 0% Done
     → SQL Pairs Retrieval (examples) ✅ 90% Done
     → Instructions Retrieval (rules) ❌ 0% Done
     → DB Schema Retrieval (context) ✅ 90% Done
     → SQL Reasoning (plan) ❌ 0% Done
```

---

## ✅ WHAT WE HAVE (Already Implemented)

### 1. Historical Check Pipeline - 85% Complete
**Files:**
- `sql_generator/mdl/historical_queries_retrieval.py`
- `sql_generator/pipelines/retrieval/historical_question_retrieval.py`

**Features:**
- ✅ Semantic search for historical queries
- ✅ Similarity threshold filtering (0.7 default)
- ✅ Returns {question, summary, sql, viewId}
- ✅ LangGraph pipeline implementation

**Gap:**
- ❌ Not integrated with early exit logic in main orchestration

---

### 2. SQL Pairs Retrieval Pipeline - 90% Complete
**Files:**
- `sql_generator/mdl/sql_pairs_retrieval.py`
- `sql_generator/pipelines/retrieval/sql_pairs_retrieval.py`

**Features:**
- ✅ Semantic search for similar Q-SQL pairs
- ✅ Similarity threshold filtering (0.7 default)
- ✅ Returns {question, sql} for few-shot examples
- ✅ LangGraph pipeline implementation

**Gap:**
- ❌ No external SQL pairs integration (sql_pairs.json)
- ❌ No boilerplate matching from MDL

---

### 3. DB Schema Retrieval Pipeline - 90% Complete
**Files:**
- `sql_generator/pipelines/retrieval/db_schema_retrieval.py`
- `sql_generator/mdl/retrieval.py`

**Features:**
- ✅ Query embedding
- ✅ Semantic table search
- ✅ Schema DDL construction
- ✅ Column pruning with LLM
- ✅ LangGraph pipeline with 5 nodes

**Gaps:**
- ❌ No token budget checking (tiktoken)
- ❌ Special field detection incomplete (calculated_field, metric, json)

---

## ❌ WHAT WE NEED TO BUILD

### 1. Intent Classification Pipeline - PRIORITY HIGH 🔥

**Purpose:** Filter out non-SQL queries early to save tokens and provide better UX

**File to Create:** `sql_generator/pipelines/generation/intent_classification.py`

**Wren AI Implementation:**
```python
# File: reference-wrenai/wren-ai-service/src/pipelines/generation/intent_classification.py
# Lines: 401 total

# Classifies into 4 categories:
# - TEXT_TO_SQL: Valid SQL query request
# - MISLEADING_QUERY: Irrelevant (e.g., "How are you?")
# - GENERAL: Database info questions (e.g., "What tables exist?")
# - USER_GUIDE: Wren AI feature questions (e.g., "How do I reset?")
```

**What It Does:**
1. Takes: query + histories + small schema sample + sql_samples + instructions
2. Embeds query and retrieves 3 sample tables (for context)
3. Calls LLM with intent classification prompt
4. Returns: {intent, rephrased_question, reasoning}
5. If intent != TEXT_TO_SQL → early exit, no SQL generation

**Key Features:**
- **Rephrases follow-up questions** into standalone questions
- **Detects incomplete queries** ("show me these products" without specifying)
- **Filters casual conversation** ("tell me a joke")
- **Language consistency** (responds in user's language)
- **20-word reasoning limit** (concise explanation)

**LangGraph Pipeline Structure:**
```python
class IntentClassificationState(TypedDict):
    # Inputs
    query: str
    histories: Optional[List[Dict]]
    project_id: str
    
    # Intermediate
    sample_tables: List[str]  # 3 tables for context
    sql_samples: List[Dict]
    instructions: List[Dict]
    prompt: str
    
    # Outputs
    intent: Literal["TEXT_TO_SQL", "MISLEADING_QUERY", "GENERAL", "USER_GUIDE"]
    rephrased_question: Optional[str]
    reasoning: str
    error: Optional[str]

# Nodes:
1. retrieve_sample_schema_node() - Get 3 tables for context
2. build_prompt_node() - Construct intent classification prompt
3. classify_intent_node() - Call LLM with structured output
4. post_process_node() - Extract intent, rephrased question, reasoning
```

**System Prompt:** (150+ lines)
```
### Task ###
You are an expert detective specializing in intent classification...

### Intent Definitions ###

<TEXT_TO_SQL>
- User wants SQL query
- Has complete information (tables, columns, filters)
- Examples: "Show total sales last quarter"
</TEXT_TO_SQL>

<GENERAL>
- Seeks general database info
- Missing parameters
- Examples: "What is this dataset about?"
</GENERAL>

<MISLEADING_QUERY>
- Irrelevant to database
- Casual conversation
- Examples: "How are you?"
</MISLEADING_QUERY>

<USER_GUIDE>
- Questions about Wren AI features
- Examples: "How do I reset a project?"
</USER_GUIDE>

### Output Format ###
{
    "rephrased_question": "...",
    "reasoning": "... (max 20 words)",
    "results": "TEXT_TO_SQL" | "MISLEADING_QUERY" | "GENERAL" | "USER_GUIDE"
}
```

**Structured Output:**
```python
class IntentClassificationResult(BaseModel):
    rephrased_question: str
    reasoning: str
    results: Literal["TEXT_TO_SQL", "MISLEADING_QUERY", "GENERAL", "USER_GUIDE"]

MODEL_KWARGS = {
    "response_format": {
        "type": "json_schema",
        "json_schema": {
            "name": "intent_classification",
            "schema": IntentClassificationResult.model_json_schema()
        }
    }
}
```

**Integration Points:**
- Called BEFORE DB schema retrieval (saves tokens)
- Uses sql_pairs + instructions for context
- Early exit if intent != TEXT_TO_SQL
- Rephrased question used for all subsequent steps

---

### 2. Instructions Retrieval Pipeline - PRIORITY HIGH 🔥

**Purpose:** Retrieve user-defined rules and preferences for SQL generation

**File to Create:** `sql_generator/pipelines/retrieval/instructions_retrieval.py`

**Wren AI Implementation:**
```python
# File: reference-wrenai/wren-ai-service/src/pipelines/retrieval/instructions.py
# Lines: 229 total

# Retrieves custom user instructions like:
# - "Always use ISO date format"
# - "Revenue excludes refunds"
# - "Customer IDs are called 'account_number' in reports"
```

**What It Does:**
1. Embeds user query
2. Searches instructions collection (semantic search)
3. Filters by scope ("sql" vs other scopes)
4. Filters by similarity threshold (0.7 default)
5. Also retrieves default instructions (is_default=true)
6. Returns top-k instructions

**Data Model:**
```python
# Instructions are stored as documents with metadata:
{
    "content": "User's question/context",
    "meta": {
        "instruction_id": "uuid",
        "instruction": "The actual rule/instruction",
        "scope": "sql",  # or "chat", "visualization", etc.
        "is_default": false,
        "project_id": "project_id"
    }
}
```

**LangGraph Pipeline Structure:**
```python
class InstructionsRetrievalState(TypedDict):
    # Inputs
    query: str
    project_id: str
    scope: str  # "sql", "chat", etc.
    
    # Intermediate
    query_embedding: Optional[Any]
    retrieval_results: List[Dict]
    default_instructions: List[Dict]
    
    # Outputs
    instructions: List[Dict]  # [{instruction_id, instruction, question}]
    error: Optional[str]

# Nodes:
1. count_documents_node() - Check if instructions exist
2. embed_query_node() - Embed user query
3. retrieve_instructions_node() - Semantic search (is_default=false)
4. retrieve_defaults_node() - Get default instructions (is_default=true)
5. filter_by_scope_node() - Filter to requested scope ("sql")
6. filter_by_similarity_node() - Apply threshold (0.7 default)
7. combine_and_format_node() - Merge defaults + retrieved, format output
```

**Output Format:**
```python
[
    {
        "instruction_id": "uuid",
        "instruction": "Always use ISO date format YYYY-MM-DD",
        "question": "How to format dates?"
    },
    {
        "instruction_id": "uuid",
        "instruction": "Revenue calculations exclude refunded orders",
        "question": "How to calculate revenue?"
    }
]
```

**Integration Points:**
- Retrieved in parallel with sql_pairs
- Passed to intent classification prompt
- Passed to SQL reasoning prompt
- Used in SQL generation prompt

**Indexing Pipeline Needed:**
```python
# File: sql_generator/pipelines/indexing/instructions.py
# Indexes instructions from:
# 1. Default instructions (hardcoded)
# 2. User-provided instructions (via UI/API)
# 3. Project-specific instructions
```

---

### 3. SQL Reasoning Pipeline - PRIORITY MEDIUM ⚡

**Purpose:** Generate step-by-step reasoning plan before SQL generation (Chain-of-Thought)

**File to Create:** `sql_generator/pipelines/generation/sql_reasoning.py`

**Wren AI Implementation:**
```python
# File: reference-wrenai/wren-ai-service/src/pipelines/generation/sql_generation_reasoning.py
# Lines: 177 total

# First LLM call in the workflow
# Generates reasoning BEFORE generating SQL
# Improves SQL quality through Chain-of-Thought
```

**What It Does:**
1. Takes: query + schema DDLs + sql_samples + instructions
2. Builds reasoning prompt (includes all context)
3. Calls LLM to generate step-by-step reasoning
4. Returns: Markdown reasoning plan
5. This reasoning is then passed to SQL generation

**Benefits:**
- **Improves SQL accuracy** (proven by research)
- **Makes process transparent** (users see the plan)
- **Helps with complex queries** (JOINs, aggregations, subqueries)
- **Can be streamed** to UI in real-time

**LangGraph Pipeline Structure:**
```python
class SQLReasoningState(TypedDict):
    # Inputs
    query: str
    contexts: List[str]  # DDL schemas
    sql_samples: List[Dict]
    instructions: List[Dict]
    histories: Optional[List[Dict]]  # For follow-up queries
    
    # Intermediate
    prompt: str
    
    # Outputs
    reasoning: str  # Markdown reasoning plan
    error: Optional[str]

# Nodes:
1. build_prompt_node() - Construct reasoning prompt
2. generate_reasoning_node() - Call LLM (streaming capable)
3. post_process_node() - Extract reasoning text
```

**System Prompt:** (sql_generation_reasoning_system_prompt)
```
### TASK ###
You are a helpful data analyst who is great at thinking deeply and reasoning 
about the user's question and the database schema, and you provide a 
step-by-step reasoning plan in order to answer the user's question.

### INSTRUCTIONS ###
1. Think deeply and reason about the user's question, the database schema, 
   and the user's query history if provided.
2. Explicitly state timeframe information (absolute vs relative).
3. For ranking problems (top x, bottom x), use DENSE_RANK() function.
4. For ranking, add the ranking column to final SELECT clause.
5. If USER INSTRUCTIONS section is provided, consider them in the reasoning plan.
6. If SQL SAMPLES section is provided, consider them in the reasoning plan.
7. Give a step by step reasoning plan in order to answer user's question.
8. The reasoning plan should be in the same language as user provided.
9. Don't include SQL in the reasoning plan.
10. Each step must start with a number, a title (in bold format), and reasoning.
11. Do not include ```markdown or ``` in the answer.
12. A table name must be in this format: `table: <table_name>`.
13. A column name must be in this format: `column: <table_name>.<column_name>`.
14. ONLY SHOW the reasoning plan in bullet points.

### FINAL ANSWER FORMAT ###
The final answer must be a reasoning plan in plain Markdown string format
```

**User Prompt Template:**
```jinja2
### DATABASE SCHEMA ###
{% for document in documents %}
    {{ document }}
{% endfor %}

{% if sql_samples %}
### SQL SAMPLES ###
{% for sql_sample in sql_samples %}
Question:
{{sql_sample.question}}
SQL:
{{sql_sample.sql}}
{% endfor %}
{% endif %}

{% if instructions %}
### USER INSTRUCTIONS ###
{% for instruction in instructions %}
{{ loop.index }}. {{ instruction }}
{% endfor %}
{% endif %}

### INPUTS ###
User's Question: {{ query }}
Language: {{ language }}
Current Time: {{ current_time }}

Let's think step by step.
```

**Example Output:**
```markdown
1. **Identify Required Tables**
   - Need `table: SalesOrderHeader` for order totals
   - Need `table: Customer` for customer information

2. **Determine Columns Needed**
   - `column: SalesOrderHeader.TotalDue` for revenue calculation
   - `column: Customer.CustomerID` to group by customer
   - `column: Customer.FirstName`, `column: Customer.LastName` for names

3. **Define Aggregation**
   - Use SUM() on TotalDue to get total sales per customer

4. **Establish JOIN Conditions**
   - JOIN SalesOrderHeader and Customer on CustomerID

5. **Apply Filtering**
   - WHERE clause for date range (last quarter)

6. **Sorting Results**
   - ORDER BY total sales descending for top customers
```

**Streaming Support:**
```python
async def stream_reasoning(pipeline, query_id):
    """Stream reasoning in real-time to UI"""
    async for chunk in pipeline.get_streaming_results(query_id):
        yield f"data: {chunk}\n\n"
```

**Integration Points:**
- Called AFTER DB schema retrieval
- Uses all retrieved contexts (DDLs, sql_samples, instructions)
- Output passed to SQL generation pipeline
- Optional (can disable with feature flag)

---

## 📊 Implementation Priority

### Phase 1: Core Retrieval (1-2 days) 🔥
**Priority: HIGH** - Required for workflow to function

1. **Instructions Retrieval Pipeline**
   - Create indexing pipeline for instructions
   - Create retrieval pipeline
   - Add to configuration (similarity threshold, top-k)
   - Test with sample instructions

2. **Enhance Historical Check**
   - Add early exit logic
   - If similarity > 0.9, return cached SQL immediately
   - Skip all other steps

---

### Phase 2: Intelligence Layer (2-3 days) ⚡
**Priority: MEDIUM** - Improves quality and UX

3. **Intent Classification Pipeline**
   - Implement LangGraph pipeline
   - Add structured output support to LLM provider
   - Create intent classification prompts
   - Test with various query types

4. **SQL Reasoning Pipeline**
   - Implement LangGraph pipeline
   - Add streaming support
   - Create reasoning prompts
   - Test reasoning quality

---

### Phase 3: Orchestration (2-3 days) 🌟
**Priority: MEDIUM** - Ties everything together

5. **Main Orchestration Pipeline**
   - Create master pipeline that calls sub-pipelines in order
   - Implement early exit logic
   - Add status tracking
   - Error handling and fallbacks

---

## 🔧 Technical Implementation Details

### 1. Instructions Data Model

**Storage Structure:**
```python
# ChromaDB collection: "instructions"
{
    "id": "uuid",
    "content": "Question or context for semantic search",
    "metadata": {
        "instruction_id": "uuid",
        "instruction": "The actual rule text",
        "scope": "sql",  # or "chat", "visualization"
        "is_default": false,
        "project_id": "project_id",
        "created_at": "2025-11-10T..."
    },
    "embedding": [0.1, 0.2, ...]  # Generated from content
}
```

**Default Instructions Examples:**
```python
DEFAULT_SQL_INSTRUCTIONS = [
    {
        "instruction_id": "default-1",
        "instruction": "Always use explicit JOIN syntax, never implicit JOINs in WHERE clause",
        "content": "How to write JOIN queries?",
        "scope": "sql",
        "is_default": True
    },
    {
        "instruction_id": "default-2",
        "instruction": "Prefer CTEs (WITH clause) over subqueries for better readability",
        "content": "How to structure complex queries?",
        "scope": "sql",
        "is_default": True
    },
    {
        "instruction_id": "default-3",
        "instruction": "Use LIMIT clause to restrict result set size when appropriate",
        "content": "How to limit query results?",
        "scope": "sql",
        "is_default": True
    }
]
```

---

### 2. Structured Output Support

**Add to LLM Provider:**
```python
# sql_generator/llm/provider.py

class LLMProvider(ABC):
    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        response_schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0
    ) -> Dict[str, Any]:
        """Generate with structured output (JSON schema enforcement)"""
        pass

class OpenAIProvider(LLMProvider):
    async def generate_structured(
        self,
        prompt: str,
        response_schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0
    ) -> Dict[str, Any]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=temperature,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "structured_output",
                    "schema": response_schema,
                    "strict": True
                }
            }
        )
        
        import json
        return json.loads(response.choices[0].message.content)
```

---

### 3. Orchestration Flow

**Main Pipeline Structure:**
```python
# File: sql_generator/pipelines/orchestration/ask_pipeline.py

class AskPipelineState(TypedDict):
    # Input
    query: str
    project_id: str
    histories: Optional[List[Dict]]
    enable_column_pruning: bool
    
    # Stage 1: Historical Check
    historical_result: Optional[Dict]
    should_exit_early: bool
    
    # Stage 2: Intent Classification
    intent: Optional[str]
    rephrased_question: Optional[str]
    intent_reasoning: Optional[str]
    
    # Stage 3: Retrieval (parallel)
    sql_samples: List[Dict]
    instructions: List[Dict]
    
    # Stage 4: DB Schema Retrieval
    table_ddls: List[str]
    
    # Stage 5: SQL Reasoning
    reasoning: Optional[str]
    
    # Status tracking
    status: str  # "understanding", "searching", "planning"
    error: Optional[str]

# Pipeline flow:
def create_ask_pipeline():
    graph = StateGraph(AskPipelineState)
    
    # Add nodes
    graph.add_node("historical_check", historical_check_node)
    graph.add_node("intent_classification", intent_classification_node)
    graph.add_node("parallel_retrieval", parallel_retrieval_node)
    graph.add_node("db_schema_retrieval", db_schema_retrieval_node)
    graph.add_node("sql_reasoning", sql_reasoning_node)
    
    # Add conditional edges
    graph.add_conditional_edges(
        "historical_check",
        lambda state: "exit" if state["should_exit_early"] else "continue",
        {
            "exit": END,
            "continue": "intent_classification"
        }
    )
    
    graph.add_conditional_edges(
        "intent_classification",
        lambda state: "exit" if state["intent"] != "TEXT_TO_SQL" else "continue",
        {
            "exit": END,
            "continue": "parallel_retrieval"
        }
    )
    
    # Sequential edges
    graph.add_edge("parallel_retrieval", "db_schema_retrieval")
    graph.add_edge("db_schema_retrieval", "sql_reasoning")
    graph.add_edge("sql_reasoning", END)
    
    graph.set_entry_point("historical_check")
    
    return graph.compile()
```

---

## 📁 File Structure

```
sql_generator/
├── pipelines/
│   ├── retrieval/
│   │   ├── db_schema_retrieval.py ✅ (exists)
│   │   ├── historical_question_retrieval.py ✅ (exists)
│   │   ├── sql_pairs_retrieval.py ✅ (exists)
│   │   └── instructions_retrieval.py ❌ (need to create)
│   │
│   ├── generation/
│   │   ├── intent_classification.py ❌ (need to create)
│   │   └── sql_reasoning.py ❌ (need to create)
│   │
│   ├── indexing/
│   │   └── instructions.py ❌ (need to create)
│   │
│   └── orchestration/
│       └── ask_pipeline.py ❌ (need to create)
│
├── llm/
│   ├── provider.py ⚠️ (enhance with structured output)
│   └── prompts/ ❌ (new directory)
│       ├── intent_classification_prompts.py
│       ├── sql_reasoning_prompts.py
│       └── instructions.py (default instructions)
│
└── config.py ⚠️ (add new settings)
```

---

## 🎯 Success Criteria

### Pipeline Tests
Each pipeline must pass these tests:

1. **Instructions Retrieval**
   - Can index default instructions
   - Can index user instructions
   - Semantic search returns relevant instructions
   - Filters by scope correctly
   - Combines defaults + retrieved

2. **Intent Classification**
   - Correctly classifies TEXT_TO_SQL queries
   - Detects MISLEADING_QUERY (casual conversation)
   - Detects GENERAL (incomplete info)
   - Rephrases follow-up questions
   - Returns concise reasoning (< 20 words)

3. **SQL Reasoning**
   - Generates step-by-step plan
   - Uses correct table/column format
   - Includes all required steps
   - Markdown formatted correctly
   - Language matches user's language

4. **End-to-End Orchestration**
   - Historical check works with early exit
   - Intent classification filters correctly
   - All retrievals run in parallel
   - Status updates correctly
   - Error handling works

---

## 📝 Next Steps

1. **Create Instructions Retrieval** (Day 1)
   - Implement indexing pipeline
   - Implement retrieval pipeline
   - Add default instructions
   - Test with sample data

2. **Implement Intent Classification** (Day 2)
   - Add structured output to LLM provider
   - Create LangGraph pipeline
   - Write system/user prompts
   - Test with various query types

3. **Build SQL Reasoning** (Day 3)
   - Create LangGraph pipeline
   - Add streaming support
   - Write reasoning prompts
   - Test reasoning quality

4. **Orchestrate Everything** (Day 4)
   - Create main ask pipeline
   - Add early exit logic
   - Implement status tracking
   - End-to-end testing

5. **Testing & Refinement** (Day 5)
   - Integration tests
   - Performance testing
   - Prompt tuning
   - Documentation

---

## 🎉 Expected Outcome

After implementation, we'll have:

✅ **Complete retrieval system** matching Wren AI
✅ **Intelligent query filtering** (intent classification)
✅ **Step-by-step reasoning** (Chain-of-Thought)
✅ **User instructions support** (custom rules)
✅ **Early exit optimization** (cached historical queries)
✅ **Production-ready orchestration** (status tracking, error handling)

**We'll be ready for SQL generation!** But that's a separate phase. This gives us a solid foundation and the complete context gathering system.
