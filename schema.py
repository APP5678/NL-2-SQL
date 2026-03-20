from sqlalchemy import create_engine, inspect, event
from memory import memory
from config import config
from logger import logger

def load_schema():
    """
    Load database schema with caching.
    NOTE: We keep the EXACT casing from the DB (lowercase) to avoid 
    'Relation does not exist' errors in PostgreSQL.
    """
    # 1. Check Memory/Cache first
    cached_data = memory.get_schema()
    if cached_data is not None:
        return cached_data

    target_schema = config.DB_SCHEMA  # '1WAVDY30JV'
    logger.info(f"[SCHEMA] Loading metadata for '{target_schema}'...")

    try:
        engine = create_engine(config.get_db_url())

        # Force UTF-8 encoding on every connection psycopg2 opens
        @event.listens_for(engine, "connect")
        def set_encoding(dbapi_connection, connection_record):
            dbapi_connection.set_client_encoding("UTF8")

        inspector = inspect(engine)

        schema_dict = {}
        foreign_keys = []

        # Get all table names in the specific schema
        # In your DB, these are lowercase (e.g., 'zvsdinvdetail')
        tables = inspector.get_table_names(schema=target_schema)
        
        if not tables:
            logger.warning(f"[SCHEMA] No tables found in schema {target_schema}!")
            return {}, []

        for table_name in tables:
            # Get columns for this table
            cols = inspector.get_columns(table_name, schema=target_schema)
            # Store column names exactly as they appear (lowercase)
            schema_dict[table_name] = [c["name"] for c in cols]

            # Get Foreign Keys to help the Planner/Coder with Join Paths
            try:
                fks = inspector.get_foreign_keys(table_name, schema=target_schema)
                for fk in fks:
                    relationship = {
                        "from_table": table_name,
                        "to_table": fk["referred_table"],
                        "on": f'"{target_schema}"."{table_name}"."{fk["constrained_columns"][0]}" = '
                              f'"{target_schema}"."{fk["referred_table"]}"."{fk["referred_columns"][0]}"'
                    }
                    foreign_keys.append(relationship)
            except Exception as fk_err:
                # Some SAP views don't support FK inspection; we skip and log
                logger.debug(f"[SCHEMA] Could not inspect FKs for {table_name}: {fk_err}")

        # 2. Save to Cache
        memory.set_schema(schema_dict, foreign_keys)
        
        logger.info(f"[SCHEMA] Successfully mapped {len(schema_dict)} tables.")
        return schema_dict, foreign_keys

    except Exception as e:
        logger.error(f"[SCHEMA] Critical error loading metadata: {e}")
        return {}, []