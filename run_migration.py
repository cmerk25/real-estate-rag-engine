"""
Run database migration to add amenities and additional_info columns
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def run_migration():
    engine = create_engine(DATABASE_URL)

    with open('migrations/add_amenities_text_column.sql', 'r', encoding='utf-8') as f:
        sql = f.read()

    with engine.connect() as conn:
        # Split by semicolons and execute each statement
        statements = [s.strip() for s in sql.split(';') if s.strip() and not s.strip().startswith('--')]

        for statement in statements:
            if statement:
                print(f"Executing: {statement[:80]}...")
                conn.execute(text(statement))
                conn.commit()
                print("[OK] Success")

    print("\n[SUCCESS] Migration completed successfully!")
    print("Added columns:")
    print("  - amenities (TEXT)")
    print("  - additional_info (TEXT)")

if __name__ == "__main__":
    run_migration()
