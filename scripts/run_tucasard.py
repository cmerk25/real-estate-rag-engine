"""
Run full TuCasaRD scrape - Sales and Rentals
This script runs autonomously and can be left unattended.
Supports resume capability - run with --fresh to start over.
"""

import asyncio
import logging
import sys
import argparse

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Disable verbose SQLAlchemy logging
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

from scrapers.sites.tucasard import TuCasaRDScraper
from core.database import db_session
from core.models import Property


async def run_full_scrape(fresh_start: bool = False, max_pages: int = 150):
    """Run complete TuCasaRD scrape for both sales and rentals"""
    
    print("\n" + "="*60)
    print("[TUCASARD FULL SCRAPE]")
    if fresh_start:
        print("   [FRESH START MODE] - ignoring previous progress")
    print("="*60)

    # Check current DB count
    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='tucasard').count()
        print(f"[INFO] Starting with {initial_count} TuCasaRD properties in database")
    
    scraper = TuCasaRDScraper(headless=True)  # Headless for automation
    
    try:
        # Scrape ALL (Sales & Rentals) - logic handles both internally
        print("\n" + "-"*60)
        print("📌 PHASE 1 & 2: Scraping SALES and RENTALS")
        print("-" * 60)
        
        # listing_url defaults to base properties page in the scraper
        await scraper.run(
            max_pages=max_pages,
            listing_type='all',
            fresh_start=fresh_start
        )
        
    except KeyboardInterrupt:
        print("\n⚠️ Scrape interrupted by user - progress saved!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        await scraper.close_browser()
    
    # Final count
    with db_session() as session:
        final_count = session.query(Property).filter_by(source_site='tucasard').count()
        new_properties = final_count - initial_count
        print("\n" + "="*60)
        print(f"✅ SCRAPE COMPLETE!")
        print(f"   Started with: {initial_count}")
        print(f"   Ended with: {final_count}")
        print(f"   New properties: {new_properties}")
        print("="*60 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='TuCasaRD Property Scraper')
    parser.add_argument('--fresh', action='store_true', help='Ignore saved progress and start from page 1')
    parser.add_argument('--max-pages', type=int, default=150, help='Maximum pages to scrape per listing type')
    args = parser.parse_args()
    
    asyncio.run(run_full_scrape(fresh_start=args.fresh, max_pages=args.max_pages))

