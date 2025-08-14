#!/usr/bin/env python3
"""
Simple Console UI for Free SQL Generator
A user-friendly interface for natural language to SQL conversion
"""

import os
import sys
from pathlib import Path
from datetime import datetime
import json

# Add the current directory to Python path
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

try:
    from sql_generator.core.generator import SQLGenerator
    from sql_generator.utils.config_manager import get_config
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Please ensure you're in the sql-generator directory and dependencies are installed")
    sys.exit(1)


class ConsoleUI:
    def __init__(self):
        """Initialize the console UI"""
        self.generator = None
        self.config = None
        self.current_schema = "tables_schema.json"
        self.schemas = self.discover_schemas()
        
    def discover_schemas(self):
        """Find available schema files"""
        schema_dir = Path("data/schemas")
        if schema_dir.exists():
            schemas = list(schema_dir.glob("*.json"))
            return [s.name for s in schemas]
        return []
    
    def clear_screen(self):
        """Clear the console screen"""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self):
        """Print the application header"""
        print("=" * 70)
        print("🚀 FREE SQL GENERATOR - Natural Language to SQL")
        print("=" * 70)
        print("💡 Powered by Local LLM (CodeLlama) - No API Costs!")
        print(f"📊 Current Schema: {self.current_schema}")
        print(f"⏰ Session: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("-" * 70)
    
    def print_menu(self):
        """Print the main menu"""
        print("\n📋 Available Commands:")
        print("  1. query     - Generate SQL from natural language")
        print("  2. analyze   - Generate SQL with detailed analysis")
        print("  3. schema    - Switch database schema")
        print("  4. examples  - Show example queries")
        print("  5. status    - Check system status")
        print("  6. help      - Show this menu")
        print("  7. clear     - Clear screen")
        print("  8. exit      - Exit application")
        print("-" * 70)
    
    def initialize_generator(self):
        """Initialize the SQL generator"""
        try:
            schema_path = f"data/schemas/{self.current_schema}"
            if not Path(schema_path).exists():
                print(f"❌ Schema file not found: {schema_path}")
                return False
            
            print("🔄 Initializing SQL Generator...")
            self.generator = SQLGenerator(schema_path=schema_path)
            self.config = get_config()
            print("✅ SQL Generator initialized successfully!")
            return True
        except Exception as e:
            print(f"❌ Failed to initialize generator: {e}")
            return False
    
    def generate_sql(self, query, analyze=False):
        """Generate SQL for a query"""
        if not self.generator:
            if not self.initialize_generator():
                return
        
        try:
            print(f"\n🔍 Processing: '{query}'")
            print("⏳ Generating SQL...")
            
            result = self.generator.generate_sql(query)
            
            print("\n" + "="*50)
            print("📝 GENERATED SQL:")
            print("-"*50)
            print(result.sql_query)
            print("-"*50)
            
            if analyze:
                print(f"🎯 Confidence: {result.confidence:.1f}%")
                if hasattr(result, 'tables_used') and result.tables_used:
                    print(f"📊 Tables Used: {', '.join(result.tables_used)}")
                if hasattr(result, 'analysis') and result.analysis:
                    print(f"🔍 Analysis: {result.analysis}")
            
            print("="*50)
            
        except Exception as e:
            print(f"❌ Error generating SQL: {e}")
            print("💡 Try: 'status' to check system health")
    
    def switch_schema(self):
        """Switch to a different database schema"""
        if not self.schemas:
            print("❌ No schema files found in data/schemas/")
            return
        
        print("\n📂 Available Schemas:")
        for i, schema in enumerate(self.schemas, 1):
            marker = "👉" if schema == self.current_schema else "  "
            print(f"{marker} {i}. {schema}")
        
        try:
            choice = input("\nEnter schema number (or press Enter to cancel): ").strip()
            if not choice:
                return
            
            idx = int(choice) - 1
            if 0 <= idx < len(self.schemas):
                self.current_schema = self.schemas[idx]
                self.generator = None  # Reset generator to reload schema
                print(f"✅ Switched to schema: {self.current_schema}")
            else:
                print("❌ Invalid choice")
        except ValueError:
            print("❌ Invalid input")
    
    def show_examples(self):
        """Show example queries"""
        examples = {
            "Retail/E-commerce": [
                "show me all customers",
                "customers who ordered iphones", 
                "total sales by product",
                "top 10 customers by loyalty points"
            ],
            "DVD Rental (Sakila)": [
                "customers who spent more than 50 dollars",
                "top 10 most rented movies",
                "actors in action movies",
                "revenue by movie category"
            ]
        }
        
        print("\n🎬 Example Queries:")
        for category, queries in examples.items():
            print(f"\n📋 {category}:")
            for i, query in enumerate(queries, 1):
                print(f"   {i}. {query}")
    
    def check_status(self):
        """Check system status"""
        print("\n🔍 System Status Check:")
        
        # Check schema file
        schema_path = f"data/schemas/{self.current_schema}"
        schema_exists = Path(schema_path).exists()
        print(f"📄 Schema File: {'✅' if schema_exists else '❌'} {schema_path}")
        
        # Check config
        try:
            config = get_config()
            print(f"⚙️  Configuration: ✅ Loaded")
        except Exception as e:
            print(f"⚙️  Configuration: ❌ {e}")
            return
        
        # Check ChromaDB
        try:
            from sql_generator.schema.schema_searcher import SchemaSearcher
            searcher = SchemaSearcher()
            results = searcher.search_tables("test", n_results=1)
            print(f"💾 ChromaDB: ✅ {len(results)} tables indexed")
        except Exception as e:
            print(f"💾 ChromaDB: ❌ {e}")
        
        # Check Ollama connection
        try:
            import requests
            response = requests.get("http://localhost:11434/api/version", timeout=5)
            if response.status_code == 200:
                print("🤖 Ollama: ✅ Running")
            else:
                print("🤖 Ollama: ❌ Not responding")
        except Exception:
            print("🤖 Ollama: ❌ Not accessible (is it running?)")
        
        print("\n💡 If issues found, try:")
        print("   - Start Ollama: 'ollama serve'")
        print("   - Reinstall embeddings: 'python run_sql_generator.py --setup'")
    
    def run(self):
        """Main application loop"""
        self.clear_screen()
        self.print_header()
        
        if not self.initialize_generator():
            print("❌ Failed to start. Please check your setup.")
            return
        
        self.print_menu()
        
        while True:
            try:
                user_input = input("\n💬 Enter command or query: ").strip()
                
                if not user_input:
                    continue
                
                # Handle commands
                if user_input.lower() in ['exit', 'quit', 'q']:
                    print("👋 Thanks for using Free SQL Generator!")
                    break
                
                elif user_input.lower() in ['help', 'h', 'menu']:
                    self.print_menu()
                
                elif user_input.lower() == 'clear':
                    self.clear_screen()
                    self.print_header()
                    self.print_menu()
                
                elif user_input.lower() == 'schema':
                    self.switch_schema()
                
                elif user_input.lower() == 'examples':
                    self.show_examples()
                
                elif user_input.lower() == 'status':
                    self.check_status()
                
                elif user_input.lower().startswith('analyze '):
                    query = user_input[8:].strip()
                    if query:
                        self.generate_sql(query, analyze=True)
                    else:
                        print("❌ Please provide a query after 'analyze'")
                
                elif user_input.lower() == 'analyze':
                    query = input("🔍 Enter query to analyze: ").strip()
                    if query:
                        self.generate_sql(query, analyze=True)
                
                elif user_input.lower() == 'query':
                    query = input("💭 Enter your query: ").strip()
                    if query:
                        self.generate_sql(query)
                
                else:
                    # Treat as a direct query
                    self.generate_sql(user_input)
            
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                break
            except EOFError:
                print("\n\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"❌ Unexpected error: {e}")
                print("💡 Type 'help' for available commands")


def main():
    """Main entry point"""
    console = ConsoleUI()
    console.run()


if __name__ == "__main__":
    main()
