"""
Configuration settings for SQL Generator pipelines.
Default threshold and limit values optimized for text-to-SQL generation.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RetrievalConfig:
    """Configuration for retrieval pipelines"""
    
    # Table retrieval settings
    table_retrieval_size: int = 10
    table_similarity_threshold: float = 0.0  # Allow positive correlation (cosine similarity can be negative)
    
    # Column retrieval settings
    column_retrieval_size: int = 100
    
    # Historical question retrieval
    historical_question_retrieval_size: int = 5
    historical_question_similarity_threshold: float = 0.9  # High threshold for historical matches
    
    # SQL pairs retrieval (few-shot examples)
    sql_pairs_retrieval_size: int = 10
    sql_pairs_similarity_threshold: float = 0.7  # Default threshold
    
    # Instructions retrieval (for SQL generation guidance)
    instructions_similarity_threshold: float = 0.7  # Default threshold
    
    # Column pruning
    enable_column_pruning: bool = True


@dataclass
class LLMConfig:
    """Configuration for LLM provider"""
    
    provider: str = "ollama"
    model: str = "llama2:7b"  # Best fit for 4GB GPU - good balance of quality and speed
    temperature: float = 0.0
    max_tokens: Optional[int] = 2000  # Limit output tokens
    timeout: int = 60  # Reasonable timeout for GPU inference


@dataclass
class Config:
    """Main configuration object"""
    
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)


# Global config instance
config = Config()


def get_config() -> Config:
    """Get the global configuration instance"""
    return config


def update_config(**kwargs):
    """Update configuration values
    
    Examples:
        update_config(
            retrieval__table_similarity_threshold=0.6,
            llm__temperature=0.1
        )
    """
    for key, value in kwargs.items():
        if '__' in key:
            section, param = key.split('__', 1)
            if hasattr(config, section):
                section_obj = getattr(config, section)
                if hasattr(section_obj, param):
                    setattr(section_obj, param, value)
                else:
                    raise ValueError(f"Unknown config parameter: {section}.{param}")
            else:
                raise ValueError(f"Unknown config section: {section}")
        else:
            raise ValueError(f"Config key must be in format 'section__parameter', got: {key}")
