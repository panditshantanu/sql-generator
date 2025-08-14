"""
SQL Validation Layer for SQL Generator.
Provides comprehensive validation of generated SQL queries.
"""

import re
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass
from enum import Enum

try:
    import sqlparse
    from sqlparse import sql, tokens
    SQLPARSE_AVAILABLE = True
except ImportError:
    SQLPARSE_AVAILABLE = False
    print("⚠️  sqlparse not installed. Install with: pip install sqlparse")


class ValidationLevel(Enum):
    """Validation strictness levels."""
    BASIC = "basic"          # Syntax + table existence
    STANDARD = "standard"    # + security rules
    STRICT = "strict"        # + performance checks
    PARANOID = "paranoid"    # + advanced semantic analysis


class ValidationSeverity(Enum):
    """Validation issue severity levels."""
    ERROR = "error"          # Blocks execution
    WARNING = "warning"      # Should be reviewed
    INFO = "info"           # Suggestions only


@dataclass
class ValidationIssue:
    """Individual validation issue."""
    severity: ValidationSeverity
    code: str
    message: str
    suggestion: Optional[str] = None
    line_number: Optional[int] = None
    column_number: Optional[int] = None


@dataclass
class ValidationResult:
    """Complete validation result."""
    is_valid: bool
    sql: str
    corrected_sql: Optional[str] = None
    issues: List[ValidationIssue] = None
    performance_score: Optional[float] = None
    security_score: Optional[float] = None
    
    def __post_init__(self):
        if self.issues is None:
            self.issues = []
    
    @property
    def has_errors(self) -> bool:
        """Check if validation has blocking errors."""
        return any(issue.severity == ValidationSeverity.ERROR for issue in self.issues)
    
    @property
    def has_warnings(self) -> bool:
        """Check if validation has warnings."""
        return any(issue.severity == ValidationSeverity.WARNING for issue in self.issues)
    
    def get_issues_by_severity(self, severity: ValidationSeverity) -> List[ValidationIssue]:
        """Get issues filtered by severity."""
        return [issue for issue in self.issues if issue.severity == severity]


class SQLValidator:
    """
    Enterprise-grade SQL validator with multiple validation layers.
    
    Validates SQL queries for:
    - Syntax correctness
    - Schema compliance 
    - Security risks
    - Performance issues
    - Semantic correctness
    """
    
    def __init__(self, 
                 validation_level: ValidationLevel = ValidationLevel.STANDARD,
                 auto_fix: bool = True,
                 schema_info: Optional[Dict] = None):
        """
        Initialize SQL validator.
        
        Args:
            validation_level: How strict validation should be
            auto_fix: Whether to attempt automatic fixes
            schema_info: Database schema information
        """
        self.validation_level = validation_level
        self.auto_fix = auto_fix
        self.schema_info = schema_info or {}
        self.logger = logging.getLogger(__name__)
        
        # Initialize validation rules
        self._init_security_rules()
        self._init_performance_rules()
        
        # Track validation statistics
        self.validation_stats = {
            "total_validations": 0,
            "syntax_errors": 0,
            "schema_errors": 0,
            "security_issues": 0,
            "auto_fixes": 0
        }
    
    def validate(self, sql: str) -> ValidationResult:
        """
        Main validation entry point.
        
        Args:
            sql: SQL query to validate
            
        Returns:
            ValidationResult with all issues and suggestions
        """
        self.validation_stats["total_validations"] += 1
        
        # Clean input SQL
        sql = self._clean_sql(sql)
        
        # Initialize result
        result = ValidationResult(is_valid=True, sql=sql)
        
        # Run validation pipeline based on level
        self._validate_syntax(sql, result)
        
        if self.validation_level != ValidationLevel.BASIC:
            self._validate_schema(sql, result)
            self._validate_security(sql, result)
        
        if self.validation_level in [ValidationLevel.STRICT, ValidationLevel.PARANOID]:
            self._validate_performance(sql, result)
        
        if self.validation_level == ValidationLevel.PARANOID:
            self._validate_semantics(sql, result)
        
        # Determine overall validity
        result.is_valid = not result.has_errors
        
        # Attempt auto-fixes if enabled
        if self.auto_fix and result.has_errors:
            result.corrected_sql = self._attempt_auto_fix(sql, result.issues)
            if result.corrected_sql and result.corrected_sql != sql:
                self.validation_stats["auto_fixes"] += 1
                
                # Re-validate corrected SQL
                corrected_result = self.validate(result.corrected_sql)
                if corrected_result.is_valid:
                    result.issues.append(ValidationIssue(
                        severity=ValidationSeverity.INFO,
                        code="AUTO_FIX_APPLIED",
                        message="SQL was automatically corrected",
                        suggestion="Review the corrected SQL before execution"
                    ))
        
        self.logger.debug(f"Validation completed: valid={result.is_valid}, issues={len(result.issues)}")
        return result
    
    def _validate_syntax(self, sql: str, result: ValidationResult) -> None:
        """Validate SQL syntax using sqlparse."""
        if not SQLPARSE_AVAILABLE:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                code="SQLPARSE_UNAVAILABLE",
                message="SQL syntax validation unavailable",
                suggestion="Install sqlparse: pip install sqlparse"
            ))
            return
        
        try:
            # Parse SQL
            parsed = sqlparse.parse(sql)
            
            if not parsed:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    code="SYNTAX_EMPTY_QUERY",
                    message="Empty or invalid SQL query",
                    suggestion="Provide a valid SQL statement"
                ))
                self.validation_stats["syntax_errors"] += 1
                return
            
            # Check for basic syntax issues
            for statement in parsed:
                self._check_statement_syntax(statement, result)
        
        except Exception as e:
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                code="SYNTAX_PARSE_ERROR",
                message=f"SQL parsing failed: {str(e)}",
                suggestion="Check SQL syntax for errors"
            ))
            self.validation_stats["syntax_errors"] += 1
    
    def _check_statement_syntax(self, statement, result: ValidationResult) -> None:
        """Check individual statement syntax."""
        sql_str = str(statement).strip()
        
        # Check for incomplete statements
        if sql_str.endswith(',') or sql_str.endswith('AND') or sql_str.endswith('OR'):
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                code="SYNTAX_INCOMPLETE",
                message="SQL statement appears incomplete",
                suggestion="Complete the SQL statement"
            ))
        
        # Check for unmatched parentheses
        if sql_str.count('(') != sql_str.count(')'):
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                code="SYNTAX_UNMATCHED_PARENS",
                message="Unmatched parentheses in SQL",
                suggestion="Check parentheses matching"
            ))
        
        # Check for basic SQL structure
        sql_upper = sql_str.upper()
        if not any(keyword in sql_upper for keyword in ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WITH']):
            result.issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                code="SYNTAX_NO_MAIN_CLAUSE",
                message="No main SQL clause found",
                suggestion="Ensure SQL contains SELECT, INSERT, UPDATE, or DELETE"
            ))
    
    def _validate_schema(self, sql: str, result: ValidationResult) -> None:
        """Validate SQL against database schema."""
        if not self.schema_info:
            return
        
        # Extract table and column references
        tables_used = self._extract_tables_from_sql(sql)
        columns_used = self._extract_columns_from_sql(sql)
        
        # Check table existence
        schema_tables = set()
        if 'tables' in self.schema_info:
            schema_tables = set(self.schema_info['tables'].keys())
        
        for table in tables_used:
            if table.lower() not in [t.lower() for t in schema_tables]:
                # Check for similar table names (typo detection)
                suggestion = self._find_similar_name(table, schema_tables)
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    code="SCHEMA_TABLE_NOT_FOUND",
                    message=f"Table '{table}' not found in schema",
                    suggestion=f"Did you mean '{suggestion}'?" if suggestion else "Check available table names"
                ))
                self.validation_stats["schema_errors"] += 1
        
        # Check column existence (basic check)
        for table, columns in columns_used.items():
            if table in self.schema_info.get('tables', {}):
                schema_columns = set(self.schema_info['tables'][table].get('columns', {}).keys())
                for column in columns:
                    if column.lower() not in [c.lower() for c in schema_columns]:
                        suggestion = self._find_similar_name(column, schema_columns)
                        result.issues.append(ValidationIssue(
                            severity=ValidationSeverity.ERROR,
                            code="SCHEMA_COLUMN_NOT_FOUND",
                            message=f"Column '{column}' not found in table '{table}'",
                            suggestion=f"Did you mean '{suggestion}'?" if suggestion else "Check available column names"
                        ))
                        self.validation_stats["schema_errors"] += 1
    
    def _validate_security(self, sql: str, result: ValidationResult) -> None:
        """Validate SQL for security risks."""
        sql_upper = sql.upper()
        
        # Check for dangerous operations
        dangerous_operations = [
            ('DROP', "DROP statements can destroy data"),
            ('DELETE', "DELETE without WHERE can remove all data"),
            ('TRUNCATE', "TRUNCATE removes all table data"),
            ('ALTER', "ALTER statements modify schema structure")
        ]
        
        for operation, warning in dangerous_operations:
            if operation in sql_upper:
                # Special check for DELETE without WHERE
                if operation == 'DELETE' and 'WHERE' not in sql_upper:
                    result.issues.append(ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        code="SECURITY_UNSAFE_DELETE",
                        message="DELETE without WHERE clause",
                        suggestion="Add WHERE clause to limit deletion"
                    ))
                else:
                    result.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        code=f"SECURITY_{operation}_DETECTED",
                        message=f"{operation} operation detected: {warning}",
                        suggestion="Ensure this operation is intended"
                    ))
                self.validation_stats["security_issues"] += 1
        
        # Check for SQL injection patterns
        injection_patterns = [
            (r"';.*--", "Potential SQL injection pattern"),
            (r"UNION.*SELECT", "UNION-based injection pattern"),
            (r"1=1", "Always-true condition (potential injection)"),
            (r"OR.*1.*=.*1", "OR 1=1 pattern (potential injection)")
        ]
        
        for pattern, message in injection_patterns:
            if re.search(pattern, sql_upper):
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    code="SECURITY_INJECTION_PATTERN",
                    message=message,
                    suggestion="Review query for security risks"
                ))
    
    def _validate_performance(self, sql: str, result: ValidationResult) -> None:
        """Validate SQL for performance issues."""
        sql_upper = sql.upper()
        
        # Check for performance anti-patterns
        performance_issues = [
            ('SELECT *', "SELECT * can be inefficient", "Specify only needed columns"),
            ('LIKE \'%', "Leading wildcard prevents index usage", "Use full-text search or rethink query"),
            ('NOT IN', "NOT IN can be slow with NULLs", "Consider NOT EXISTS or LEFT JOIN"),
            ('DISTINCT', "DISTINCT can be expensive", "Ensure it's necessary"),
        ]
        
        for pattern, message, suggestion in performance_issues:
            if pattern in sql_upper:
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    code=f"PERFORMANCE_{pattern.replace(' ', '_').replace('*', 'STAR')}",
                    message=f"Performance consideration: {message}",
                    suggestion=suggestion
                ))
        
        # Check for Cartesian products (missing JOIN conditions)
        if 'FROM' in sql_upper and 'JOIN' not in sql_upper:
            comma_count = sql.count(',')
            if comma_count > 0:  # Multiple tables without explicit JOIN
                result.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    code="PERFORMANCE_POTENTIAL_CARTESIAN",
                    message="Multiple tables without explicit JOIN may cause Cartesian product",
                    suggestion="Use explicit JOIN syntax with proper conditions"
                ))
    
    def _validate_semantics(self, sql: str, result: ValidationResult) -> None:
        """Advanced semantic validation."""
        # This is a placeholder for advanced semantic checks
        # Could include:
        # - JOIN condition validation
        # - Data type compatibility
        # - Aggregate function usage
        # - Subquery correlation
        pass
    
    def _extract_tables_from_sql(self, sql: str) -> Set[str]:
        """Extract table names from SQL query."""
        tables = set()
        
        # Simple regex-based extraction (could be improved with proper parsing)
        # FROM clause
        from_matches = re.findall(r'FROM\s+(\w+)', sql, re.IGNORECASE)
        tables.update(from_matches)
        
        # JOIN clauses
        join_matches = re.findall(r'JOIN\s+(\w+)', sql, re.IGNORECASE)
        tables.update(join_matches)
        
        # UPDATE/INSERT/DELETE
        update_matches = re.findall(r'UPDATE\s+(\w+)', sql, re.IGNORECASE)
        tables.update(update_matches)
        
        insert_matches = re.findall(r'INTO\s+(\w+)', sql, re.IGNORECASE)
        tables.update(insert_matches)
        
        return tables
    
    def _extract_columns_from_sql(self, sql: str) -> Dict[str, Set[str]]:
        """Extract column references by table."""
        # This is a simplified implementation
        # A full implementation would use proper SQL parsing
        columns_by_table = {}
        
        # Extract table.column patterns
        column_matches = re.findall(r'(\w+)\.(\w+)', sql, re.IGNORECASE)
        for table, column in column_matches:
            if table not in columns_by_table:
                columns_by_table[table] = set()
            columns_by_table[table].add(column)
        
        return columns_by_table
    
    def _find_similar_name(self, name: str, candidates: Set[str]) -> Optional[str]:
        """Find similar name for typo suggestions."""
        name_lower = name.lower()
        
        # Exact case-insensitive match
        for candidate in candidates:
            if candidate.lower() == name_lower:
                return candidate
        
        # Simple similarity check (could use Levenshtein distance)
        for candidate in candidates:
            if candidate.lower().startswith(name_lower[:3]):
                return candidate
            if name_lower.startswith(candidate.lower()[:3]):
                return candidate
        
        return None
    
    def _attempt_auto_fix(self, sql: str, issues: List[ValidationIssue]) -> Optional[str]:
        """Attempt to automatically fix common SQL issues."""
        fixed_sql = sql
        
        for issue in issues:
            if issue.code == "SYNTAX_INCOMPLETE":
                # Remove trailing commas/operators
                fixed_sql = fixed_sql.rstrip(', AND OR')
            
            elif issue.code == "SYNTAX_UNMATCHED_PARENS":
                # Balance parentheses (simple approach)
                open_count = fixed_sql.count('(')
                close_count = fixed_sql.count(')')
                if open_count > close_count:
                    fixed_sql += ')' * (open_count - close_count)
                elif close_count > open_count:
                    fixed_sql = '(' * (close_count - open_count) + fixed_sql
        
        return fixed_sql if fixed_sql != sql else None
    
    def _clean_sql(self, sql: str) -> str:
        """Clean and normalize SQL input."""
        # Remove extra whitespace
        sql = re.sub(r'\s+', ' ', sql.strip())
        
        # Remove trailing semicolons for parsing
        sql = sql.rstrip(';')
        
        return sql
    
    def _init_security_rules(self) -> None:
        """Initialize security validation rules."""
        self.security_rules = {
            'dangerous_keywords': ['DROP', 'DELETE', 'TRUNCATE', 'ALTER'],
            'injection_patterns': [
                r"';.*--",
                r"UNION.*SELECT", 
                r"1=1",
                r"OR.*1.*=.*1"
            ]
        }
    
    def _init_performance_rules(self) -> None:
        """Initialize performance validation rules."""
        self.performance_rules = {
            'anti_patterns': [
                'SELECT *',
                'LIKE \'%',
                'NOT IN',
                'DISTINCT'
            ]
        }
    
    def get_validation_stats(self) -> Dict[str, int]:
        """Get validation statistics."""
        return self.validation_stats.copy()
    
    def reset_stats(self) -> None:
        """Reset validation statistics."""
        self.validation_stats = {k: 0 for k in self.validation_stats.keys()}


# Convenience function for quick validation
def validate_sql(sql: str, 
                schema_info: Optional[Dict] = None,
                level: ValidationLevel = ValidationLevel.STANDARD) -> ValidationResult:
    """
    Quick SQL validation function.
    
    Args:
        sql: SQL query to validate
        schema_info: Optional schema information
        level: Validation strictness level
        
    Returns:
        ValidationResult
    """
    validator = SQLValidator(
        validation_level=level,
        schema_info=schema_info
    )
    return validator.validate(sql)
