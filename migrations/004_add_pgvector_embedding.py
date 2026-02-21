"""
Migration 004: Enable pgvector extension and add embedding column.
Uses all-MiniLM-L6-v2 (384 dimensions) for SentenceTransformer embeddings.

Run: python migrations/004_add_pgvector_embedding.py
"""
import sys
sys.path.insert(0, '.')

from sqlalchemy import text
from core.database import engine


def migrate():
    print("=" * 50)
    print("Migration 004: pgvector + embedding column")
    print("=" * 50)

    with engine.connect() as conn:
        # Step 1: Enable pgvector extension
        print("\n1. Enabling pgvector extension...")
        try:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
            print("   pgvector extension enabled")
        except Exception as e:
            print(f"   Warning: {e}")
            print("   Note: pgvector must be installed on your PostgreSQL server")
            print("   Install: sudo apt install postgresql-16-pgvector (adjust version)")
            return False

        # Step 2: Check if embedding column exists
        print("\n2. Checking embedding column...")
        result = conn.execute(text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'properties' AND column_name = 'embedding'
        """))

        if result.fetchone():
            print("   embedding column already exists")
        else:
            print("   Adding embedding column (vector(384))...")
            conn.execute(text("""
                ALTER TABLE properties
                ADD COLUMN embedding vector(384)
            """))
            conn.commit()
            print("   embedding column added")

        # Step 3: Create IVFFlat index for fast similarity search
        print("\n3. Creating vector index...")
        try:
            # Check if index exists
            result = conn.execute(text("""
                SELECT indexname FROM pg_indexes
                WHERE tablename = 'properties' AND indexname = 'idx_properties_embedding'
            """))

            if result.fetchone():
                print("   idx_properties_embedding already exists")
            else:
                # Count rows to determine optimal list count
                result = conn.execute(text("SELECT COUNT(*) FROM properties"))
                row_count = result.scalar()

                # IVFFlat needs rows to build, use HNSW as fallback for empty tables
                if row_count > 0:
                    # lists = sqrt(row_count), min 10, max 1000
                    lists = max(10, min(1000, int(row_count ** 0.5)))
                    print(f"   Creating IVFFlat index (lists={lists}) for {row_count} rows...")
                    conn.execute(text(f"""
                        CREATE INDEX idx_properties_embedding
                        ON properties USING ivfflat (embedding vector_cosine_ops)
                        WITH (lists = {lists})
                    """))
                else:
                    print("   Creating HNSW index (no rows yet, IVFFlat needs data)...")
                    conn.execute(text("""
                        CREATE INDEX idx_properties_embedding
                        ON properties USING hnsw (embedding vector_cosine_ops)
                    """))
                conn.commit()
                print("   Vector index created")
        except Exception as e:
            print(f"   Index warning: {e}")
            print("   Index will be created after embeddings are generated")

        # Verification
        print("\n4. Verification...")
        result = conn.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'properties' AND column_name = 'embedding'
        """))
        row = result.fetchone()
        if row:
            print(f"   Column: {row[0]}, Type: {row[1]}")

        result = conn.execute(text("""
            SELECT * FROM pg_extension WHERE extname = 'vector'
        """))
        if result.fetchone():
            print("   pgvector extension: ACTIVE")

        print("\n" + "=" * 50)
        print("Migration completed successfully!")
        print("=" * 50)
        return True


def rollback():
    """Remove the embedding column (for testing)."""
    with engine.connect() as conn:
        conn.execute(text("DROP INDEX IF EXISTS idx_properties_embedding"))
        conn.execute(text("ALTER TABLE properties DROP COLUMN IF EXISTS embedding"))
        conn.commit()
        print("Rollback complete: embedding column removed")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == '--rollback':
        rollback()
    else:
        migrate()
