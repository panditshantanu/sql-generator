# WrenAI Complete Workflow Analysis - Deep Dive

## 🎯 EXECUTIVE SUMMARY

WrenAI follows a **multi-stage pipeline architecture** with 8 distinct statuses for SQL generation. This document provides an exhaustive step-by-step breakdown of the entire workflow from user question to SQL execution.

---

## 📊 COMPLETE WORKFLOW DIAGRAM

```
USER QUESTION
     ↓
┌────────────────────────────────────────────────────────────────┐
│  STATUS: "understanding"                                       │
│  ─────────────────────────────────────────────────────────────│
│  1. Retrieve SQL Pairs (few-shot examples)                    │
│  2. Retrieve Instructions (custom user rules)                 │
│  3. Check Historical Questions (exact/similar match)          │
│  4. Run Intent Classification (if enabled)                    │
│     → MISLEADING_QUERY: Return explanation, exit              │
│     → GENERAL/DATA_ASSISTANCE: Return general answer, exit    │
│     → USER_GUIDE: Return guide response, exit                 │
│     → TEXT_TO_SQL: Continue to next stage                     │
└────────────────────────────────────────────────────────────────┘
     ↓
┌────────────────────────────────────────────────────────────────┐
│  STATUS: "searching"                                           │
│  ─────────────────────────────────────────────────────────────│
│  5. DB Schema Retrieval                                        │
│     → Embed user query                                         │
│     → Semantic search for relevant tables                      │
│     → Retrieve TABLE_SCHEMA chunks                             │
│     → Optional: Column pruning (LLM-based)                     │
│     → Build full DDL strings for selected tables              │
└────────────────────────────────────────────────────────────────┘
     ↓
┌────────────────────────────────────────────────────────────────┐
│  STATUS: "planning" (Optional - if reasoning enabled)          │
│  ─────────────────────────────────────────────────────────────│
│  6. SQL Generation Reasoning (First LLM Call)                 │
│     → Build reasoning prompt with:                             │
│       • User question                                          │
│       • Retrieved schema DDLs                                  │
│       • SQL Pairs (examples)                                   │
│       • Instructions                                           │
│     → LLM generates step-by-step reasoning plan               │
│     → Extract reasoning text                                   │
│     → Store for next stage                                     │
│  (Can stream reasoning to UI in real-time)                    │
└────────────────────────────────────────────────────────────────┘
     ↓
┌────────────────────────────────────────────────────────────────┐
│  STATUS: "generating"                                          │
│  ─────────────────────────────────────────────────────────────│
│  7. Retrieve SQL Functions (database-specific functions)      │
│                                                                 │
│  8. SQL Generation (Second LLM Call)                          │
│     → Build generation prompt with:                            │
│       • User question                                          │
│       • Retrieved schema DDLs                                  │
│       • SQL Pairs (examples)                                   │
│       • Instructions                                           │
│       • SQL Reasoning Plan (from step 6)                      │
│       • SQL Functions (from step 7)                           │
│       • Special instructions for calculated fields/metrics    │
│     → LLM generates SQL in JSON format: {"sql": "..."}        │
│     → Extract SQL from response                                │
│                                                                 │
│  9. Post-Processing & Validation                               │
│     → Clean SQL (remove comments, extra whitespace)           │
│     → Optional: Dry-run validation (EXPLAIN query)            │
│     → Optional: Preview data (execute with LIMIT)             │
└────────────────────────────────────────────────────────────────┘
     ↓
     ├─→ [IF VALID] → STATUS: "finished" → Return SQL
     │
     └─→ [IF INVALID] ↓
┌────────────────────────────────────────────────────────────────┐
│  STATUS: "correcting" (Auto-retry loop - up to 3 attempts)    │
│  ─────────────────────────────────────────────────────────────│
│  10. SQL Diagnosis (Optional - if enabled)                     │
│     → Analyze error message                                    │
│     → Identify problematic SQL part                            │
│     → Generate reasoning for correction                        │
│                                                                 │
│  11. SQL Correction (Third LLM Call)                          │
│     → Build correction prompt with:                            │
│       • Original SQL                                           │
│       • Error message / diagnosis reasoning                    │
│       • Schema DDLs                                            │
│       • Instructions                                           │
│       • SQL Functions                                          │
│     → LLM generates corrected SQL                              │
│     → Validate corrected SQL                                   │
│                                                                 │
│  12. Retry Logic                                               │
│     → If still invalid: increment retry counter               │
│     → If retries < 3: goto step 11                            │
│     → If retries >= 3: STATUS: "failed"                       │
│     → If valid: STATUS: "finished"                            │
└────────────────────────────────────────────────────────────────┘
     ↓
┌────────────────────────────────────────────────────────────────┐
│  FINAL STATUS: "finished" or "failed"                         │
│  ─────────────────────────────────────────────────────────────│
│  Return: {                                                     │
│    status: "finished",                                         │
│    sql: "SELECT ...",                                          │
│    rephrased_question: "...",                                  │
│    intent_reasoning: "...",                                    │
│    sql_generation_reasoning: "...",                            │
│    retrieved_tables: ["table1", "table2"],                    │
│    trace_id: "..."                                             │
│  }                                                              │
└────────────────────────────────────────────────────────────────┘
```

---

## 🔍 DETAILED STEP-BY-STEP BREAKDOWN

### **STEP 0: API Request Initialization**

**File:** `wren-ai-service/src/web/v1/routers/ask.py`

```python
@router.post("/asks")
async def ask(ask_request: AskRequest, background_tasks: BackgroundTasks):
    query_id = str(uuid.uuid4())
    ask_request.query_id = query_id
    
    # Initialize status
    service_container.ask_service._ask_results[query_id] = AskResultResponse(
        status="understanding",  # ← START HERE
    )
    
    # Run in background
    background_tasks.add_task(
        service_container.ask_service.ask,
        ask_request,
        service_metadata=asdict(service_metadata),
    )
    
    return AskResponse(query_id=query_id)
```

**Key Points:**
- Returns immediately with `query_id`
- Actual processing happens in background task
- Client polls `/asks/{query_id}/result` to get status

---

### **STEP 1: STATUS = "understanding"**

**File:** `wren-ai-service/src/web/v1/services/ask.py` (Line 182-210)

#### **1a. Retrieve SQL Pairs & Instructions (Parallel)**

```python
# Run both pipeline operations concurrently
sql_samples_task, instructions_task = await asyncio.gather(
    self._pipelines["sql_pairs_retrieval"].run(
        query=user_query,
        project_id=ask_request.project_id,
    ),
    self._pipelines["instructions_retrieval"].run(
        query=user_query,
        project_id=ask_request.project_id,
        scope="sql",
    ),
)

# Extract results
sql_samples = sql_samples_task["formatted_output"].get("documents", [])
instructions = instructions_task["formatted_output"].get("documents", [])
```

**What Happens:**
- **SQL Pairs Retrieval:** Semantic search for similar question-SQL examples
  - Embeds user query
  - Searches SQL pairs collection
  - Returns top-k most similar pairs
  - **THIS IS WHERE OUR 31 SQL PAIRS ARE USED!**

- **Instructions Retrieval:** Gets custom user rules/preferences
  - Project-specific instructions
  - Domain knowledge
  - Naming conventions

#### **1b. Check Historical Questions (Exact Match)**

```python
historical_question = await self._pipelines["historical_question"].run(
    query=user_query,
    project_id=ask_request.project_id,
)

historical_question_result = historical_question.get(
    "formatted_output", {}
).get("documents", [])[:1]  # Only top 1

if historical_question_result:
    # Found exact/similar match - return immediately!
    api_results = [
        AskResult(
            **{
                "sql": result.get("statement"),
                "type": "view" if result.get("viewId") else "llm",
                "viewId": result.get("viewId"),
            }
        )
        for result in historical_question_result
    ]
    # Skip rest of pipeline, go directly to "finished"
    self._ask_results[query_id] = AskResultResponse(
        status="finished",
        response=api_results,
    )
    return results
```

**Key Insight:** 
- If question closely matches history → **fast path exit**
- No LLM calls needed
- Returns cached SQL

#### **1c. Intent Classification (Optional)**

**File:** `wren-ai-service/src/pipelines/generation/intent_classification.py`

```python
if self._allow_intent_classification:
    intent_classification_result = await self._pipelines[
        "intent_classification"
    ].run(
        query=user_query,
        histories=histories,
        sql_samples=sql_samples,
        instructions=instructions,
        project_id=ask_request.project_id,
        configuration=ask_request.configurations,
    )
    
    intent = intent_classification_result.get("intent")
    rephrased_question = intent_classification_result.get("rephrased_question")
    intent_reasoning = intent_classification_result.get("reasoning")
```

**Intent Types:**

1. **MISLEADING_QUERY**
   ```
   User: "What's the weather today?"
   Response: "This question is not related to your database schema..."
   Status: "finished" with general_type="MISLEADING_QUERY"
   ```

2. **GENERAL / DATA_ASSISTANCE**
   ```
   User: "Explain what this database contains"
   Response: "Your database contains customer information, orders..."
   Status: "finished" with general_type="DATA_ASSISTANCE"
   ```

3. **USER_GUIDE**
   ```
   User: "How do I query customers?"
   Response: "To query customers, you can use the customers table..."
   Status: "finished" with general_type="USER_GUIDE"
   ```

4. **TEXT_TO_SQL**
   ```
   User: "Show me top 10 customers by revenue"
   → Continue to SQL generation pipeline
   ```

**Prompt Structure:**
```
### DATABASE SCHEMA ###
[Schema chunks]

### SQL SAMPLES ###
[Our SQL Pairs!]

### USER INSTRUCTIONS ###
[Custom instructions]

### INPUT ###
User's current question: {{query}}
Output Language: {{language}}

Classify into: MISLEADING_QUERY | TEXT_TO_SQL | GENERAL | USER_GUIDE
```

---

### **STEP 2: STATUS = "searching"**

**File:** `wren-ai-service/src/pipelines/retrieval/db_schema_retrieval.py`

#### **2a. Semantic Table Retrieval**

```python
retrieval_result = await self._pipelines["db_schema_retrieval"].run(
    query=user_query,
    histories=histories,
    project_id=ask_request.project_id,
    enable_column_pruning=enable_column_pruning,
)

_retrieval_result = retrieval_result.get("construct_retrieval_results", {})
documents = _retrieval_result.get("retrieval_results", [])
table_names = [document.get("table_name") for document in documents]
table_ddls = [document.get("table_ddl") for document in documents]
```

**What Happens:**

1. **Embed Query:**
   ```python
   async def embedding(query: str, embedder: Any) -> dict:
       return embedder.run(text=query)
   ```

2. **Search TABLE Chunks:**
   ```python
   async def table_retrieval(
       embedding: dict, 
       project_id: str, 
       table_retriever: Any
   ) -> dict:
       filters = {
           "operator": "AND",
           "conditions": [
               {"field": "type", "operator": "==", "value": "TABLE"},
               {"field": "project_id", "operator": "==", "value": project_id}
           ],
       }
       
       return table_retriever.run(
           query_embedding=embedding.get("embedding"),
           filters=filters,
           top_k=10,  # Get top 10 tables
       )
   ```

3. **Get Full Schema (TABLE_SCHEMA chunks):**
   ```python
   async def dbschema_retrieval(
       table_retrieval: dict, 
       project_id: str, 
       dbschema_retriever: Any
   ) -> list[Document]:
       # Extract table names from step 2
       tables = table_retrieval.get("documents", [])
       table_names = [table["name"] for table in tables]
       
       # Get TABLE_SCHEMA chunks for these tables
       filters = {
           "operator": "AND",
           "conditions": [
               {"field": "type", "operator": "==", "value": "TABLE_SCHEMA"},
               {
                   "operator": "OR",
                   "conditions": [
                       {"field": "name", "operator": "==", "value": name}
                       for name in table_names
                   ]
               }
           ],
       }
       
       return dbschema_retriever.run(filters=filters)
   ```

4. **Optional: Column Pruning (LLM-based)**
   ```python
   if enable_column_pruning:
       # Ask LLM which columns are relevant
       prompt = f"""
       ### DATABASE SCHEMA ###
       {schema_ddls}
       
       ### QUESTION ###
       {question}
       
       Select only the necessary columns for answering this question.
       """
       
       pruned_columns = await llm_prune_columns(prompt)
       # Rebuild DDL with only selected columns
   ```

5. **Build DDL Strings:**
   ```python
   def build_table_ddl(document: dict) -> str:
       ddl = f"CREATE TABLE {document['name']} (\n"
       for col in document['columns']:
           ddl += f"  {col['name']} {col['type']},\n"
       ddl += ");"
       return ddl
   ```

**Result:**
```python
table_ddls = [
    "CREATE TABLE customers (customer_id INT, name VARCHAR, ...)",
    "CREATE TABLE orders (order_id INT, customer_id INT, ...)",
    "CREATE TABLE products (product_id INT, name VARCHAR, ...)"
]
```

---

### **STEP 3: STATUS = "planning" (Optional)**

**File:** `wren-ai-service/src/pipelines/generation/sql_generation_reasoning.py`

**Only runs if:** `allow_sql_generation_reasoning=True` (default)

#### **3a. Build Reasoning Prompt**

```python
sql_generation_reasoning = await self._pipelines[
    "sql_generation_reasoning"
].run(
    query=user_query,
    contexts=table_ddls,  # From step 2
    sql_samples=sql_samples,  # From step 1a
    instructions=instructions,  # From step 1a
    configuration=ask_request.configurations,
    query_id=query_id,
)
```

**Prompt Template:**
```jinja2
### DATABASE SCHEMA ###
{% for document in documents %}
{{ document }}
{% endfor %}

{% if sql_samples %}
### SQL SAMPLES ###
{% for sql_sample in sql_samples %}
Question: {{sql_sample.question}}
SQL: {{sql_sample.sql}}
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

**System Prompt:**
```
### TASK ###
You are a helpful data analyst who is great at thinking deeply and reasoning 
about the user's question and the database schema, and you provide a step-by-step 
reasoning plan in order to answer the user's question.

### INSTRUCTIONS ###
1. Think deeply and reason about the user's question, the database schema, 
   and the user's query history if provided.
2. Explicitly state timeframe handling (absolute vs relative dates)
3. For ranking problems, use DENSE_RANK() function
4. Consider USER INSTRUCTIONS if provided
5. Consider SQL SAMPLES if provided
6. Give a step by step reasoning plan
7. The reasoning plan should be in the user's language
8. Don't include SQL in the reasoning plan
9. Each step must start with a number, title (in bold), and reasoning

### FINAL ANSWER FORMAT ###
The final answer must be a reasoning plan in plain Markdown string format
```

**Example LLM Response:**
```markdown
**1. Identify Goal: Find top 10 customers by revenue**
We need to calculate total revenue per customer from the orders table.

**2. Tables Needed: customers, orders**
- `customers` table: Contains customer information (customer_id, name)
- `orders` table: Contains order details (order_id, customer_id, total_amount)

**3. Join Strategy: INNER JOIN**
Join customers with orders on customer_id to link customer info with orders.

**4. Aggregation: SUM(total_amount)**
Group by customer_id and sum the total_amount to get revenue per customer.

**5. Ranking: ORDER BY revenue DESC**
Sort customers by total revenue in descending order.

**6. Limit Results: TOP 10**
Use LIMIT 10 to get only the top 10 customers.
```

#### **3b. Streaming (Optional)**

```python
class SQLGenerationReasoning(BasicPipeline):
    def _streaming_callback(self, chunk, query_id):
        if query_id not in self._user_queues:
            self._user_queues[query_id] = asyncio.Queue()
        
        # Stream chunks to UI in real-time
        asyncio.create_task(
            self._user_queues[query_id].put(chunk.content)
        )
```

**UI receives:**
```
"**1. Identify Goal"
": Find top 10 customers"
" by revenue**\nWe need"
" to calculate..."
```

---

### **STEP 4: STATUS = "generating"**

**File:** `wren-ai-service/src/pipelines/generation/sql_generation.py`

#### **4a. Retrieve SQL Functions (Optional)**

```python
if allow_sql_functions_retrieval:
    sql_functions = await self._pipelines["sql_functions_retrieval"].run(
        project_id=ask_request.project_id,
    )
else:
    sql_functions = []
```

**SQL Functions:** Database-specific functions
```python
sql_functions = [
    "DATE_TRUNC(unit, timestamp) - Truncates timestamp to specified unit",
    "REGEXP_REPLACE(string, pattern, replacement) - Replaces regex matches",
    "ARRAY_AGG(expression) - Aggregates values into array",
]
```

#### **4b. Build SQL Generation Prompt**

```python
text_to_sql_generation_results = await self._pipelines[
    "sql_generation"
].run(
    query=user_query,
    contexts=table_ddls,  # From step 2
    sql_generation_reasoning=sql_generation_reasoning,  # From step 3
    sql_samples=sql_samples,  # From step 1a
    instructions=instructions,  # From step 1a
    has_calculated_field=_retrieval_result.get("has_calculated_field", False),
    has_metric=_retrieval_result.get("has_metric", False),
    has_json_field=_retrieval_result.get("has_json_field", False),
    sql_functions=sql_functions,  # From step 4a
    use_dry_plan=use_dry_plan,
    allow_dry_plan_fallback=allow_dry_plan_fallback,
    project_id=ask_request.project_id,
)
```

**System Prompt:**
```
You are a helpful assistant that converts natural language queries into ANSI SQL queries.

Given user's question, database schema, and examples, you should think deeply and 
carefully and generate the SQL query based on the given reasoning plan step by step.

### GENERAL RULES ###
1. YOU MUST FOLLOW the instructions strictly if USER INSTRUCTIONS are provided
2. YOU MUST ONLY CHOOSE appropriate functions from SQL FUNCTIONS list
3. YOU MUST REFER to SQL SAMPLES and learn the usage patterns
4. YOU MUST FOLLOW the reasoning plan step by step strictly
5. YOU MUST FOLLOW SQL Rules

### SQL RULES ###
- ONLY USE SELECT statements, NO DELETE, UPDATE OR INSERT
- ONLY USE the tables and columns mentioned in the database schema
- ONLY USE "*" if the user explicitly asks for all columns
- YOU MUST USE "JOIN" if you choose columns from multiple tables
- PREFER USING CTEs over subqueries
- Use explicit column names for clarity
- Use proper table aliases
- Use ANSI SQL standard syntax

### FINAL ANSWER FORMAT ###
The final answer must be in JSON format:

{
    "sql": "<SQL_QUERY_STRING>"
}
```

**User Prompt Template:**
```jinja2
### DATABASE SCHEMA ###
{% for document in documents %}
{{ document }}
{% endfor %}

{% if calculated_field_instructions %}
{{ calculated_field_instructions }}
{% endif %}

{% if metric_instructions %}
{{ metric_instructions }}
{% endif %}

{% if sql_functions %}
### SQL FUNCTIONS ###
{% for function in sql_functions %}
{{ function }}
{% endfor %}
{% endif %}

{% if sql_samples %}
### SQL SAMPLES ###           ← OUR SQL PAIRS GO HERE!
{% for sample in sql_samples %}
Question: {{sample.question}}
SQL: {{sample.sql}}
{% endfor %}
{% endif %}

{% if instructions %}
### USER INSTRUCTIONS ###
{% for instruction in instructions %}
{{ loop.index }}. {{ instruction }}
{% endfor %}
{% endif %}

### QUESTION ###
User's Question: {{ query }}

{% if sql_generation_reasoning %}
### REASONING PLAN ###         ← FROM STEP 3!
{{ sql_generation_reasoning }}
{% endif %}

Let's think step by step.
```

**Example Full Prompt:**
```
### DATABASE SCHEMA ###
CREATE TABLE customers (
  customer_id INT PRIMARY KEY,
  name VARCHAR(100),
  email VARCHAR(100)
);

CREATE TABLE orders (
  order_id INT PRIMARY KEY,
  customer_id INT,
  total_amount DECIMAL(10,2),
  order_date DATE,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

### SQL SAMPLES ###
Question: What are the top 5 products by sales?
SQL: SELECT p.name, SUM(oi.quantity * oi.unit_price) as total_sales 
     FROM products p 
     JOIN order_items oi ON p.product_id = oi.product_id 
     GROUP BY p.product_id, p.name 
     ORDER BY total_sales DESC 
     LIMIT 5;

Question: Show customers who placed orders in the last 30 days
SQL: SELECT DISTINCT c.* 
     FROM customers c 
     JOIN orders o ON c.customer_id = o.customer_id 
     WHERE o.order_date >= DATEADD(day, -30, GETDATE());

### USER INSTRUCTIONS ###
1. Always use explicit JOIN syntax, never use comma joins
2. Use table aliases for all multi-table queries
3. Always include primary key in SELECT for uniqueness

### QUESTION ###
User's Question: Show me the top 10 customers by revenue

### REASONING PLAN ###
**1. Identify Goal: Find top 10 customers by revenue**
We need to calculate total revenue per customer from the orders table.

**2. Tables Needed: customers, orders**
- `customers` table: Contains customer information
- `orders` table: Contains order details

**3. Join Strategy: INNER JOIN**
Join customers with orders on customer_id.

**4. Aggregation: SUM(total_amount)**
Group by customer_id and sum the total_amount.

**5. Ranking: ORDER BY revenue DESC**
Sort customers by total revenue in descending order.

**6. Limit Results: TOP 10**
Use LIMIT 10 to get only the top 10 customers.

Let's think step by step.
```

#### **4c. LLM Generates SQL**

**LLM Response:**
```json
{
    "sql": "SELECT c.customer_id, c.name, SUM(o.total_amount) as total_revenue FROM customers c INNER JOIN orders o ON c.customer_id = o.customer_id GROUP BY c.customer_id, c.name ORDER BY total_revenue DESC LIMIT 10;"
}
```

#### **4d. Post-Processing**

**File:** `wren-ai-service/src/pipelines/generation/utils/sql.py`

```python
class SQLGenPostProcessor:
    def __init__(self, engine: Engine):
        self.engine = engine
    
    async def run(
        self,
        llm_responses: list[str],
        project_id: str | None = None,
        use_dry_plan: bool = False,
        allow_dry_plan_fallback: bool = True,
    ) -> dict:
        # 1. Extract SQL from JSON
        sql = clean_generation_result(llm_responses[0])
        # Parses: {"sql": "SELECT..."} → "SELECT..."
        
        # 2. Clean SQL
        sql = remove_sql_comments(sql)
        sql = remove_extra_whitespace(sql)
        
        # 3. Optional: Dry Run Validation
        if use_dry_plan:
            try:
                # Run EXPLAIN to check syntax
                plan = await self.engine.dry_run(sql)
                
                if plan.has_errors():
                    if allow_dry_plan_fallback:
                        # Return SQL anyway with warning
                        logger.warning(f"Dry run failed: {plan.error}")
                        return {
                            "valid_generation_result": {"sql": sql},
                            "invalid_generation_result": None,
                        }
                    else:
                        # Mark as invalid for correction
                        return {
                            "valid_generation_result": None,
                            "invalid_generation_result": {
                                "sql": sql,
                                "original_sql": sql,
                                "error": plan.error_message,
                                "type": "DRY_RUN_ERROR"
                            }
                        }
            except Exception as e:
                logger.error(f"Dry run exception: {e}")
                return {
                    "valid_generation_result": None,
                    "invalid_generation_result": {
                        "sql": sql,
                        "original_sql": sql,
                        "error": str(e),
                        "type": "DRY_RUN_EXCEPTION"
                    }
                }
        
        # 4. Return valid SQL
        return {
            "valid_generation_result": {"sql": sql},
            "invalid_generation_result": None,
        }
```

**Result:**
```python
if sql_valid_result := text_to_sql_generation_results["post_process"][
    "valid_generation_result"
]:
    api_results = [
        AskResult(
            **{
                "sql": sql_valid_result.get("sql"),
                "type": "llm",
            }
        )
    ]
    
    # SUCCESS! Set status to "finished"
    self._ask_results[query_id] = AskResultResponse(
        status="finished",
        type="TEXT_TO_SQL",
        response=api_results,
        rephrased_question=rephrased_question,
        intent_reasoning=intent_reasoning,
        retrieved_tables=table_names,
        sql_generation_reasoning=sql_generation_reasoning,
        trace_id=trace_id,
    )
```

---

### **STEP 5: STATUS = "correcting" (Error Recovery)**

**Only runs if:** SQL validation failed in Step 4d

**File:** `wren-ai-service/src/pipelines/generation/sql_correction.py`

#### **5a. Extract Error Details**

```python
elif failed_dry_run_result := text_to_sql_generation_results[
    "post_process"
]["invalid_generation_result"]:
    
    # Retry loop (max 3 attempts)
    while current_sql_correction_retries < max_sql_correction_retries:
        if failed_dry_run_result["type"] == "TIME_OUT":
            break  # Don't retry timeouts
        
        original_sql = failed_dry_run_result["original_sql"]
        invalid_sql = failed_dry_run_result["sql"]
        error_message = failed_dry_run_result["error"]
        current_sql_correction_retries += 1
        
        self._ask_results[query_id] = AskResultResponse(
            status="correcting",
            type="TEXT_TO_SQL",
            rephrased_question=rephrased_question,
            intent_reasoning=intent_reasoning,
            retrieved_tables=table_names,
            sql_generation_reasoning=sql_generation_reasoning,
            invalid_sql=invalid_sql,
            trace_id=trace_id,
        )
```

#### **5b. SQL Diagnosis (Optional - explains error)**

```python
if allow_sql_diagnosis:
    sql_diagnosis_results = await self._pipelines[
        "sql_diagnosis"
    ].run(
        contexts=table_ddls,
        original_sql=original_sql,
        invalid_sql=invalid_sql,
        error_message=error_message,
        language=ask_request.configurations.language,
    )
    
    sql_diagnosis_reasoning = sql_diagnosis_results[
        "post_process"
    ].get("reasoning")
```

**SQL Diagnosis Prompt:**
```
### TASK ###
You are an ANSI SQL expert with exceptional logical thinking and debugging skills. 
You need to diagnose the issue with the given SQL query, error message, and database schema.

### SQL DIAGNOSIS INSTRUCTIONS ###
1. Analyze the invalid SQL query to figure out the root cause
2. Map the incorrect part of the invalid SQL to the original SQL
3. Return the reasoning behind the diagnosis
4. Reasoning should be concise (within 50 words)

### INPUTS ###
Original SQL: {{ original_sql }}
Invalid SQL: {{ invalid_sql }}
Error Message: {{ error_message }}

### OUTPUT FORMAT ###
{
    "reasoning": "<REASONING_STRING>"
}
```

**Example:**
```json
{
    "reasoning": "Column 'customer_name' does not exist in table 'customers'. Should use 'name' instead."
}
```

#### **5c. SQL Correction**

```python
sql_correction_results = await self._pipelines[
    "sql_correction"
].run(
    contexts=table_ddls,
    instructions=instructions,
    invalid_generation_result={
        "sql": original_sql,
        "error": sql_diagnosis_reasoning if allow_sql_diagnosis else error_message,
    },
    sql_functions=sql_functions,
    project_id=ask_request.project_id,
    use_dry_plan=use_dry_plan,
    allow_dry_plan_fallback=allow_dry_plan_fallback,
)
```

**System Prompt:**
```
### TASK ###
You are an ANSI SQL expert with exceptional logical thinking and debugging skills. 
You need to fix the syntactically incorrect ANSI SQL query.

### SQL CORRECTION INSTRUCTIONS ###
1. Think hard about the error message and figure out the root cause
2. Generate the syntactically correct ANSI SQL query to correct the error

### SQL RULES ###
[Same rules as in SQL generation]

### FINAL ANSWER FORMAT ###
{
    "sql": "<CORRECTED_SQL_QUERY_STRING>"
}
```

**User Prompt:**
```jinja2
### DATABASE SCHEMA ###
{% for document in documents %}
{{ document }}
{% endfor %}

{% if sql_functions %}
### SQL FUNCTIONS ###
{% for function in sql_functions %}
{{ function }}
{% endfor %}
{% endif %}

{% if instructions %}
### USER INSTRUCTIONS ###
{% for instruction in instructions %}
{{ loop.index }}. {{ instruction }}
{% endfor %}
{% endif %}

### QUESTION ###
SQL: {{ invalid_generation_result.sql }}
Error Message: {{ invalid_generation_result.error }}

Let's think step by step.
```

#### **5d. Validate Corrected SQL**

```python
if valid_generation_result := sql_correction_results[
    "post_process"
]["valid_generation_result"]:
    # SUCCESS! Correction worked
    api_results = [
        AskResult(
            **{
                "sql": valid_generation_result.get("sql"),
                "type": "llm",
            }
        )
    ]
    break  # Exit retry loop

failed_dry_run_result = sql_correction_results["post_process"][
    "invalid_generation_result"
]
# If still invalid, retry loop continues
```

#### **5e. Final Result**

```python
if api_results:
    # SUCCESS after correction
    self._ask_results[query_id] = AskResultResponse(
        status="finished",
        type="TEXT_TO_SQL",
        response=api_results,
        rephrased_question=rephrased_question,
        intent_reasoning=intent_reasoning,
        retrieved_tables=table_names,
        sql_generation_reasoning=sql_generation_reasoning,
        trace_id=trace_id,
    )
else:
    # FAILED after 3 retries
    self._ask_results[query_id] = AskResultResponse(
        status="failed",
        type="TEXT_TO_SQL",
        error=AskError(
            code="NO_RELEVANT_SQL",
            message=error_message,
        ),
        rephrased_question=rephrased_question,
        intent_reasoning=intent_reasoning,
        retrieved_tables=table_names,
        sql_generation_reasoning=sql_generation_reasoning,
        invalid_sql=invalid_sql,
        trace_id=trace_id,
    )
```

---

## 📊 STATUS FLOW CHART

```
understanding → searching → planning → generating → [correcting] → finished
       ↓            ↓           ↓           ↓             ↓
    [failed]    [failed]    [failed]   [failed]      [failed]
                                                         ↑
                                                    (retry up to 3x)
```

**Possible Early Exits:**
1. **understanding** → **finished**: Historical question match found
2. **understanding** → **finished**: Intent = MISLEADING_QUERY/GENERAL/USER_GUIDE
3. **searching** → **failed**: No relevant tables found
4. **generating** → **finished**: Valid SQL on first try
5. **correcting** → **finished**: Valid SQL after correction
6. **correcting** → **failed**: Max retries exceeded

---

## 🔧 KEY COMPONENTS & FILES

### **Pipeline Files**

| Component | File | Purpose |
|-----------|------|---------|
| **SQL Pairs Retrieval** | `src/pipelines/retrieval/sql_pairs_retrieval.py` | Retrieve similar Q&A examples |
| **Instructions Retrieval** | `src/pipelines/retrieval/instructions.py` | Get custom user rules |
| **Historical Questions** | `src/pipelines/retrieval/historical_question.py` | Check for exact/similar matches |
| **Intent Classification** | `src/pipelines/generation/intent_classification.py` | Classify query intent |
| **DB Schema Retrieval** | `src/pipelines/retrieval/db_schema_retrieval.py` | Semantic table search |
| **SQL Generation Reasoning** | `src/pipelines/generation/sql_generation_reasoning.py` | Generate reasoning plan |
| **SQL Generation** | `src/pipelines/generation/sql_generation.py` | Generate SQL query |
| **SQL Diagnosis** | `src/pipelines/generation/sql_diagnosis.py` | Explain SQL errors |
| **SQL Correction** | `src/pipelines/generation/sql_correction.py` | Fix invalid SQL |

### **Service Files**

| File | Purpose |
|------|---------|
| `src/web/v1/routers/ask.py` | FastAPI router endpoints |
| `src/web/v1/services/ask.py` | Main orchestration logic |
| `src/pipelines/generation/utils/sql.py` | SQL post-processing |

---

## 🎓 WHAT WE NEED TO IMPLEMENT

### **Phase 2.2: LLM Integration** ✅

**Files to Create:**
```
sql_generator/
├── llm/
│   ├── __init__.py
│   ├── provider.py          # LLM abstraction (OpenAI/Anthropic/Ollama)
│   └── prompts.py           # Jinja2 templates for all prompts
├── generator.py             # Main SQL generator orchestrator
└── post_processor.py        # SQL cleaning & validation
```

**Key Classes:**
```python
class LLMProvider:
    """Abstract provider supporting OpenAI, Anthropic, Ollama"""
    async def generate(prompt: str, system_prompt: str) -> str

class PromptBuilder:
    """Builds prompts from Jinja2 templates"""
    def build_reasoning_prompt(...) -> str
    def build_sql_prompt(...) -> str
    def build_correction_prompt(...) -> str

class SQLGenerator:
    """Main orchestrator matching WrenAI workflow"""
    async def generate(question: str) -> dict:
        # Step 1: Retrieve context (SQL pairs, instructions, schema)
        # Step 2: Optional reasoning
        # Step 3: Generate SQL
        # Step 4: Post-process & validate
        # Step 5: Optional correction loop

class SQLPostProcessor:
    """Clean, validate, and optionally execute SQL"""
    def clean_sql(sql: str) -> str
    def extract_from_json(response: str) -> str
    async def dry_run(sql: str) -> bool
```

### **Phase 2.3: Complete Pipeline** 🎯

**Workflow Implementation:**
```python
async def ask(question: str) -> dict:
    # STATUS: understanding
    status = "understanding"
    sql_pairs = await retrieve_sql_pairs(question)
    instructions = await retrieve_instructions(question)
    historical = await check_historical(question)
    
    if historical:
        return {"status": "finished", "sql": historical["sql"]}
    
    # STATUS: searching
    status = "searching"
    schema_chunks = await retrieve_schema(question)
    table_ddls = build_ddls(schema_chunks)
    
    # STATUS: planning (optional)
    status = "planning"
    reasoning = await generate_reasoning(
        question, table_ddls, sql_pairs, instructions
    )
    
    # STATUS: generating
    status = "generating"
    sql_response = await generate_sql(
        question, table_ddls, sql_pairs, instructions, reasoning
    )
    
    sql = extract_sql(sql_response)
    
    # Validate
    is_valid, error = await validate_sql(sql)
    
    if is_valid:
        return {"status": "finished", "sql": sql, "reasoning": reasoning}
    
    # STATUS: correcting (retry loop)
    status = "correcting"
    for retry in range(3):
        corrected_sql = await correct_sql(
            sql, error, table_ddls, instructions
        )
        
        is_valid, error = await validate_sql(corrected_sql)
        
        if is_valid:
            return {"status": "finished", "sql": corrected_sql}
    
    return {"status": "failed", "error": error}
```

---

## 🚀 IMPLEMENTATION PRIORITY

### **Minimum Viable Product (MVP)**

**Must Have:**
1. ✅ LLM Provider (OpenAI)
2. ✅ Prompt Templates (reasoning + generation)
3. ✅ SQL Generator (basic flow)
4. ✅ Post-processor (JSON extraction, cleaning)

**Can Skip Initially:**
- Intent Classification (assume all TEXT_TO_SQL)
- Historical Question matching
- SQL Diagnosis
- Correction loop (return first attempt)
- Column pruning

### **Full Feature Parity**

**Phase 2:**
1. Multi-LLM support (Anthropic, Ollama)
2. Intent classification
3. Historical question caching
4. Full correction loop (3 retries)
5. SQL diagnosis

**Phase 3:**
1. Column pruning
2. SQL Functions retrieval
3. Streaming responses
4. Custom instructions
5. Calculated fields/metrics handling

---

## 💡 KEY INSIGHTS

### **1. Two-Stage LLM Approach**
- **Stage 1 (Reasoning):** Think about the problem → generates plan
- **Stage 2 (Generation):** Follow the plan → generates SQL
- **Benefit:** Better accuracy, easier debugging

### **2. Progressive Enhancement**
- Fast path: Historical match → instant return
- Slow path: Full pipeline with reasoning
- Fallback: Correction loop for errors

### **3. Context is King**
- Schema DDLs: What tables/columns exist
- SQL Pairs: How to write queries (OUR 31 EXAMPLES!)
- Instructions: Domain-specific rules
- Reasoning: Step-by-step plan

### **4. Retry Strategy**
- First attempt: Trust LLM
- Second attempt: Diagnose error
- Third attempt: Last chance
- Give up after 3 failures

### **5. Status Polling**
- Client polls `/asks/{query_id}/result` every 1-2 seconds
- Server updates status in background
- UI shows progress: understanding → searching → planning → generating
- User sees real-time progress

---

## 📝 NEXT IMMEDIATE STEPS

1. **Implement LLM Provider** (1-2 hours)
   - Create `llm/provider.py`
   - Support OpenAI initially
   - Add Anthropic/Ollama later

2. **Create Prompt Templates** (1 hour)
   - Convert Jinja2 templates to Python
   - Test with sample data

3. **Build SQLGenerator** (2-3 hours)
   - Implement basic workflow
   - Skip optional features initially
   - Focus on core: retrieve → reason → generate

4. **Add Post-Processing** (1 hour)
   - JSON parsing
   - SQL cleaning
   - Basic validation

5. **Test End-to-End** (2-3 hours)
   - Test with AdventureWorks
   - Verify all 31 SQL pairs are used correctly
   - Debug any issues

**Total: ~8-10 hours for MVP**

---

## ✅ COMPARISON: WHAT WE HAVE vs WRENAI

| Component | WrenAI | Our Implementation | Gap |
|-----------|--------|-------------------|-----|
| **DDL Chunking** | ✅ 5 types | ✅ Same 5 types | None |
| **Vector Storage** | ✅ ChromaDB | ✅ ChromaDB | None |
| **SQL Pairs** | ✅ Few-shot examples | ✅ 31 examples | None |
| **Historical Queries** | ✅ Caching | ✅ Same approach | None |
| **Schema Retrieval** | ✅ Semantic search | ✅ Semantic search | None |
| **LLM Provider** | ✅ Multi-provider | ❌ None | **CRITICAL** |
| **Prompt Templates** | ✅ Jinja2 | ❌ None | **CRITICAL** |
| **SQL Generation** | ✅ Full pipeline | ❌ None | **CRITICAL** |
| **Reasoning Step** | ✅ Optional | ❌ None | Important |
| **Correction Loop** | ✅ 3 retries | ❌ None | Important |
| **Intent Classification** | ✅ 4 types | ❌ None | Nice-to-have |
| **Post-Processing** | ✅ Full | ❌ None | **CRITICAL** |

**Bottom Line:** We have 100% of the indexing/retrieval layer. We need 100% of the generation layer.
