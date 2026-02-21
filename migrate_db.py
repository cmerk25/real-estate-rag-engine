"""
Database Migration Script
Adds new columns for update tracking:
- properties.last_checked_at
- properties.removed_at  
- Creates price_history table
"""

from core.database import engine, db_session
from sqlalchemy import text

def migrate():
    """Run migration to add new columns"""
    
    print("🔧 Running migration for update tracking...")
    
    with engine.connect() as conn:
        # Check if columns exist
        result = conn.execute(text("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'properties' 
            AND column_name IN ('last_checked_at', 'removed_at')
        """))
        existing_cols = [row[0] for row in result.fetchall()]
        
        # Add last_checked_at if not exists
        if 'last_checked_at' not in existing_cols:
            print("   Adding column: properties.last_checked_at")
            conn.execute(text("""
                ALTER TABLE properties 
                ADD COLUMN last_checked_at TIMESTAMP
            """))
            conn.commit()
        else:
            print("   Column 'last_checked_at' already exists")
        
        # Add removed_at if not exists
        if 'removed_at' not in existing_cols:
            print("   Adding column: properties.removed_at")
            conn.execute(text("""
                ALTER TABLE properties 
                ADD COLUMN removed_at TIMESTAMP
            """))
            conn.commit()
        else:
            print("   Column 'removed_at' already exists")
        
        # Check if price_history table exists
        result = conn.execute(text("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'price_history'
            )
        """))
        table_exists = result.scalar()
        
        if not table_exists:
            print("   Creating table: price_history")
            conn.execute(text("""
                CREATE TABLE price_history (
                    id SERIAL PRIMARY KEY,
                    property_id INTEGER NOT NULL REFERENCES properties(id),
                    old_price FLOAT,
                    new_price FLOAT,
                    old_currency VARCHAR(10),
                    new_currency VARCHAR(10),
                    change_percent FLOAT,
                    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.commit()
        else:
            print("   Table 'price_history' already exists")
    
    print("✅ Migration complete!")


if __name__ == "__main__":
    migrate()
