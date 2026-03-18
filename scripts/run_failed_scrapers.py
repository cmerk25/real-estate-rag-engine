#!/usr/bin/env python3
"""
Re-run the 3 failed scrapers: RemaxRD, Mudate, TuCasa
Then continue enrichment for remaining properties
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

def run_scraper(script_name, description):
    """Run a scraper and return success status"""
    print("\n" + "=" * 70)
    print(f"[START] {description}")
    print("=" * 70)

    start = datetime.now()
    try:
        result = subprocess.run(
            [sys.executable, script_name],
            cwd=Path(__file__).parent,
            timeout=7200  # 2 hour timeout
        )

        duration = datetime.now() - start
        if result.returncode == 0:
            print(f"[SUCCESS] {description} completed in {duration}")
            return True
        else:
            print(f"[FAILED] {description} failed with code {result.returncode}")
            return False
    except Exception as e:
        print(f"[ERROR] {description}: {e}")
        return False


def main():
    print("=" * 70)
    print("RE-RUNNING FAILED SCRAPERS")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Run the 3 failed scrapers
    scrapers = [
        ("run_remaxrd.py", "RemaxRD Scraper (API, ~6k properties)"),
        ("run_mudate.py", "Mudate Scraper (Playwright, ~1.5k properties)"),
        ("run_tucasard.py", "TuCasa Scraper (Playwright, ~2k properties)"),
    ]

    results = {}
    for script, description in scrapers:
        results[description] = run_scraper(script, description)

    # Summary
    print("\n" + "=" * 70)
    print("SCRAPER RESULTS")
    print("=" * 70)
    for desc, success in results.items():
        status = "[OK]" if success else "[FAILED]"
        print(f"  {status} {desc}")

    # Run enrichment on remaining properties
    print("\n" + "=" * 70)
    print("PHASE 2: ENRICHING REMAINING PROPERTIES")
    print("=" * 70)

    enrichment_success = run_scraper(
        "run_full_enrichment.py",
        "Full Metadata Enrichment"
    )

    # Final stats
    print("\n" + "=" * 70)
    print("FINAL STATISTICS")
    print("=" * 70)

    try:
        from sqlalchemy import create_engine, text
        from core.database import DATABASE_URL

        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            total = conn.execute(text("SELECT COUNT(*) FROM properties")).scalar()
            enriched = conn.execute(text(
                "SELECT COUNT(*) FROM properties WHERE features_extracted IS NOT NULL"
            )).scalar()

            print(f"  Total properties: {total:,}")
            print(f"  Enriched: {enriched:,} ({enriched/total*100:.1f}%)")
            print(f"  Pending: {total-enriched:,}")
    except Exception as e:
        print(f"  Could not fetch stats: {e}")

    print("=" * 70)


if __name__ == "__main__":
    main()
