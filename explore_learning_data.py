"""
Show the actual stored learning data 
Demonstrates where the 'intelligence' lives
"""
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sql_generator.core.pattern_learning import PatternLearningSystem
import sqlite3
import json
from datetime import datetime

def explore_learning_storage():
    """Explore where and how learning data is stored"""
    print("🗄️  EXPLORING THE LEARNING DATA STORAGE")
    print("=" * 50)
    
    learning_system = PatternLearningSystem("data/learning_storage_demo")
    
    # Add some sample data
    print("📝 Adding sample learning data...")
    examples = [
        ("Find all employees in HR department", "SELECT * FROM employees WHERE dept='HR'", True, 4.5),
        ("Show sales last quarter", "SELECT * FROM sales WHERE date > '2024-01-01'", True, 4.0),
        ("Count products by category", "SELECT category, COUNT(*) FROM products GROUP BY category", True, 4.8)
    ]
    
    for query, sql, success, rating in examples:
        learning_system.learn_from_query(query, sql, success, rating)
        print(f"✓ {query}")
    
    print("\n" + "=" * 50)
    print("🔍 EXAMINING THE STORED DATA...")
    print("-" * 30)
    
    # Show database contents
    db_path = learning_system.patterns_db
    print(f"📊 Database Location: {db_path}")
    
    with sqlite3.connect(db_path) as conn:
        # Show patterns table
        print("\n📋 PATTERNS TABLE:")
        patterns = conn.execute("""
            SELECT pattern_id, pattern_type, keywords, success_count, 
                   failure_count, avg_rating, metadata
            FROM patterns
            ORDER BY avg_rating DESC
        """).fetchall()
        
        for i, pattern in enumerate(patterns[:5], 1):  # Show top 5
            print(f"\n{i}. Pattern ID: {pattern[0]}")
            print(f"   Type: {pattern[1]}")
            print(f"   Keywords: {json.loads(pattern[2])}")
            print(f"   Success/Failure: {pattern[3]}/{pattern[4]}")
            print(f"   Rating: {pattern[5]:.2f}")
            if pattern[6]:
                metadata = json.loads(pattern[6])
                print(f"   Metadata: {metadata}")
        
        print(f"\n📊 Total patterns stored: {len(patterns)}")
        
        # Show query history
        print("\n📜 QUERY HISTORY TABLE:")
        queries = conn.execute("""
            SELECT user_input, validation_passed, user_rating, timestamp
            FROM query_history
            ORDER BY timestamp DESC
        """).fetchall()
        
        for i, query in enumerate(queries[:3], 1):  # Show recent 3
            print(f"\n{i}. Query: '{query[0]}'")
            print(f"   Validation: {'✅' if query[1] else '❌'}")
            print(f"   Rating: {query[2]}")
            print(f"   Timestamp: {query[3]}")
    
    print("\n" + "=" * 50)
    print("🏗️  FILE STRUCTURE:")
    print("-" * 30)
    
    data_dir = learning_system.data_dir
    print(f"📂 Learning Data Directory: {data_dir}")
    
    if os.path.exists(data_dir):
        for file in os.listdir(data_dir):
            file_path = os.path.join(data_dir, file)
            size = os.path.getsize(file_path)
            print(f"   📄 {file} ({size:,} bytes)")
            
            if file.endswith('.json'):
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    print(f"      Contains: {len(data)} sections")
                    for key in data.keys():
                        print(f"        - {key}: {len(data[key])} items")
    
    print("\n" + "=" * 50)
    print("🧠 HOW THE DATA IS USED:")
    print("-" * 30)
    
    # Demonstrate pattern lookup
    test_query = "Find employees in marketing"
    print(f"🔍 Test Query: '{test_query}'")
    
    # Show the lookup process
    keywords = learning_system.extract_keywords(test_query)
    print(f"   Keywords: {keywords}")
    
    matches = learning_system.find_matching_patterns(test_query)
    print(f"   Found {len(matches)} matching patterns:")
    
    with sqlite3.connect(db_path) as conn:
        for pattern, similarity in matches[:2]:
            print(f"\n   📋 Pattern: {pattern.pattern_id}")
            print(f"      Similarity Score: {similarity:.3f}")
            print(f"      Pattern Keywords: {pattern.keywords}")
            print(f"      Common Keywords: {set(keywords) & set(pattern.keywords)}")
            print(f"      Success Rate: {pattern.success_count}/{pattern.success_count + pattern.failure_count}")
            
            # Show how this pattern was learned
            query_record = conn.execute("""
                SELECT user_input, user_rating, timestamp
                FROM query_history
                WHERE patterns_used LIKE ?
                ORDER BY timestamp DESC LIMIT 1
            """, (f'%{pattern.pattern_id}%',)).fetchone()
            
            if query_record:
                print(f"      📚 Learned from: '{query_record[0]}'")
                print(f"      📅 On: {query_record[2]}")
                print(f"      ⭐ User rated: {query_record[1]}/5.0")
    
    print("\n" + "=" * 50)
    print("💡 KEY TAKEAWAYS:")
    print("✅ All patterns are stored in SQLite database")
    print("✅ Every user interaction creates learning records") 
    print("✅ Patterns include keywords, success rates, ratings")
    print("✅ System uses similarity matching to find relevant patterns")
    print("✅ Templates and metadata guide SQL generation")
    print("✅ Learning data persists between sessions")
    print("✅ No hardcoded business logic - all learned from usage!")
    
    print("\n🎯 The 'intelligence' lives in these data files!")
    print("📈 More user interactions = Better pattern recognition")

if __name__ == "__main__":
    explore_learning_storage()
