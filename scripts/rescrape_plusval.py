"""
Delete all Plusval properties and re-scrape with full image gallery support
"""
import asyncio
from core.database import db_session
from core.models import Property
from scrapers.sites.plusval import PlusvalScraper

print("\n" + "="*60)
print("[PLUSVAL RE-SCRAPE WITH FULL IMAGES]")
print("="*60)

# Delete existing Plusval properties
with db_session() as session:
    count = session.query(Property).filter_by(source_site='plusval').count()
    print(f"\n[1/2] Deleting {count} existing Plusval properties...")
    session.query(Property).filter_by(source_site='plusval').delete()
    session.commit()
    print(f"[OK] Deleted {count} properties")

# Re-scrape with full image support
async def rescrape():
    print("\n[2/2] Re-scraping Plusval with full image galleries...")
    scraper = PlusvalScraper(headless=True)

    # Scrape both sales and rentals (listing_type='all' does both)
    print("\n--- SCRAPING SALES & RENTALS ---")
    await scraper.run(max_pages=500, update_mode=False, listing_type='all', max_duplicates=2000)

    # Final count
    with db_session() as session:
        final = session.query(Property).filter_by(source_site='plusval').count()
        print(f"\n[OK] Total Plusval properties: {final}")

asyncio.run(rescrape())
print("\n" + "="*60)
print("[PLUSVAL RE-SCRAPE COMPLETE!]")
print("="*60)
