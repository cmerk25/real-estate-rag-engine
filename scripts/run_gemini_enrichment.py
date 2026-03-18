"""
Gemini AI Enrichment — Extract structured metadata from all properties.

Extracts: pool, investment readiness, view type, security, lifestyle tags,
parking type, amenities, condition using gemini-2.0-flash.

Usage:
  python run_gemini_enrichment.py                # All properties
  python run_gemini_enrichment.py --limit 100    # Test with 100
  python run_gemini_enrichment.py --force         # Re-enrich all
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from dotenv import load_dotenv
load_dotenv()

import argparse
from services.enrichment import enrich_properties_batch, verify_enrichment


def main():
    parser = argparse.ArgumentParser(description="Gemini AI Enrichment - Extract property metadata")
    parser.add_argument("--limit", type=int, help="Max properties to process")
    parser.add_argument("--force", action="store_true", help="Re-enrich all properties")
    parser.add_argument("--batch-size", type=int, default=10, help="Batch size (default: 10)")

    args = parser.parse_args()

    result = enrich_properties_batch(
        limit=args.limit,
        force=args.force,
        batch_size=args.batch_size
    )

    if result["success"] and result["total_enriched"] > 0:
        verify_enrichment(sample_size=10)


if __name__ == "__main__":
    main()
