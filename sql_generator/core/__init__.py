"""
Core functionality for the SQL Generator project.
"""

from .generator import SQLGenerator, SQLResult
from .sql_validator import SQLValidator, ValidationLevel, ValidationResult, ValidationSeverity
from .exceptions import (
    SQLGeneratorError,
    SchemaValidationError,
    EmbeddingError,
    ConfigurationError,
    DatabaseConnectionError
)

__all__ = [
    'SQLGenerator',
    'SQLResult',
    'SQLValidator',
    'ValidationLevel',
    'ValidationResult', 
    'ValidationSeverity',
    'SQLGeneratorError',
    'SchemaValidationError',
    'EmbeddingError',
    'ConfigurationError',
    'DatabaseConnectionError'
]
