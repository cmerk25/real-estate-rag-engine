#!/usr/bin/env python3
"""Check PostgreSQL version and pgvector availability"""

from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

# Database connection
db_url = f"postgresql+pg8000://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
engine = create_engine(db_url)

print("=" * 60)
print("PostgreSQL Configuration Check")
print("=" * 60)

with engine.connect() as conn:
    # Get PostgreSQL version
    result = conn.execute(text("SELECT version()"))
    version = result.scalar()
    print(f"\nPostgreSQL Version:\n{version}\n")

    # Check if pgvector is available
    try:
        result = conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
        print("[SUCCESS] pgvector extension is available and enabled!")

        # Check pgvector version
        result = conn.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        pgv_version = result.scalar()
        if pgv_version:
            print(f"pgvector version: {pgv_version}")
    except Exception as e:
        print(f"[ERROR] pgvector not available: {e}")
        print("\nTroubleshooting:")
        print("1. Check PGROOT was set to correct PostgreSQL version")
        print("2. Verify files were copied to correct installation directory")
        print("3. Restart PostgreSQL service")

print("=" * 60)
