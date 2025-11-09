"""
Default Instructions for SQL Generation
These are best practices and guidelines that improve SQL quality
"""

DEFAULT_SQL_INSTRUCTIONS = [
    {
        "instruction_id": "default-sql-1",
        "instruction": "Always use explicit JOIN syntax (INNER JOIN, LEFT JOIN, etc.), never use implicit JOINs in WHERE clause",
        "content": "How to write JOIN queries properly?",
        "scope": "sql",
        "is_default": True,
        "category": "syntax"
    },
    {
        "instruction_id": "default-sql-2",
        "instruction": "Prefer CTEs (WITH clause) over nested subqueries for better readability and maintainability",
        "content": "How to structure complex queries?",
        "scope": "sql",
        "is_default": True,
        "category": "structure"
    },
    {
        "instruction_id": "default-sql-3",
        "instruction": "Use LIMIT clause to restrict result set size when showing sample data or top N results",
        "content": "How to limit query results?",
        "scope": "sql",
        "is_default": True,
        "category": "performance"
    },
    {
        "instruction_id": "default-sql-4",
        "instruction": "Always qualify column names with table aliases when multiple tables are involved to avoid ambiguity",
        "content": "How to reference columns in multi-table queries?",
        "scope": "sql",
        "is_default": True,
        "category": "clarity"
    },
    {
        "instruction_id": "default-sql-5",
        "instruction": "Use meaningful table aliases (e.g., 'c' for customer, 'o' for orders) instead of generic 't1', 't2'",
        "content": "How to create good table aliases?",
        "scope": "sql",
        "is_default": True,
        "category": "clarity"
    },
    {
        "instruction_id": "default-sql-6",
        "instruction": "For ranking queries (top N, bottom N), use window functions like RANK(), DENSE_RANK(), or ROW_NUMBER() with ORDER BY",
        "content": "How to find top or bottom ranked results?",
        "scope": "sql",
        "is_default": True,
        "category": "analytics"
    },
    {
        "instruction_id": "default-sql-7",
        "instruction": "When using aggregate functions (SUM, COUNT, AVG), always include a GROUP BY clause if there are non-aggregated columns",
        "content": "How to use aggregate functions correctly?",
        "scope": "sql",
        "is_default": True,
        "category": "aggregation"
    },
    {
        "instruction_id": "default-sql-8",
        "instruction": "Use COALESCE() or IFNULL() to handle NULL values in calculations and prevent unexpected results",
        "content": "How to handle NULL values in queries?",
        "scope": "sql",
        "is_default": True,
        "category": "data-quality"
    },
    {
        "instruction_id": "default-sql-9",
        "instruction": "For date comparisons, use >= and < operators with date boundaries instead of BETWEEN to avoid timezone issues",
        "content": "How to filter by date ranges?",
        "scope": "sql",
        "is_default": True,
        "category": "dates"
    },
    {
        "instruction_id": "default-sql-10",
        "instruction": "Use DISTINCT carefully and only when necessary, as it can impact query performance significantly",
        "content": "When to use DISTINCT in queries?",
        "scope": "sql",
        "is_default": True,
        "category": "performance"
    },
    {
        "instruction_id": "default-sql-11",
        "instruction": "Always include ORDER BY clause when using LIMIT to ensure consistent, predictable results",
        "content": "How to ensure consistent results with LIMIT?",
        "scope": "sql",
        "is_default": True,
        "category": "consistency"
    },
    {
        "instruction_id": "default-sql-12",
        "instruction": "Use appropriate data types in comparisons and avoid implicit type conversions that can prevent index usage",
        "content": "How to write efficient WHERE conditions?",
        "scope": "sql",
        "is_default": True,
        "category": "performance"
    }
]

DEFAULT_CHAT_INSTRUCTIONS = [
    {
        "instruction_id": "default-chat-1",
        "instruction": "Always respond in a helpful, professional tone and provide clear explanations",
        "content": "How to communicate with users?",
        "scope": "chat",
        "is_default": True,
        "category": "communication"
    },
    {
        "instruction_id": "default-chat-2",
        "instruction": "When a query is ambiguous, ask clarifying questions before proceeding",
        "content": "How to handle unclear requests?",
        "scope": "chat",
        "is_default": True,
        "category": "clarification"
    },
    {
        "instruction_id": "default-chat-3",
        "instruction": "If the user asks something outside the scope of SQL generation, politely explain the limitation",
        "content": "How to handle out-of-scope requests?",
        "scope": "chat",
        "is_default": True,
        "category": "boundaries"
    }
]

# Helper function to get instructions by scope
def get_default_instructions(scope: str = "sql"):
    """Get default instructions for a specific scope"""
    if scope == "sql":
        return DEFAULT_SQL_INSTRUCTIONS
    elif scope == "chat":
        return DEFAULT_CHAT_INSTRUCTIONS
    else:
        return []

# Helper function to format instructions for prompts
def format_instructions_for_prompt(instructions: list) -> list:
    """Format instructions for inclusion in LLM prompts"""
    return [instr["instruction"] for instr in instructions]
