"""
Resume MrHome SALES from where it left off (page 50)
No deletion - just continues scraping
"""
import asyncio
import logging
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

from scrapers.sites.mrhome import MrHomeScraper
from core.database import db_session
from core.models import Property, ListingType

print("\n" + "="*60)
print("[MRHOME SALES RESUME - From Page 50]")
print("="*60)

async def resume_sales():
    """Resume MrHome scraper for SALES from last saved page"""

    with db_session() as session:
        current_sales = session.query(Property).filter(
            Property.source_site == 'mrhome',
            Property.listing_type == ListingType.SALE
        ).count()
        print(f"[INFO] Current MrHome sales: {current_sales}")

    scraper = MrHomeScraper(headless=True)

    try:
        print("\n" + "-"*60)
        print("[*] RESUMING SALES (from saved progress)")
        print("[*] Will continue from ~page 50 to page 200")
        print("-"*60)

        # fresh_start=False means it will resume from saved progress
        await scraper.run(max_pages=200, listing_type='sale', fresh_start=False)

    except KeyboardInterrupt:
        print("\n[!] Interrupted - progress saved!")
    except Exception as e:
        print(f"\n[X] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await scraper.close_browser()

    with db_session() as session:
        final_sales = session.query(Property).filter(
            Property.source_site == 'mrhome',
            Property.listing_type == ListingType.SALE
        ).count()
        final_rent = session.query(Property).filter(
            Property.source_site == 'mrhome',
            Property.listing_type == ListingType.RENT
        ).count()
        print(f"\n[OK] Final MrHome properties:")
        print(f"  - Sales: {final_sales} (+{final_sales - current_sales} new)")
        print(f"  - Rent:  {final_rent}")
        print(f"  - TOTAL: {final_sales + final_rent}")

if __name__ == "__main__":
    asyncio.run(resume_sales())
