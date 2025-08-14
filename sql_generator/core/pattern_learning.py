"""
Query Pattern Learning System
Adaptive learning from user interactions without hardcoded rules
"""
import json
import sqlite3
import os
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from collections import defaultdict
import re

@dataclass
class QueryPattern:
    """Represents a learned query pattern"""
    pattern_id: str
    pattern_type: str  # 'intent', 'entity', 'structure'
    keywords: List[str]
    success_count: int
    failure_count: int
    avg_rating: float
    template: Optional[str] = None
    metadata: Optional[Dict] = None
    created_at: str = ""
    last_used: str = ""

@dataclass
class UserQuery:
    """Represents a user query and its results"""
    query_id: str
    user_input: str
    generated_sql: str
    validation_passed: bool
    user_rating: Optional[float]
    execution_success: bool
    timestamp: str
    patterns_used: List[str]

class PatternLearningSystem:
    """Main system for learning and applying query patterns"""
    
    def __init__(self, data_dir: str = "data/learning"):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        
        # File paths
        self.patterns_db = os.path.join(data_dir, "patterns.db")
        self.query_history = os.path.join(data_dir, "query_history.jsonl")
        self.entity_mappings = os.path.join(data_dir, "entity_mappings.json")
        
        # Initialize storage
        self._init_database()
        self._load_entity_mappings()
        
    def _init_database(self):
        """Initialize SQLite database for patterns"""
        with sqlite3.connect(self.patterns_db) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patterns (
                    pattern_id TEXT PRIMARY KEY,
                    pattern_type TEXT,
                    keywords TEXT,
                    success_count INTEGER,
                    failure_count INTEGER,
                    avg_rating REAL,
                    template TEXT,
                    metadata TEXT,
                    created_at TEXT,
                    last_used TEXT
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS query_history (
                    query_id TEXT PRIMARY KEY,
                    user_input TEXT,
                    generated_sql TEXT,
                    validation_passed BOOLEAN,
                    user_rating REAL,
                    execution_success BOOLEAN,
                    timestamp TEXT,
                    patterns_used TEXT
                )
            """)
    
    def _load_entity_mappings(self):
        """Load entity mappings from file"""
        if os.path.exists(self.entity_mappings):
            with open(self.entity_mappings, 'r') as f:
                self.entity_map = json.load(f)
        else:
            self.entity_map = {
                "department_aliases": {},
                "temporal_phrases": {},
                "table_preferences": {},
                "common_joins": {}
            }
    
    def _save_entity_mappings(self):
        """Save entity mappings to file"""
        with open(self.entity_mappings, 'w') as f:
            json.dump(self.entity_map, f, indent=2)
    
    def extract_keywords(self, text: str) -> List[str]:
        """Extract meaningful keywords from text"""
        # Simple keyword extraction - in production, use NLP
        words = re.findall(r'\b\w+\b', text.lower())
        # Filter out common stop words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from'}
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        return keywords
    
    def learn_from_query(self, user_input: str, generated_sql: str, 
                        validation_passed: bool, user_rating: float = None,
                        execution_success: bool = True) -> str:
        """Learn patterns from a query interaction"""
        query_id = f"q_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        timestamp = datetime.now().isoformat()
        
        # Extract patterns from the interaction
        discovered_patterns = self._discover_patterns(user_input, generated_sql, validation_passed, user_rating)
        
        # Store query record
        query_record = UserQuery(
            query_id=query_id,
            user_input=user_input,
            generated_sql=generated_sql,
            validation_passed=validation_passed,
            user_rating=user_rating,
            execution_success=execution_success,
            timestamp=timestamp,
            patterns_used=[p.pattern_id for p in discovered_patterns]
        )
        
        self._store_query_record(query_record)
        
        # Update or create patterns
        for pattern in discovered_patterns:
            self._update_pattern(pattern, user_rating or 3.0, validation_passed and execution_success)
        
        return query_id
    
    def _discover_patterns(self, user_input: str, generated_sql: str, 
                          validation_passed: bool, user_rating: float) -> List[QueryPattern]:
        """Discover patterns from user interaction"""
        patterns = []
        keywords = self.extract_keywords(user_input)
        timestamp = datetime.now().isoformat()
        
        # Intent patterns - what is the user trying to do?
        intent_pattern = self._analyze_intent(user_input, generated_sql, keywords)
        if intent_pattern:
            patterns.append(intent_pattern)
        
        # Entity patterns - what entities are mentioned?
        entity_patterns = self._analyze_entities(user_input, generated_sql, keywords)
        patterns.extend(entity_patterns)
        
        # Structure patterns - what SQL structures work?
        structure_pattern = self._analyze_structure(user_input, generated_sql, keywords)
        if structure_pattern:
            patterns.append(structure_pattern)
        
        return patterns
    
    def _analyze_intent(self, user_input: str, generated_sql: str, keywords: List[str]) -> Optional[QueryPattern]:
        """Analyze user intent and create intent pattern"""
        intent_indicators = {
            "search": ["find", "show", "get", "list", "search"],
            "count": ["count", "how many", "total", "number"],
            "filter": ["where", "with", "having", "only"],
            "temporal": ["last", "this", "previous", "recent", "today", "yesterday"],
            "aggregate": ["sum", "average", "max", "min", "total"]
        }
        
        detected_intents = []
        for intent, indicators in intent_indicators.items():
            if any(indicator in user_input.lower() for indicator in indicators):
                detected_intents.append(intent)
        
        if detected_intents:
            pattern_id = f"intent_{'_'.join(detected_intents)}_{hash(''.join(keywords)) % 10000}"
            return QueryPattern(
                pattern_id=pattern_id,
                pattern_type="intent",
                keywords=keywords,
                success_count=0,
                failure_count=0,
                avg_rating=0.0,
                template=None,
                metadata={"intents": detected_intents, "sql_snippet": generated_sql[:100]},
                created_at=datetime.now().isoformat()
            )
        return None
    
    def _analyze_entities(self, user_input: str, generated_sql: str, keywords: List[str]) -> List[QueryPattern]:
        """Analyze entities and create entity patterns"""
        patterns = []
        
        # Look for potential department names
        dept_words = ["department", "dept", "division", "team", "group"]
        if any(word in user_input.lower() for word in dept_words):
            # Extract potential department name
            for keyword in keywords:
                if keyword not in dept_words:
                    pattern_id = f"entity_department_{keyword}_{hash(user_input) % 10000}"
                    patterns.append(QueryPattern(
                        pattern_id=pattern_id,
                        pattern_type="entity",
                        keywords=[keyword],
                        success_count=0,
                        failure_count=0,
                        avg_rating=0.0,
                        metadata={"entity_type": "department", "entity_value": keyword},
                        created_at=datetime.now().isoformat()
                    ))
        
        # Look for temporal entities
        temporal_words = ["last", "this", "previous", "month", "quarter", "year", "week"]
        temporal_entities = [kw for kw in keywords if kw in temporal_words]
        if temporal_entities:
            pattern_id = f"entity_temporal_{'_'.join(temporal_entities)}_{hash(user_input) % 10000}"
            patterns.append(QueryPattern(
                pattern_id=pattern_id,
                pattern_type="entity",
                keywords=temporal_entities,
                success_count=0,
                failure_count=0,
                avg_rating=0.0,
                metadata={"entity_type": "temporal", "phrases": temporal_entities},
                created_at=datetime.now().isoformat()
            ))
        
        return patterns
    
    def _analyze_structure(self, user_input: str, generated_sql: str, keywords: List[str]) -> Optional[QueryPattern]:
        """Analyze SQL structure and create structure pattern"""
        # Extract key SQL components
        sql_lower = generated_sql.lower()
        has_join = "join" in sql_lower
        has_where = "where" in sql_lower
        has_group_by = "group by" in sql_lower
        has_order_by = "order by" in sql_lower
        
        # Create structure signature
        structure_elements = []
        if has_join:
            structure_elements.append("JOIN")
        if has_where:
            structure_elements.append("WHERE")
        if has_group_by:
            structure_elements.append("GROUP_BY")
        if has_order_by:
            structure_elements.append("ORDER_BY")
        
        if structure_elements:
            pattern_id = f"structure_{'_'.join(structure_elements)}_{hash(''.join(keywords)) % 10000}"
            return QueryPattern(
                pattern_id=pattern_id,
                pattern_type="structure",
                keywords=keywords,
                success_count=0,
                failure_count=0,
                avg_rating=0.0,
                template=generated_sql,  # Store as template
                metadata={"structure_elements": structure_elements},
                created_at=datetime.now().isoformat()
            )
        return None
    
    def _update_pattern(self, pattern: QueryPattern, rating: float, success: bool):
        """Update or create pattern in database"""
        with sqlite3.connect(self.patterns_db) as conn:
            # Check if pattern exists
            existing = conn.execute(
                "SELECT * FROM patterns WHERE pattern_id = ?", 
                (pattern.pattern_id,)
            ).fetchone()
            
            if existing:
                # Update existing pattern
                old_success, old_failure, old_rating = existing[3], existing[4], existing[5]
                new_success = old_success + (1 if success else 0)
                new_failure = old_failure + (0 if success else 1)
                
                # Calculate new average rating
                total_ratings = old_success + old_failure + 1
                new_avg_rating = ((old_rating * (total_ratings - 1)) + rating) / total_ratings
                
                conn.execute("""
                    UPDATE patterns 
                    SET success_count = ?, failure_count = ?, avg_rating = ?, last_used = ?
                    WHERE pattern_id = ?
                """, (new_success, new_failure, new_avg_rating, datetime.now().isoformat(), pattern.pattern_id))
            else:
                # Create new pattern
                pattern.success_count = 1 if success else 0
                pattern.failure_count = 0 if success else 1
                pattern.avg_rating = rating
                pattern.last_used = datetime.now().isoformat()
                
                conn.execute("""
                    INSERT INTO patterns 
                    (pattern_id, pattern_type, keywords, success_count, failure_count, 
                     avg_rating, template, metadata, created_at, last_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    pattern.pattern_id, pattern.pattern_type, json.dumps(pattern.keywords),
                    pattern.success_count, pattern.failure_count, pattern.avg_rating,
                    pattern.template, json.dumps(pattern.metadata),
                    pattern.created_at, pattern.last_used
                ))
    
    def _store_query_record(self, query: UserQuery):
        """Store query record in database"""
        with sqlite3.connect(self.patterns_db) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO query_history
                (query_id, user_input, generated_sql, validation_passed, user_rating,
                 execution_success, timestamp, patterns_used)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                query.query_id, query.user_input, query.generated_sql,
                query.validation_passed, query.user_rating, query.execution_success,
                query.timestamp, json.dumps(query.patterns_used)
            ))
    
    def find_matching_patterns(self, user_input: str, top_k: int = 5) -> List[Tuple[QueryPattern, float]]:
        """Find patterns that match user input"""
        keywords = self.extract_keywords(user_input)
        
        with sqlite3.connect(self.patterns_db) as conn:
            rows = conn.execute("""
                SELECT pattern_id, pattern_type, keywords, success_count, failure_count,
                       avg_rating, template, metadata, created_at, last_used
                FROM patterns
                WHERE success_count > failure_count AND avg_rating > 2.5
                ORDER BY avg_rating DESC, success_count DESC
            """).fetchall()
        
        matches = []
        for row in rows:
            pattern = QueryPattern(
                pattern_id=row[0],
                pattern_type=row[1],
                keywords=json.loads(row[2]),
                success_count=row[3],
                failure_count=row[4],
                avg_rating=row[5],
                template=row[6],
                metadata=json.loads(row[7]) if row[7] else {},
                created_at=row[8],
                last_used=row[9]
            )
            
            # Calculate similarity score
            similarity = self._calculate_similarity(keywords, pattern.keywords)
            if similarity > 0.2:  # Minimum threshold
                matches.append((pattern, similarity))
        
        # Sort by similarity and return top_k
        matches.sort(key=lambda x: x[1], reverse=True)
        return matches[:top_k]
    
    def _calculate_similarity(self, keywords1: List[str], keywords2: List[str]) -> float:
        """Calculate similarity between two keyword lists"""
        if not keywords1 or not keywords2:
            return 0.0
        
        set1, set2 = set(keywords1), set(keywords2)
        intersection = set1 & set2
        union = set1 | set2
        
        return len(intersection) / len(union)  # Jaccard similarity
    
    def get_pattern_suggestions(self, user_input: str) -> Dict[str, Any]:
        """Get pattern-based suggestions for query generation"""
        matching_patterns = self.find_matching_patterns(user_input)
        
        suggestions = {
            "intent_hints": [],
            "entity_mappings": [],
            "structure_templates": [],
            "confidence_score": 0.0
        }
        
        total_confidence = 0.0
        pattern_count = 0
        
        for pattern, similarity in matching_patterns:
            confidence = similarity * (pattern.avg_rating / 5.0) * (pattern.success_count / (pattern.success_count + pattern.failure_count + 1))
            total_confidence += confidence
            pattern_count += 1
            
            if pattern.pattern_type == "intent":
                suggestions["intent_hints"].append({
                    "intents": pattern.metadata.get("intents", []),
                    "confidence": confidence,
                    "pattern_id": pattern.pattern_id
                })
            elif pattern.pattern_type == "entity":
                suggestions["entity_mappings"].append({
                    "entity_type": pattern.metadata.get("entity_type"),
                    "entity_value": pattern.metadata.get("entity_value"),
                    "keywords": pattern.keywords,
                    "confidence": confidence
                })
            elif pattern.pattern_type == "structure":
                suggestions["structure_templates"].append({
                    "template": pattern.template,
                    "structure_elements": pattern.metadata.get("structure_elements", []),
                    "confidence": confidence
                })
        
        suggestions["confidence_score"] = total_confidence / max(pattern_count, 1)
        return suggestions
    
    def get_learning_stats(self) -> Dict[str, Any]:
        """Get statistics about learned patterns"""
        with sqlite3.connect(self.patterns_db) as conn:
            pattern_stats = conn.execute("""
                SELECT pattern_type, COUNT(*), AVG(avg_rating), SUM(success_count), SUM(failure_count)
                FROM patterns
                GROUP BY pattern_type
            """).fetchall()
            
            total_queries = conn.execute("""
                SELECT COUNT(*) FROM query_history
            """).fetchone()[0]
            
            recent_queries = conn.execute("""
                SELECT COUNT(*) FROM query_history 
                WHERE timestamp > datetime('now', '-7 days')
            """).fetchone()[0]
        
        return {
            "total_patterns": sum(row[1] for row in pattern_stats),
            "total_queries": total_queries,
            "recent_queries_7d": recent_queries,
            "pattern_breakdown": {
                row[0]: {
                    "count": row[1],
                    "avg_rating": round(row[2], 2),
                    "success_rate": round(row[3] / (row[3] + row[4]) * 100, 2) if (row[3] + row[4]) > 0 else 0
                }
                for row in pattern_stats
            }
        }
