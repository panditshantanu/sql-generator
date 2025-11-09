"""
Project Setup CLI - Initialize new database projects with embeddings
Usage: python setup_project.py <source_dir> <project_name>

Source directory should contain:
- mdl.json (required)
- historical_queries.json (optional)
- sql_pairs.json (optional)
"""

import sys
import json
import shutil
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from sql_generator.mdl import SchemaManager
from sql_generator.pipelines.indexing.instructions import InstructionsIndexer


class ProjectSetup:
    """Handles complete project setup with embeddings"""
    
    def __init__(self, source_dir: str, project_name: str):
        self.source_dir = Path(source_dir)
        self.project_name = project_name
        self.target_dir = Path("data") / project_name
        self.chunks_dir = self.target_dir / "chunks"
        
        # Validate source directory
        if not self.source_dir.exists():
            raise ValueError(f"Source directory does not exist: {source_dir}")
        
        mdl_file = self.source_dir / "mdl.json"
        if not mdl_file.exists():
            raise ValueError(f"mdl.json not found in {source_dir}")
    
    def setup(self):
        """Run complete setup process"""
        print("=" * 70)
        print(f"🚀 PROJECT SETUP: {self.project_name}")
        print("=" * 70)
        
        # Step 1: Create directory structure
        print("\n📁 Step 1: Creating directory structure...")
        self._create_directories()
        
        # Step 2: Copy source files
        print("\n📄 Step 2: Copying source files...")
        self._copy_source_files()
        
        # Step 3: Index MDL schema
        print("\n🗄️  Step 3: Indexing MDL schema (tables, columns, relationships)...")
        schema_stats = self._index_schema()
        
        # Step 4: Index historical queries (if available)
        print("\n📝 Step 4: Indexing historical queries...")
        history_stats = self._index_historical_queries()
        
        # Step 5: Index SQL pairs (if available)
        print("\n💡 Step 5: Indexing SQL pairs...")
        sql_pairs_stats = self._index_sql_pairs()
        
        # Step 6: Index default instructions
        print("\n📋 Step 6: Indexing default SQL instructions...")
        instructions_stats = self._index_instructions()
        
        # Summary
        print("\n" + "=" * 70)
        print("✅ PROJECT SETUP COMPLETE!")
        print("=" * 70)
        print(f"\n📊 Summary:")
        print(f"   Project Name: {self.project_name}")
        print(f"   Data Directory: {self.target_dir}")
        print(f"   Chunks Directory: {self.chunks_dir}")
        print(f"\n📈 Indexed Content:")
        print(f"   Schema Chunks: {schema_stats.get('total_chunks', 0)}")
        print(f"     - Tables: {schema_stats.get('tables', 0)}")
        print(f"     - Columns: {schema_stats.get('columns', 0)}")
        print(f"     - Relationships: {schema_stats.get('relationships', 0)}")
        print(f"   Historical Queries: {history_stats}")
        print(f"   SQL Pairs: {sql_pairs_stats}")
        print(f"   Instructions: {instructions_stats}")
        print(f"\n🎉 Ready to use! Project ID: '{self.project_name}'")
        print(f"\n💡 Example usage:")
        print(f'   from sql_generator.pipelines.orchestration import AskPipeline')
        print(f'   pipeline = AskPipeline()')
        print(f'   result = await pipeline.run(')
        print(f'       query="Your question here",')
        print(f'       project_id="{self.project_name}"')
        print(f'   )')
        
    def _create_directories(self):
        """Create target directory structure"""
        self.target_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_dir.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ Created {self.target_dir}")
        print(f"   ✅ Created {self.chunks_dir}")
    
    def _copy_source_files(self):
        """Copy source files to target directory"""
        files_copied = []
        
        # Copy MDL (required)
        mdl_source = self.source_dir / "mdl.json"
        mdl_target = self.target_dir / "mdl.json"
        shutil.copy2(mdl_source, mdl_target)
        files_copied.append("mdl.json")
        
        # Copy historical queries (optional)
        hist_source = self.source_dir / "historical_queries.json"
        if hist_source.exists():
            hist_target = self.target_dir / "historical_queries.json"
            shutil.copy2(hist_source, hist_target)
            files_copied.append("historical_queries.json")
        
        # Copy SQL pairs (optional)
        pairs_source = self.source_dir / "sql_pairs.json"
        if pairs_source.exists():
            pairs_target = self.target_dir / "sql_pairs.json"
            shutil.copy2(pairs_source, pairs_target)
            files_copied.append("sql_pairs.json")
        
        for filename in files_copied:
            print(f"   ✅ Copied {filename}")
        
        return files_copied
    
    def _index_schema(self) -> Dict[str, int]:
        """Index MDL schema with embeddings"""
        try:
            mdl_file = self.target_dir / "mdl.json"
            
            # Load MDL
            with open(mdl_file, 'r', encoding='utf-8') as f:
                mdl_data = json.load(f)
            
            # Initialize MDL processor and index
            from sql_generator.mdl import MDLProcessor
            
            processor = MDLProcessor(str(self.target_dir))
            processor.process_mdl_file(str(mdl_file))
            
            # Get statistics
            stats = {
                'total_chunks': processor.store.count(),
                'tables': len(mdl_data.get('models', [])),
                'columns': sum(len(model.get('columns', [])) for model in mdl_data.get('models', [])),
                'relationships': len(mdl_data.get('relationships', []))
            }
            
            print(f"   ✅ Indexed {stats['tables']} tables")
            print(f"   ✅ Indexed {stats['columns']} columns")
            print(f"   ✅ Indexed {stats['relationships']} relationships")
            print(f"   ✅ Total chunks: {stats['total_chunks']}")
            
            return stats
            
        except Exception as e:
            print(f"   ❌ Failed to index schema: {e}")
            raise
    
    def _index_historical_queries(self) -> int:
        """Index historical queries if available"""
        try:
            hist_file = self.target_dir / "historical_queries.json"
            
            if not hist_file.exists():
                print(f"   ⚠️  No historical_queries.json found, skipping")
                return 0
            
            # Load historical queries
            with open(hist_file, 'r', encoding='utf-8') as f:
                queries = json.load(f)
            
            if not queries:
                print(f"   ⚠️  historical_queries.json is empty")
                return 0
            
            # Index using MDL processor
            from sql_generator.mdl import MDLProcessor
            
            processor = MDLProcessor(str(self.target_dir))
            processor.historical_indexer.index_queries()
            
            count = len(queries)
            print(f"   ✅ Indexed {count} historical queries")
            return count
            
        except Exception as e:
            print(f"   ⚠️  Failed to index historical queries: {e}")
            return 0
    
    def _index_sql_pairs(self) -> int:
        """Index SQL pairs if available"""
        try:
            pairs_file = self.target_dir / "sql_pairs.json"
            
            if not pairs_file.exists():
                print(f"   ⚠️  No sql_pairs.json found, skipping")
                return 0
            
            # Load SQL pairs
            with open(pairs_file, 'r', encoding='utf-8') as f:
                pairs = json.load(f)
            
            if not pairs:
                print(f"   ⚠️  sql_pairs.json is empty")
                return 0
            
            # Index using MDL processor
            from sql_generator.mdl import MDLProcessor
            
            processor = MDLProcessor(str(self.target_dir))
            processor.sql_pairs_indexer.index_pairs(project_id=self.project_name)
            
            count = len(pairs)
            print(f"   ✅ Indexed {count} SQL pairs")
            return count
            
        except Exception as e:
            print(f"   ⚠️  Failed to index SQL pairs: {e}")
            return 0
    
    def _index_instructions(self) -> int:
        """Index default SQL instructions"""
        try:
            indexer = InstructionsIndexer(str(self.chunks_dir))
            count = indexer.index_default_instructions(
                scope="sql",
                project_id=self.project_name
            )
            
            print(f"   ✅ Indexed {count} default SQL instructions")
            return count
            
        except Exception as e:
            print(f"   ⚠️  Failed to index instructions: {e}")
            return 0


def main():
    """Main CLI entry point"""
    print("\n" + "=" * 70)
    print("🔧 PROJECT SETUP TOOL")
    print("=" * 70)
    
    # Parse arguments
    if len(sys.argv) < 3:
        print("\n❌ Error: Missing required arguments")
        print("\n📖 Usage:")
        print("   python setup_project.py <source_dir> <project_name>")
        print("\n📝 Arguments:")
        print("   source_dir   - Directory containing mdl.json (and optionally")
        print("                  historical_queries.json, sql_pairs.json)")
        print("   project_name - Name for this project (used as data subdirectory)")
        print("\n💡 Example:")
        print("   python setup_project.py ./my_schema adventureworks")
        print("\n📂 Source directory should contain:")
        print("   - mdl.json (required)")
        print("   - historical_queries.json (optional)")
        print("   - sql_pairs.json (optional)")
        print()
        sys.exit(1)
    
    source_dir = sys.argv[1]
    project_name = sys.argv[2]
    
    # Validate project name
    if not project_name.replace('_', '').replace('-', '').isalnum():
        print(f"\n❌ Error: Project name must be alphanumeric (with _ or -)")
        sys.exit(1)
    
    # Check if project already exists
    target_dir = Path("data") / project_name
    if target_dir.exists():
        print(f"\n⚠️  Warning: Project '{project_name}' already exists at {target_dir}")
        response = input("   Delete existing project and start fresh? (yes/no): ").strip().lower()
        
        if response == 'yes':
            print(f"   🗑️  Deleting existing project...")
            shutil.rmtree(target_dir)
            print(f"   ✅ Deleted {target_dir}")
        else:
            print("   ❌ Setup cancelled")
            sys.exit(0)
    
    try:
        # Run setup
        setup = ProjectSetup(source_dir, project_name)
        setup.setup()
        
    except Exception as e:
        print(f"\n❌ Setup failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
