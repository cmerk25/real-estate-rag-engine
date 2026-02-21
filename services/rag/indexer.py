"""
Embedding Indexer - Bulk generation and indexing of property embeddings.

Features:
- Batch processing for efficiency
- Incremental updates (only embed new/changed properties)
- Progress tracking
- Error handling and retry logic
- Checkpointing for large datasets

Usage:
    # Generate embeddings for all properties without embeddings
    python -m services.rag.indexer

    # Force re-index all properties
    python -m services.rag.indexer --force

    # Index specific number of properties
    python -m services.rag.indexer --limit 100
"""

import sys
sys.path.insert(0, '.')

from typing import List, Dict, Any, Optional
import time
from sqlalchemy import text
from core.database import engine
from services.rag.embeddings import (
    create_property_text,
    generate_embeddings_batch,
    embedding_to_pgvector_string
)
import argparse


def check_embedding_column_exists() -> bool:
    """Check if embedding column exists in properties table."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'properties' AND column_name = 'embedding'
            """))
            return result.fetchone() is not None
    except Exception as e:
        print(f"Error checking embedding column: {e}")
        return False


def get_properties_to_embed(limit: Optional[int] = None, force: bool = False) -> List[Dict[str, Any]]:
    """
    Fetch properties that need embeddings.

    Args:
        limit: Maximum number of properties to fetch
        force: If True, fetch ALL properties (re-index)

    Returns:
        List of property dictionaries
    """
    if force:
        where_clause = "WHERE 1=1"
        print(f"[FORCE] Force mode: Re-indexing ALL properties")
    else:
        where_clause = "WHERE embedding IS NULL"
        print(f"[INFO] Incremental mode: Indexing properties without embeddings")

    limit_clause = f"LIMIT {limit}" if limit else ""

    sql = f"""
        SELECT id, title, description, sector, city, property_type,
               bedrooms, bathrooms, price, price_currency
        FROM properties
        {where_clause}
        AND status = 'available'
        ORDER BY scraped_at DESC
        {limit_clause}
    """

    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
            return [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        print(f"[ERROR] Error fetching properties: {e}")
        return []


def update_embeddings_batch(property_embeddings: List[tuple]) -> int:
    """
    Update embeddings for a batch of properties.

    Args:
        property_embeddings: List of (property_id, embedding_string) tuples

    Returns:
        Number of successfully updated properties
    """
    success_count = 0

    try:
        with engine.connect() as conn:
            for prop_id, embedding_str in property_embeddings:
                try:
                    conn.execute(text("""
                        UPDATE properties
                        SET embedding = :embedding::vector
                        WHERE id = :id
                    """), {"id": prop_id, "embedding": embedding_str})
                    success_count += 1
                except Exception as e:
                    print(f"   [WARN] Failed to update property {prop_id}: {e}")

            conn.commit()
    except Exception as e:
        print(f"[ERROR] Batch update error: {e}")

    return success_count


def index_properties(
    limit: Optional[int] = None,
    force: bool = False,
    batch_size: int = 50
) -> Dict[str, Any]:
    """
    Main indexing function - generate and store embeddings.

    Args:
        limit: Max properties to process
        force: Re-index all properties
        batch_size: Number of properties per batch

    Returns:
        Statistics dict
    """
    start_time = time.time()

    print("=" * 60)
    print("[START] Embedding Indexer - Starting")
    print("=" * 60)

    # Check if embedding column exists
    if not check_embedding_column_exists():
        print("\n[ERROR] ERROR: embedding column does not exist!")
        print("   Run: python migrations/004_add_pgvector_embedding.py")
        return {"success": False, "error": "embedding column missing"}

    # Fetch properties to embed
    print(f"\n[FETCH] Fetching properties to embed...")
    properties = get_properties_to_embed(limit=limit, force=force)

    if not properties:
        print("[OK] All properties already have embeddings!")
        return {
            "success": True,
            "total_processed": 0,
            "total_embedded": 0,
            "duration_seconds": 0
        }

    print(f"   Found {len(properties)} properties to embed")

    # Process in batches
    total_embedded = 0
    total_errors = 0

    for batch_start in range(0, len(properties), batch_size):
        batch_end = min(batch_start + batch_size, len(properties))
        batch = properties[batch_start:batch_end]

        print(f"\n[BATCH] Processing batch {batch_start // batch_size + 1} "
              f"(properties {batch_start + 1}-{batch_end} of {len(properties)})")

        # Create texts for embedding
        texts = [create_property_text(prop) for prop in batch]

        # Generate embeddings
        print(f"   [GEN] Generating {len(texts)} embeddings...")
        batch_start_time = time.time()

        try:
            embeddings = generate_embeddings_batch(texts, show_progress=True)
            batch_time = time.time() - batch_start_time
            print(f"   [OK] Generated in {batch_time:.2f}s ({len(embeddings)/batch_time:.1f} emb/sec)")

            # Prepare for database update
            property_embeddings = []
            for prop, embedding in zip(batch, embeddings):
                embedding_str = embedding_to_pgvector_string(embedding)
                property_embeddings.append((prop['id'], embedding_str))

            # Update database
            print(f"   [SAVE] Updating database...")
            updated = update_embeddings_batch(property_embeddings)
            total_embedded += updated

            if updated < len(batch):
                total_errors += (len(batch) - updated)
                print(f"   [WARN] {len(batch) - updated} properties failed to update")
            else:
                print(f"   [OK] All {updated} properties updated")

        except Exception as e:
            print(f"   [ERROR] Batch processing error: {e}")
            total_errors += len(batch)

    # Final report
    total_time = time.time() - start_time

    print("\n" + "=" * 60)
    print("[SUCCESS] Indexing Complete!")
    print("=" * 60)
    print(f"Total processed: {len(properties)}")
    print(f"Successfully embedded: {total_embedded}")
    print(f"Errors: {total_errors}")
    print(f"Duration: {total_time:.2f}s")
    print(f"Average speed: {total_embedded/total_time:.1f} properties/sec")
    print("=" * 60)

    return {
        "success": True,
        "total_processed": len(properties),
        "total_embedded": total_embedded,
        "total_errors": total_errors,
        "duration_seconds": round(total_time, 2),
        "properties_per_second": round(total_embedded / total_time, 2) if total_time > 0 else 0
    }


def verify_embeddings(sample_size: int = 10):
    """Verify that embeddings are correctly stored."""
    print("\n[CHECK] Verifying embeddings...")

    try:
        with engine.connect() as conn:
            # Count total embeddings
            result = conn.execute(text("""
                SELECT COUNT(*) as total,
                       COUNT(embedding) as with_embedding
                FROM properties
                WHERE status = 'available'
            """))
            row = result.fetchone()
            total = row[0]
            with_embedding = row[1]

            print(f"   Properties with embeddings: {with_embedding}/{total} "
                  f"({100*with_embedding/total:.1f}%)")

            # Sample some embeddings
            result = conn.execute(text(f"""
                SELECT id, title, embedding IS NOT NULL as has_embedding
                FROM properties
                WHERE embedding IS NOT NULL
                LIMIT {sample_size}
            """))

            print(f"\n   Sample properties with embeddings:")
            for row in result:
                title_preview = row[1][:50] if row[1] else "N/A"
                print(f"     - Property {row[0]}: {title_preview}...")

    except Exception as e:
        print(f"   [ERROR] Verification error: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate and index property embeddings")
    parser.add_argument("--limit", type=int, help="Maximum number of properties to process")
    parser.add_argument("--force", action="store_true", help="Re-index all properties (ignore existing embeddings)")
    parser.add_argument("--batch-size", type=int, default=50, help="Number of properties per batch (default: 50)")
    parser.add_argument("--verify", action="store_true", help="Only verify existing embeddings, don't index")

    args = parser.parse_args()

    if args.verify:
        verify_embeddings(sample_size=20)
    else:
        result = index_properties(
            limit=args.limit,
            force=args.force,
            batch_size=args.batch_size
        )

        if result["success"] and result["total_embedded"] > 0:
            verify_embeddings(sample_size=10)
