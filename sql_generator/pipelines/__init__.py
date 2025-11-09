"""
Pipeline Infrastructure
Base classes and utilities for LangGraph-based pipelines
"""

from typing import TypedDict, Optional, List, Dict, Any
from abc import ABC, abstractmethod
import logging

logger = logging.getLogger(__name__)


# Common state types for all pipelines
class BaseState(TypedDict):
    """Base state that all pipelines inherit from"""
    query: str
    project_id: Optional[str]
    error: Optional[str]


class RetrievalState(BaseState):
    """State for retrieval pipelines"""
    query_embedding: Optional[Any]
    results: Optional[List[Dict[str, Any]]]
    formatted_output: Optional[Dict[str, Any]]


class GenerationState(BaseState):
    """State for generation pipelines"""
    contexts: Optional[List[str]]
    sql_samples: Optional[List[Dict[str, str]]]
    instructions: Optional[List[str]]
    prompt: Optional[str]
    generated_output: Optional[str]
    validation_result: Optional[Dict[str, Any]]


# Base pipeline class
class BasePipeline(ABC):
    """
    Base class for all pipelines
    Provides common functionality and interface
    """
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def build_graph(self):
        """Build and return the LangGraph workflow"""
        pass
    
    @abstractmethod
    async def run(self, **kwargs):
        """Run the pipeline with given inputs"""
        pass
