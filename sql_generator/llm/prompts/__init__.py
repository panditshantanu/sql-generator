"""
LLM Prompts Module
Contains system prompts, user prompt templates, and default instructions
"""

from .instructions import DEFAULT_SQL_INSTRUCTIONS, DEFAULT_CHAT_INSTRUCTIONS
from .intent_classification_prompts import (
    INTENT_CLASSIFICATION_SYSTEM_PROMPT,
    INTENT_CLASSIFICATION_USER_TEMPLATE
)
from .sql_reasoning_prompts import (
    SQL_REASONING_SYSTEM_PROMPT,
    SQL_REASONING_USER_TEMPLATE
)

__all__ = [
    "DEFAULT_SQL_INSTRUCTIONS",
    "DEFAULT_CHAT_INSTRUCTIONS",
    "INTENT_CLASSIFICATION_SYSTEM_PROMPT",
    "INTENT_CLASSIFICATION_USER_TEMPLATE",
    "SQL_REASONING_SYSTEM_PROMPT",
    "SQL_REASONING_USER_TEMPLATE",
]
