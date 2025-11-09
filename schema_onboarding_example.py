#!/usr/bin/env python3
"""
Example: How to onboard a new database schema and use it for SQL generation
"""

import sys
from pathlib import Path

# Add the sql_generator directory to the path
sys.path.insert(0, str(Path(__file__).parent / 'sql_generator'))

from sql_generator.mdl import SchemaManager, MDLProcessor

def main():
    """Demonstrate schema onboarding and usage"""

    print("🚀 SQL Generator - Schema Onboarding Example\n")

    # Initialize schema manager
    schema_manager = SchemaManager()

    # Example 1: Onboard AdventureWorks schema
    print("📁 Onboarding AdventureWorks schema...")

    # Assume we have a source directory with the schema files
    source_dir = "path/to/adventureworks/schema/files"  # Replace with actual path

    try:
        # Onboard the schema
        schema_dir = schema_manager.onboard_schema(
            schema_name="adventureworks",
            source_dir=source_dir,
            mdl_file="mdl.json",
            historical_queries_file="historical_queries.json"
        )
        print(f"✅ Schema onboarded to: {schema_dir}")

        # Create processor for the schema
        processor = MDLProcessor(schema_dir)

        # Process the schema (MDL + historical queries)
        print("\n⚙️  Processing schema...")
        result = processor.process_schema()
        print(f"📊 Processing result: {result}")

        # Test search functionality
        print("\n🔍 Testing search...")
        results = processor.search("sales order")
        print(f"Found {len(results.get('tables', []))} table results")

        # Test historical queries
        hist_results = processor.search_historical_queries("books")
        print(f"Found {len(hist_results)} historical query results")

    except Exception as e:
        print(f"❌ Error: {e}")
        print("\n💡 For this example to work, you need:")
        print("   1. A directory with mdl.json and historical_queries.json files")
        print("   2. Update the source_dir path above")

    # Example 2: List available schemas
    print(f"\n📋 Available schemas: {schema_manager.list_schemas()}")

    # Example 3: Get schema information
    try:
        files = schema_manager.get_schema_files("adventureworks")
        print(f"\n📁 AdventureWorks schema files: {list(files.keys())}")
    except:
        print("\n⚠️  AdventureWorks schema not available")

if __name__ == "__main__":
    main()