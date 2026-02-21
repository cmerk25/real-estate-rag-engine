"""
Migration 005: Add features_extracted JSONB column for AI metadata enrichment.

This column will store structured metadata extracted by LLM from descriptions:
- has_pool (bool)
- is_investment_ready (bool)
- view_type (ocean, city, mountain, none)
- security_level (gated, doorman, cameras, basic, none)
- noise_level (quiet, moderate, busy)
- lifestyle_tags (family, luxury, minimalist, etc.)

Run: python migrations/005_add_features_extracted.py
"""
import sys
sys.path.insert(0, '.')

from sqlalchemy import text
from core.database import engine


def migrate():
    print("=" * 50)
    print("Migration 005: features_extracted JSONB column")
    print("=" * 50)

    with engine.connect() as conn:
        # Check if column exists
        print("\n1. Checking features_extracted column...")
        result = conn.execute(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'properties' AND column_name = 'features_extracted'
        """))

        if result.fetchone():
            print("   features_extracted column already exists")
        else:
            print("   Adding features_extracted column (JSONB)...")
            conn.execute(text("""
                ALTER TABLE properties
                ADD COLUMN features_extracted JSONB
            """))
            conn.commit()
            print("   features_extracted column added")

        # Create GIN index for fast JSONB queries
        print("\n2. Creating GIN index for JSONB queries...")
        try:
            result = conn.execute(text("""
                SELECT indexname FROM pg_indexes
                WHERE tablename = 'properties' AND indexname = 'idx_properties_features_extracted'
            """))

            if result.fetchone():
                print("   idx_properties_features_extracted already exists")
            else:
                conn.execute(text("""
                    CREATE INDEX idx_properties_features_extracted
                    ON properties USING GIN (features_extracted)
                """))
                conn.commit()
                print("   GIN index created")
        except Exception as e:
            print(f"   Index warning: {e}")

        # Verification
        print("\n3. Verification...")
        result = conn.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'properties' AND column_name = 'features_extracted'
        """))
        row = result.fetchone()
        if row:
            print(f"   Column: {row[0]}, Type: {row[1]}")

        # Show sample query patterns
        print("\n4. Example JSONB query patterns:")
        print("   -- Find properties with pool:")
        print("   SELECT * FROM properties WHERE features_extracted->>'has_pool' = 'true'")
        print("")
        print("   -- Find investment properties:")
        print("   SELECT * FROM properties WHERE features_extracted->>'is_investment_ready' = 'true'")
        print("")
        print("   -- Find ocean view properties:")
        print("   SELECT * FROM properties WHERE features_extracted->>'view_type' = 'ocean'")

        print("\n" + "=" * 50)
        print("Migration completed successfully!")
        print("=" * 50)
        return True


def rollback():
    """Remove the features_extracted column (for testing)."""
    with engine.connect() as conn:
        conn.execute(text("DROP INDEX IF EXISTS idx_properties_features_extracted"))
        conn.execute(text("ALTER TABLE properties DROP COLUMN IF EXISTS features_extracted"))
        conn.commit()
        print("Rollback complete: features_extracted column removed")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == '--rollback':
        rollback()
    else:
        migrate()
