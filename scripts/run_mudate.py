"""
Run Mudaté.net scraper - Sales and Rentals
Supports resume capability - run with --fresh to start over.
"""

import asyncio
import logging
import argparse

logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

from scrapers.sites.mudate import MudateScraper
from core.database import db_session
from core.models import Property


async def run_mudate_scrape(fresh_start: bool = False, max_pages: int = 50):
    """Run Mudaté scraper for both sales and rentals"""
    
    print("\n" + "="*60)
    print("[MUDATE.NET SCRAPER]")
    if fresh_start:
        print("   [FRESH START MODE]")
    print("="*60)

    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='mudate').count()
        print(f"[INFO] Starting with {initial_count} Mudate properties in database")
    
    scraper = MudateScraper(headless=True)
    
    try:
        # Scrape sales
        print("\n" + "-"*60)
        print("📌 PHASE 1: Scraping SALES (Venta)")
        print("-"*60)
        await scraper.run(max_pages=max_pages, listing_type='sale', fresh_start=fresh_start)
        
        # Scrape rentals
        print("\n" + "-"*60)
        print("📌 PHASE 2: Scraping RENTALS (Alquiler)")
        print("-"*60)
        await scraper.run(max_pages=max_pages, listing_type='rent', fresh_start=fresh_start)
        
    except KeyboardInterrupt:
        print("\n⚠️ Scrape interrupted - progress saved!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        await scraper.close_browser()
    
    with db_session() as session:
        final_count = session.query(Property).filter_by(source_site='mudate').count()
        print(f"\n✅ Total Mudaté properties: {final_count} (+{final_count - initial_count} new)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Mudaté.net Property Scraper')
    parser.add_argument('--fresh', action='store_true', help='Start fresh, ignore saved progress')
    parser.add_argument('--max-pages', type=int, default=50, help='Maximum pages to scrape per type')
    args = parser.parse_args()
    
    asyncio.run(run_mudate_scrape(fresh_start=args.fresh, max_pages=args.max_pages))

