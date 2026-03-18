"""
Test Smart Incremental Scraper - Dry run to see what it would discover
========================================================================
Safely test the scraper without saving anything to database.
"""
import asyncio
from smart_incremental_scraper import SmartIncrementalScraper


async def main():
    print("\n" + "="*70)
    print("  SMART SCRAPER - DRY RUN TEST")
    print("  (No data will be saved to database)")
    print("="*70 + "\n")

    # Create scraper in dry-run mode
    scraper = SmartIncrementalScraper(dry_run=True)

    # Test discovery for all sources
    print("Testing discovery for all sources...")
    print("This will show you what new properties would be added.\n")

    await scraper.run_all_sources()

    print("\n" + "="*70)
    print("  TEST COMPLETE")
    print("="*70)
    print("\nTo run for real (and actually save to database):")
    print("  python smart_incremental_scraper.py")
    print("\nTo test specific source only:")
    print("  python smart_incremental_scraper.py --source plusval --dry-run")
    print("\n")


if __name__ == "__main__":
    asyncio.run(main())
