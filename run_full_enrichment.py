"""
Full RAG Enrichment Pipeline

This script runs the complete enrichment process:
1. Generate embeddings for all properties (Phase 1)
2. Extract metadata features with LLM (Phase 3)

Usage:
    # Full enrichment (embeddings + metadata) for first 100 properties
    python run_full_enrichment.py --limit 100

    # Full enrichment for all properties
    python run_full_enrichment.py

    # Only embeddings
    python run_full_enrichment.py --embeddings-only

    # Only metadata extraction
    python run_full_enrichment.py --metadata-only

    # Force re-process everything
    python run_full_enrichment.py --force
"""

import sys
sys.path.insert(0, '.')

import argparse
import time
from services.rag.indexer import index_properties, verify_embeddings
from services.enrichment import enrich_properties_batch, verify_enrichment


def run_full_enrichment(
    limit: int = None,
    force: bool = False,
    embeddings_only: bool = False,
    metadata_only: bool = False
):
    """
    Run complete enrichment pipeline.

    Args:
        limit: Max properties to process
        force: Re-process all properties
        embeddings_only: Only generate embeddings
        metadata_only: Only extract metadata
    """
    start_time = time.time()

    print("=" * 70)
    print("[START] FULL RAG ENRICHMENT PIPELINE")
    print("=" * 70)
    print(f"Mode: {'Force re-index' if force else 'Incremental'}")
    if limit:
        print(f"Limit: {limit} properties")
    print()

    results = {
        "embeddings": None,
        "metadata": None,
        "total_time_seconds": 0
    }

    # Phase 1: Generate Embeddings
    if not metadata_only:
        print("\n" + "=" * 70)
        print("[PHASE 1] PHASE 1: EMBEDDING GENERATION")
        print("=" * 70)

        embeddings_result = index_properties(
            limit=limit,
            force=force,
            batch_size=50  # Batch size for embeddings
        )

        results["embeddings"] = embeddings_result

        if embeddings_result["success"]:
            print(f"\n[OK] Embeddings: {embeddings_result['total_embedded']} properties processed")
        else:
            print(f"\n[ERROR] Embeddings failed: {embeddings_result.get('error', 'Unknown error')}")

        # Verify embeddings
        if embeddings_result["success"] and embeddings_result["total_embedded"] > 0:
            verify_embeddings(sample_size=5)

    # Phase 2: Extract Metadata Features
    if not embeddings_only:
        print("\n" + "=" * 70)
        print("[PHASE 3] PHASE 3: METADATA EXTRACTION (LLM)")
        print("=" * 70)

        # Note: Metadata extraction has rate limiting built-in
        metadata_result = enrich_properties_batch(
            limit=limit,
            force=force,
            batch_size=10  # Smaller batches for LLM to respect rate limits
        )

        results["metadata"] = metadata_result

        if metadata_result["success"]:
            print(f"\n[OK] Metadata: {metadata_result['total_enriched']} properties processed")
        else:
            print(f"\n[ERROR] Metadata extraction failed: {metadata_result.get('error', 'Unknown error')}")

        # Verify metadata
        if metadata_result["success"] and metadata_result["total_enriched"] > 0:
            verify_enrichment(sample_size=5)

    # Final Summary
    total_time = time.time() - start_time
    results["total_time_seconds"] = round(total_time, 2)

    print("\n" + "=" * 70)
    print("[COMPLETE] ENRICHMENT PIPELINE COMPLETE!")
    print("=" * 70)

    if results["embeddings"]:
        emb = results["embeddings"]
        print(f"\n[PHASE 1] Embeddings:")
        print(f"   Processed: {emb.get('total_processed', 0)}")
        print(f"   Success: {emb.get('total_embedded', 0)}")
        print(f"   Errors: {emb.get('total_errors', 0)}")
        print(f"   Time: {emb.get('duration_seconds', 0):.2f}s")

    if results["metadata"]:
        meta = results["metadata"]
        print(f"\n[PHASE 3] Metadata Extraction:")
        print(f"   Processed: {meta.get('total_processed', 0)}")
        print(f"   Success: {meta.get('total_enriched', 0)}")
        print(f"   Errors: {meta.get('total_errors', 0)}")
        print(f"   Time: {meta.get('duration_seconds', 0):.2f}s")

    print(f"\n[TIME]  Total Pipeline Time: {total_time:.2f}s ({total_time/60:.1f} minutes)")
    print("=" * 70)

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run full RAG enrichment pipeline (embeddings + metadata)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process first 100 properties
  python run_full_enrichment.py --limit 100

  # Process all properties
  python run_full_enrichment.py

  # Only generate embeddings
  python run_full_enrichment.py --embeddings-only --limit 100

  # Only extract metadata
  python run_full_enrichment.py --metadata-only --limit 50

  # Force re-process everything
  python run_full_enrichment.py --force --limit 10
        """
    )

    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum number of properties to process (default: all)"
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-process all properties, ignoring existing data"
    )

    parser.add_argument(
        "--embeddings-only",
        action="store_true",
        help="Only generate embeddings (skip metadata extraction)"
    )

    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Only extract metadata (skip embeddings)"
    )

    args = parser.parse_args()

    # Validate arguments
    if args.embeddings_only and args.metadata_only:
        print("[ERROR] Error: Cannot specify both --embeddings-only and --metadata-only")
        sys.exit(1)

    # Run pipeline
    try:
        results = run_full_enrichment(
            limit=args.limit,
            force=args.force,
            embeddings_only=args.embeddings_only,
            metadata_only=args.metadata_only
        )

        # Exit code based on success
        if results.get("embeddings") and not results["embeddings"]["success"]:
            sys.exit(1)
        if results.get("metadata") and not results["metadata"]["success"]:
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n[WARNING]  Pipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n[ERROR] Pipeline failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
