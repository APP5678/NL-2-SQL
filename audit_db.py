from sqlalchemy import create_engine, inspect
from config import config

def audit():
    engine = create_engine(config.get_db_url())
    inspector = inspect(engine)
    target = config.DB_SCHEMA # '1WAVDY30JV'

    print(f"--- Auditing Schema: {target} ---")
    
    tables = inspector.get_table_names(schema=target)
    if not tables:
        print(f"❌ No tables found in schema '{target}'. Check permissions or spelling.")
        return

    for table in tables:
        print(f"\nTable: {table}")
        cols = inspector.get_columns(table, schema=target)
        col_names = [c['name'] for c in cols]
        print(f"  Columns: {col_names}")
        
        fks = inspector.get_foreign_keys(table, schema=target)
        if fks:
            print(f"  🔗 Joins: {fks}")

if __name__ == "__main__":
    audit()