"""
Run AI Janitor — Entry point for validating new + existing properties.

Usage:
  # Process all pending raw properties (free tier, ~14 RPM):
  python run_janitor.py

  # Process 50 properties from a specific source:
  python run_janitor.py --limit 50 --source supercasas

  # Re-validate already processed properties:
  python run_janitor.py --force --limit 100

  # Use paid tier (faster):
  python run_janitor.py --rpm 60
"""
from dotenv import load_dotenv
load_dotenv()

from services.janitor.data_validator import run_validator
import argparse

def main():
    parser = argparse.ArgumentParser(description="[AI] Janitor - Validate and enrich property data")
    parser.add_argument("--limit", type=int, default=500, help="Max properties to process (default: 500)")
    parser.add_argument("--rpm", type=int, default=14, help="Requests per minute (default: 14 = free tier)")
    parser.add_argument("--force", action="store_true", help="Re-validate already processed properties")
    parser.add_argument("--source", type=str, help="Only validate properties from this source")
    
    args = parser.parse_args()
    
    print(f"\n[AI] Janitor - Processing up to {args.limit} properties at {args.rpm} RPM")
    if args.source:
        print(f"   Source filter: {args.source}")
    if args.force:
        print(f"   Force mode: re-validating all properties")
    print()
    
    result = run_validator(
        limit=args.limit,
        force=args.force,
        rpm_limit=args.rpm,
        source_filter=args.source
    )
    
    if result["success"]:
        print(f"\n[OK] Done! {result['corrected']}/{result['processed']} properties corrected in {result.get('duration_minutes', 0):.1f} min.")
    else:
        print(f"\n[ERROR] Failed: {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    main()
