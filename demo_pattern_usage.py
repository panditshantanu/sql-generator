"""
Simple demonstration of how patterns are used in practice
Shows the before/after effect of pattern learning
"""
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sql_generator.core.pattern_learning import PatternLearningSystem
import time

def demonstrate_pattern_usage():
    """Simple demo showing how patterns are actually used"""
    print("🎯 HOW PATTERNS ARE USED - Step by Step Demo")
    print("=" * 55)
    
    learning_system = PatternLearningSystem("data/pattern_demo")
    
    print("📚 STEP 1: Learning from successful interactions...")
    print("-" * 30)
    
    # Simulate successful user interactions
    training_examples = [
        {
            "query": "Find employees in engineering department",
            "sql": "SELECT e.*, d.department_name FROM employees e JOIN departments d ON e.department_id = d.id WHERE d.department_name = 'engineering'",
            "rating": 4.8,
            "success": True
        },
        {
            "query": "Show sales from last month",
            "sql": "SELECT * FROM sales WHERE sale_date >= DATE_SUB(CURDATE(), INTERVAL 1 MONTH)",
            "rating": 4.5,
            "success": True
        },
        {
            "query": "Count orders in retail division",
            "sql": "SELECT COUNT(*) FROM orders o JOIN departments d ON o.department_id = d.id WHERE d.department_name = 'retail'",
            "rating": 4.9,
            "success": True
        }
    ]
    
    for example in training_examples:
        query_id = learning_system.learn_from_query(
            example["query"], example["sql"], 
            example["success"], example["rating"]
        )
        print(f"✓ Learned from: '{example['query']}' (rating: {example['rating']}/5)")
    
    stats = learning_system.get_learning_stats()
    print(f"\n📊 Learned {stats['total_patterns']} patterns from {stats['total_queries']} queries")
    
    print("\n" + "=" * 55)
    print("🔍 STEP 2: Applying patterns to NEW queries...")
    print("-" * 30)
    
    new_queries = [
        "Find employees in marketing department",
        "Show revenue from this quarter", 
        "Count products in electronics division"
    ]
    
    for query in new_queries:
        print(f"\n🎯 NEW QUERY: '{query}'")
        
        # Find matching patterns
        matches = learning_system.find_matching_patterns(query, top_k=3)
        print(f"   Found {len(matches)} matching patterns:")
        
        for i, (pattern, similarity) in enumerate(matches[:2], 1):
            print(f"   {i}. {pattern.pattern_type.upper()}: {pattern.pattern_id}")
            print(f"      Similarity: {similarity:.3f}")
            print(f"      Success Rate: {pattern.success_count}/{pattern.success_count + pattern.failure_count}")
            print(f"      Avg Rating: {pattern.avg_rating:.1f}/5.0")
            
            if pattern.pattern_type == "structure" and pattern.template:
                # Show how template would be applied
                template_snippet = pattern.template.replace('\n', ' ').strip()[:60] + "..."
                print(f"      Template: {template_snippet}")
        
        # Get pattern suggestions
        suggestions = learning_system.get_pattern_suggestions(query)
        confidence = suggestions["confidence_score"]
        
        print(f"\n   💡 PATTERN APPLICATION:")
        print(f"      Base Confidence: 0.350 (simulated)")
        print(f"      Pattern Boost: +{confidence:.3f}")
        print(f"      Total Confidence: {0.350 + confidence:.3f}")
        
        improvement = (confidence / 0.350) * 100 if confidence > 0 else 0
        if improvement > 0:
            print(f"      📈 Improvement: +{improvement:.1f}%")
        
        # Show what the system "knows"
        if suggestions["intent_hints"]:
            intents = [hint["intents"] for hint in suggestions["intent_hints"][:1]]
            print(f"      🎯 Detected Intent: {intents[0]}")
        
        if suggestions["entity_mappings"]:
            entities = [(e["entity_type"], e["entity_value"]) for e in suggestions["entity_mappings"][:2]]
            print(f"      🏷️  Recognized Entities: {entities}")
    
    print("\n" + "=" * 55)
    print("💡 STEP 3: What happens behind the scenes...")
    print("-" * 30)
    
    example_query = "Find employees in sales department"
    print(f"Query: '{example_query}'")
    
    print("\n1️⃣  KEYWORD EXTRACTION:")
    keywords = learning_system.extract_keywords(example_query)
    print(f"   Keywords: {keywords}")
    
    print("\n2️⃣  PATTERN MATCHING:")
    matches = learning_system.find_matching_patterns(example_query, top_k=2)
    for pattern, similarity in matches:
        print(f"   - Pattern '{pattern.pattern_id}' matches {similarity:.3f}")
        print(f"     Keywords overlap: {set(keywords) & set(pattern.keywords)}")
    
    print("\n3️⃣  CONFIDENCE CALCULATION:")
    suggestions = learning_system.get_pattern_suggestions(example_query)
    print(f"   Pattern confidence: {suggestions['confidence_score']:.3f}")
    print(f"   Based on: similarity × rating × success_rate")
    
    print("\n4️⃣  TEMPLATE SELECTION:")
    if suggestions["structure_templates"]:
        template = suggestions["structure_templates"][0]
        print(f"   Best template confidence: {template['confidence']:.3f}")
        print(f"   SQL structure: {template['structure_elements']}")
    
    print("\n" + "=" * 55)
    print("🎉 KEY INSIGHTS:")
    print("✨ Patterns are NOT hardcoded rules")
    print("✨ They emerge from actual user interactions") 
    print("✨ System learns what SQL structures work best")
    print("✨ Confidence improves for familiar query types")
    print("✨ Templates guide SQL generation for better results")
    print("✨ Learning is continuous and adaptive")
    
    print("\n🚀 This is how the system gets 'smarter' over time!")

if __name__ == "__main__":
    demonstrate_pattern_usage()
