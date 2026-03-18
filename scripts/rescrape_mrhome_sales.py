"""
Delete MrHome SALES and re-scrape with higher page limit to get all 2000+ properties
Keep RENT properties (189) intact
"""
import asyncio
from core.database import db_session
from core.models import Property, ListingType
from scrapers.sites.mrhome import MrHomeScraper

print("\n" + "="*60)
print("[MRHOME SALES RE-SCRAPE]")
print("="*60)

# Delete existing MrHome SALES properties (keep RENT)
with db_session() as session:
    sales_count = session.query(Property).filter(
        Property.source_site == 'mrhome',
        Property.listing_type == ListingType.SALE
    ).count()

    rent_count = session.query(Property).filter(
        Property.source_site == 'mrhome',
        Property.listing_type == ListingType.RENT
    ).count()

    print(f"\n[1/2] Current status:")
    print(f"  - Sales: {sales_count} (will be deleted)")
    print(f"  - Rent:  {rent_count} (will be kept)")

    print(f"\n[*] Deleting {sales_count} MrHome SALES properties...")
    session.query(Property).filter(
        Property.source_site == 'mrhome',
        Property.listing_type == ListingType.SALE
    ).delete()
    session.commit()
    print(f"[OK] Deleted {sales_count} sales properties (kept {rent_count} rent)")

# Re-scrape SALES with max_pages=200
async def rescrape():
    print("\n[2/2] Re-scraping MrHome SALES with max_pages=200...")
    scraper = MrHomeScraper(headless=True)

    try:
        await scraper.run(max_pages=200, listing_type='sale', fresh_start=True)
    except KeyboardInterrupt:
        print("\n[!] Interrupted - progress saved!")
    except Exception as e:
        print(f"\n[X] Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await scraper.close_browser()

    # Final count
    with db_session() as session:
        final_sales = session.query(Property).filter(
            Property.source_site == 'mrhome',
            Property.listing_type == ListingType.SALE
        ).count()
        final_rent = session.query(Property).filter(
            Property.source_site == 'mrhome',
            Property.listing_type == ListingType.RENT
        ).count()
        final_total = session.query(Property).filter_by(source_site='mrhome').count()

        print(f"\n[OK] MrHome properties:")
        print(f"  - Sales: {final_sales}")
        print(f"  - Rent:  {final_rent}")
        print(f"  - TOTAL: {final_total}")

asyncio.run(rescrape())
print("\n" + "="*60)
print("[MRHOME SALES RE-SCRAPE COMPLETE!]")
print("="*60)
