"""
Add amenities and additional_info columns directly
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def add_columns():
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        print("Adding amenities column...")
        try:
            conn.execute(text("ALTER TABLE properties ADD COLUMN amenities TEXT"))
            conn.commit()
            print("[OK] amenities column added")
        except Exception as e:
            print(f"[ERROR] amenities: {e}")
            conn.rollback()

        print("\nAdding additional_info column...")
        try:
            conn.execute(text("ALTER TABLE properties ADD COLUMN additional_info TEXT"))
            conn.commit()
            print("[OK] additional_info column added")
        except Exception as e:
            print(f"[ERROR] additional_info: {e}")
            conn.rollback()

    print("\n[DONE] Migration complete")

if __name__ == "__main__":
    add_columns()
