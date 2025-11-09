"""
LLM Integration for SQL Generation
Local Ollama models - completely free
"""

from .provider import (
    LLMProvider,
    OllamaProvider,
    get_llm_provider
)

# Import prompts submodule
from . import prompts

__all__ = [
    "LLMProvider",
    "OllamaProvider",
    "get_llm_provider",
    "prompts",
]
