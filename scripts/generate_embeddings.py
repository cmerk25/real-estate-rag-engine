"""
Batch Embedding Generator for RealEstateScraper.

Generates embeddings for all properties without embeddings using SentenceTransformers.
Progress is logged and can be resumed if interrupted.

Usage:
    python scripts/generate_embeddings.py           # Process all
    python scripts/generate_embeddings.py --limit 100  # Test with 100
    python scripts/generate_embeddings.py --dry-run    # Preview only
"""

import sys
import argparse
import time
sys.path.insert(0, '.')

from sqlalchemy import text
from core.database import engine
from services.rag.embeddings import (
    create_property_text,
    generate_embeddings_batch,
    embedding_to_pgvector_string
)


BATCH_SIZE = 100  # Process 100 properties at a time


def count_properties_without_embeddings():
    """Count properties that need embeddings."""
    with engine.connect() as conn:
        result = conn.execute(text(
            "SELECT COUNT(*) FROM properties WHERE embedding IS NULL"
        ))
        return result.scalar()


def count_properties_with_embeddings():
    """Count properties that have embeddings."""
    with engine.connect() as conn:
        result = conn.execute(text(
            "SELECT COUNT(*) FROM properties WHERE embedding IS NOT NULL"
        ))
        return result.scalar()


def generate_embeddings(limit: int = None, dry_run: bool = False):
    """
    Generate embeddings for properties.

    Args:
        limit: Maximum number of properties to process (None = all)
        dry_run: If True, only show what would be done
    """
    start_time = time.time()

    # Get counts
    total_without = count_properties_without_embeddings()
    total_with = count_properties_with_embeddings()

    print("=" * 60)
    print("Embedding Generator for RealEstateScraper")
    print("=" * 60)
    print(f"\nCurrent status:")
    print(f"  Properties WITH embeddings:    {total_with:,}")
    print(f"  Properties WITHOUT embeddings: {total_without:,}")

    if total_without == 0:
        print("\nAll properties already have embeddings!")
        return

    to_process = min(total_without, limit) if limit else total_without
    print(f"\nWill process: {to_process:,} properties")
    print(f"Batch size: {BATCH_SIZE}")
    print(f"Estimated batches: {(to_process + BATCH_SIZE - 1) // BATCH_SIZE}")

    if dry_run:
        print("\n[DRY RUN] No changes will be made.")
        return

    print("\nStarting embedding generation...")
    print("-" * 60)

    processed = 0
    errors = 0

    while processed < to_process:
        batch_start = time.time()

        # Fetch batch of properties without embeddings
        remaining = to_process - processed
        current_batch_size = min(BATCH_SIZE, remaining)

        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT id, title, description, sector, city, property_type
                FROM properties
                WHERE embedding IS NULL
                LIMIT :batch_size
            """), {"batch_size": current_batch_size})

            rows = result.fetchall()
            if not rows:
                break

            # Convert to dicts
            columns = result.keys()
            props = [dict(zip(columns, row)) for row in rows]

            # Create text representations
            texts = [create_property_text(p) for p in props]

            # Generate embeddings
            try:
                embeddings = generate_embeddings_batch(texts, show_progress=False)
            except Exception as e:
                print(f"\n  ERROR generating embeddings: {e}")
                errors += len(props)
                continue

            # Update database
            for prop, embedding in zip(props, embeddings):
                try:
                    pg_vector = embedding_to_pgvector_string(embedding)
                    conn.execute(text(
                        "UPDATE properties SET embedding = :emb::vector WHERE id = :id"
                    ), {"emb": pg_vector, "id": prop['id']})
                except Exception as e:
                    print(f"\n  ERROR updating property {prop['id']}: {e}")
                    errors += 1

            conn.commit()

        processed += len(props)
        batch_time = time.time() - batch_start

        # Progress update
        pct = 100 * processed / to_process
        elapsed = time.time() - start_time
        rate = processed / elapsed if elapsed > 0 else 0
        eta = (to_process - processed) / rate if rate > 0 else 0

        print(f"  [{processed:,}/{to_process:,}] {pct:5.1f}% | "
              f"Batch: {batch_time:.1f}s | "
              f"Rate: {rate:.0f}/s | "
              f"ETA: {eta/60:.1f}min")

    # Summary
    elapsed = time.time() - start_time
    print("\n" + "=" * 60)
    print("Embedding Generation Complete!")
    print("=" * 60)
    print(f"\nResults:")
    print(f"  Processed: {processed:,} properties")
    print(f"  Errors:    {errors:,}")
    print(f"  Time:      {elapsed/60:.1f} minutes")
    print(f"  Rate:      {processed/elapsed:.0f} properties/second")

    # Verify
    new_with = count_properties_with_embeddings()
    new_without = count_properties_without_embeddings()
    print(f"\nUpdated status:")
    print(f"  Properties WITH embeddings:    {new_with:,}")
    print(f"  Properties WITHOUT embeddings: {new_without:,}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate embeddings for properties"
    )
    parser.add_argument(
        '--limit', '-l',
        type=int,
        default=None,
        help='Maximum number of properties to process'
    )
    parser.add_argument(
        '--dry-run', '-n',
        action='store_true',
        help='Show what would be done without making changes'
    )
    args = parser.parse_args()

    generate_embeddings(limit=args.limit, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
