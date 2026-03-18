"""
Verify that amenities and additional_info columns exist
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def verify_columns():
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Query to get all columns from properties table
        result = conn.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'properties'
            ORDER BY ordinal_position
        """))

        columns = result.fetchall()

        print("Columns in properties table:")
        print("-" * 50)

        has_amenities = False
        has_additional_info = False

        for col_name, col_type in columns:
            print(f"{col_name:30} {col_type}")
            if col_name == 'amenities':
                has_amenities = True
            if col_name == 'additional_info':
                has_additional_info = True

        print("-" * 50)
        print(f"\namenities column exists: {has_amenities}")
        print(f"additional_info column exists: {has_additional_info}")

        if not has_amenities or not has_additional_info:
            print("\n[ERROR] Missing columns detected!")
            return False
        else:
            print("\n[SUCCESS] All required columns exist!")
            return True

if __name__ == "__main__":
    verify_columns()
