"""
Show exactly WHERE the memory is stored and WHAT'S in it
"""
import sqlite3
import json
import os
from datetime import datetime

def show_memory_storage():
    """Show where the AI's memory actually lives"""
    print("🧠 WHERE IS THE AI'S MEMORY STORED?")
    print("=" * 50)
    
    # Show all learning directories
    data_dir = "data"
    learning_dirs = [d for d in os.listdir(data_dir) if d.startswith('learning')]
    
    print("📂 MEMORY STORAGE LOCATIONS:")
    print("-" * 30)
    
    total_size = 0
    for learning_dir in learning_dirs:
        dir_path = os.path.join(data_dir, learning_dir)
        print(f"\n📁 {learning_dir}/")
        
        for file in os.listdir(dir_path):
            file_path = os.path.join(dir_path, file)
            size = os.path.getsize(file_path)
            total_size += size
            
            # Get file modification time
            mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
            
            print(f"   📄 {file}")
            print(f"      Size: {size:,} bytes")
            print(f"      Created: {mod_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"      Full Path: {os.path.abspath(file_path)}")
    
    print(f"\n💾 TOTAL MEMORY SIZE: {total_size:,} bytes")
    
    print("\n" + "=" * 50)
    print("🔍 WHAT'S ACTUALLY STORED IN THE MEMORY?")
    print("-" * 30)
    
    # Let's peek inside one of the databases
    db_path = "data/learning_storage_demo/patterns.db"
    if os.path.exists(db_path):
        print(f"\n🗄️  Looking inside: {db_path}")
        
        with sqlite3.connect(db_path) as conn:
            # Show patterns table structure
            print("\n📊 PATTERNS TABLE STRUCTURE:")
            cursor = conn.execute("PRAGMA table_info(patterns)")
            columns = cursor.fetchall()
            for col in columns:
                print(f"   - {col[1]} ({col[2]})")
            
            # Show actual data
            print("\n📋 SAMPLE MEMORY CONTENTS:")
            cursor = conn.execute("""
                SELECT pattern_id, pattern_type, keywords, success_count, 
                       failure_count, avg_rating, metadata
                FROM patterns 
                LIMIT 3
            """)
            patterns = cursor.fetchall()
            
            for i, pattern in enumerate(patterns, 1):
                print(f"\n{i}. MEMORY ENTRY:")
                print(f"   ID: {pattern[0]}")
                print(f"   Type: {pattern[1]}")
                print(f"   Keywords: {json.loads(pattern[2])}")
                print(f"   Success/Failure: {pattern[3]}/{pattern[4]}")
                print(f"   Average Rating: {pattern[5]}/5.0")
                if pattern[6]:
                    metadata = json.loads(pattern[6])
                    print(f"   What it learned: {metadata}")
            
            # Show query history
            print("\n📜 INTERACTION HISTORY:")
            cursor = conn.execute("""
                SELECT user_input, user_rating, timestamp
                FROM query_history 
                ORDER BY timestamp DESC
                LIMIT 2
            """)
            queries = cursor.fetchall()
            
            for i, query in enumerate(queries, 1):
                print(f"\n{i}. USER INTERACTION:")
                print(f"   Query: '{query[0]}'")
                print(f"   Rating: {query[1]}/5.0")
                print(f"   When: {query[2]}")
    
    print("\n" + "=" * 50)
    print("💡 MEMORY EXPLAINED IN SIMPLE TERMS:")
    print("-" * 30)
    
    print("🎯 The AI's 'memory' is stored in:")
    print("   ✅ REAL FILES on your computer")
    print("   ✅ SQLite databases (like mini Excel sheets)")
    print("   ✅ Each pattern = one 'memory' of what worked")
    print("   ✅ Each interaction = one 'experience' to learn from")
    
    print("\n🗂️  Think of it like:")
    print("   📚 A digital notebook with pages for:")
    print("      - What users typically want (Intent patterns)")
    print("      - What words mean (Entity patterns)") 
    print("      - What SQL structures work (Structure patterns)")
    print("      - History of all conversations")
    
    print("\n💾 Physical Storage:")
    print("   📁 Location: D:\\Projects\\SqlGenerator\\data\\learning_*/")
    print("   📄 File Type: patterns.db (SQLite database)")
    print("   🔒 Persistent: Survives computer restarts")
    print("   📈 Growing: Gets bigger with each use")
    
    print("\n🔄 Memory Process:")
    print("   1️⃣  You use the system")
    print("   2️⃣  System saves what worked → patterns.db")
    print("   3️⃣  Next time: System reads patterns.db")
    print("   4️⃣  Applies learned patterns to new queries")
    print("   5️⃣  Gets better results!")
    
    print("\n" + "=" * 50)
    print("🎉 BOTTOM LINE:")
    print("The AI's memory is NOT in the cloud or magic.")
    print("It's in REAL DATABASE FILES on YOUR computer!")
    print("You can even open them with database tools to see inside!")

if __name__ == "__main__":
    show_memory_storage()
