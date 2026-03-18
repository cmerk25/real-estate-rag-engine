"""
Run MrHome SALES ONLY (rent already completed)
"""
import asyncio
import logging

logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

from scrapers.sites.mrhome import MrHomeScraper
from core.database import db_session
from core.models import Property


async def run_sales_only():
    """Run MrHome scraper for SALES only"""

    print("\n" + "="*60)
    print("[MRHOME SALES ONLY]")
    print("="*60)

    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='mrhome').count()
        print(f"[INFO] Starting with {initial_count} MrHome properties in database")

    scraper = MrHomeScraper(headless=True)

    try:
        print("\n" + "-"*60)
        print("[*] SCRAPING SALES (Comprar) - FRESH START")
        print("-"*60)
        await scraper.run(max_pages=200, listing_type='sale', fresh_start=True)

    except KeyboardInterrupt:
        print("\n[!] Interrupted - progress saved!")
    except Exception as e:
        print(f"\n[X] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await scraper.close_browser()

    with db_session() as session:
        final_count = session.query(Property).filter_by(source_site='mrhome').count()
        print(f"\n[OK] Total MrHome properties: {final_count} (+{final_count - initial_count} new from sales)")


if __name__ == "__main__":
    asyncio.run(run_sales_only())
