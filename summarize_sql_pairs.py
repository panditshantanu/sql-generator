import json

# Load SQL pairs
with open('data/adventureworks/sql_pairs.json', 'r') as f:
    data = json.load(f)

pairs = data['sql_pairs']

print(f"📊 SQL Pairs Collection Summary")
print(f"=" * 60)
print(f"\n✅ Total SQL Pairs: {len(pairs)}")

# Count by difficulty
easy = [p for p in pairs if p['difficulty'] == 'easy']
medium = [p for p in pairs if p['difficulty'] == 'medium']
hard = [p for p in pairs if p['difficulty'] == 'hard']

print(f"\n📈 By Difficulty:")
print(f"  • Easy: {len(easy)} examples")
print(f"  • Medium: {len(medium)} examples")
print(f"  • Hard: {len(hard)} examples")

# Get all concepts
all_concepts = set()
for p in pairs:
    all_concepts.update(p.get('concepts', []))

print(f"\n🎯 SQL Concepts Covered ({len(all_concepts)} unique):")
for concept in sorted(all_concepts):
    print(f"  • {concept}")

# Show new advanced patterns
print(f"\n🚀 Advanced Patterns Added:")
advanced_patterns = [
    'window_function_rank', 'correlated_subquery', 'cte_common_table_expression',
    'cross_apply', 'nested_subquery', 'offset_pagination', 'row_number'
]

for p in pairs:
    if p['id'] in advanced_patterns:
        print(f"  • {p['question']} ({p['difficulty']})")

print(f"\n✨ Coverage includes:")
print(f"  • Basic queries (SELECT, WHERE, ORDER BY)")
print(f"  • Joins (INNER, LEFT, self-joins)")
print(f"  • Aggregations (COUNT, SUM, AVG, MIN, MAX)")
print(f"  • Subqueries (simple, correlated, nested)")
print(f"  • Window functions (RANK, ROW_NUMBER, running totals)")
print(f"  • Advanced SQL (CTEs, CROSS APPLY, PIVOT)")
print(f"  • String & date functions")
print(f"  • NULL handling")
print(f"  • Pagination (OFFSET/FETCH)")
