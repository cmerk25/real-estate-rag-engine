"""
Migration: Add pipeline status columns to properties table
Run: python migrations/001_add_pipeline_status.py
"""

import sys
sys.path.insert(0, '.')

from sqlalchemy import text
from core.database import engine, db_session


MIGRATION_SQL = """
-- Create enum type if not exists
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'datastatus') THEN
        CREATE TYPE datastatus AS ENUM ('raw', 'cleaning', 'ready', 'error');
    END IF;
END$$;

-- Add new columns to properties table
ALTER TABLE properties 
    ADD COLUMN IF NOT EXISTS data_status datastatus DEFAULT 'raw',
    ADD COLUMN IF NOT EXISTS ai_enrichment_json TEXT,
    ADD COLUMN IF NOT EXISTS last_cleaned_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS cleaning_error TEXT;

-- Set all existing properties to 'raw' status
UPDATE properties SET data_status = 'raw' WHERE data_status IS NULL;

-- Create index for efficient filtering by status
CREATE INDEX IF NOT EXISTS idx_properties_data_status ON properties(data_status);
"""


def run_migration():
    print("🔄 Running migration: 001_add_pipeline_status")
    print("=" * 60)
    
    try:
        with engine.connect() as conn:
            # Execute migration
            conn.execute(text(MIGRATION_SQL))
            conn.commit()
        
        # Verify columns exist
        with db_session() as session:
            result = session.execute(text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'properties' 
                AND column_name IN ('data_status', 'ai_enrichment_json', 'last_cleaned_at', 'cleaning_error')
            """))
            columns = result.fetchall()
            
            print("\n✅ Migration successful! New columns:")
            for col_name, col_type in columns:
                print(f"   - {col_name}: {col_type}")
            
            # Count properties by status
            result = session.execute(text("""
                SELECT data_status, COUNT(*) as count 
                FROM properties 
                GROUP BY data_status
            """))
            counts = result.fetchall()
            
            print("\n📊 Properties by status:")
            for status, count in counts:
                print(f"   - {status}: {count}")
        
        print("\n" + "=" * 60)
        print("✅ Migration complete!")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        raise


if __name__ == "__main__":
    run_migration()
