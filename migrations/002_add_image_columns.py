"""
Migration: Add image pipeline columns
"""
import os
from sqlalchemy import create_engine, text

# Get DATABASE_URL directly from environment
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/realestate")

def run_migration():
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        # Add thumbnail_url column
        conn.execute(text("""
            ALTER TABLE properties 
            ADD COLUMN IF NOT EXISTS thumbnail_url TEXT;
        """))
        
        # Add local_thumbnail column (path after download)
        conn.execute(text("""
            ALTER TABLE properties 
            ADD COLUMN IF NOT EXISTS local_thumbnail TEXT;
        """))
        
        # Add images_downloaded flag
        conn.execute(text("""
            ALTER TABLE properties 
            ADD COLUMN IF NOT EXISTS images_downloaded BOOLEAN DEFAULT FALSE;
        """))
        
        conn.commit()
        print("✅ Migration complete: Added thumbnail_url, local_thumbnail, images_downloaded columns")

if __name__ == "__main__":
    run_migration()
