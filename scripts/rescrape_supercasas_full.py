"""
Rescrape SuperCasas with correct page limit (50 pages per type to get all 2,047 properties)
"""
import sys
import logging

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from core.database import db_session
from core.models import Property
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('supercasas_rescrape.log', encoding='utf-8')
    ]
)

print("\n" + "="*60)
print("[SUPERCASAS FULL RESCRAPE - 50 pages per type]")
print("="*60)

# Delete existing SuperCasas properties
with db_session() as session:
    count = session.query(Property).filter_by(source_site='supercasas').count()
    print(f"\n[1/2] Deleting {count} existing SuperCasas properties...")
    session.query(Property).filter_by(source_site='supercasas').delete()
    session.commit()
    print(f"[OK] Deleted {count} properties")

# Scrape with max_pages=50
print("\n[2/2] Scraping SuperCasas with max_pages=50...")
scraper = SuperCasasSeleniumScraper(headless=True)

try:
    print("\n🏠 Scraping SALES (42 pages)...")
    scraper.run(max_pages=50, listing_type_name='sale')

    print("\n🏘️ Scraping RENTALS (42 pages)...")
    scraper.run(max_pages=50, listing_type_name='rent')

except KeyboardInterrupt:
    print("\n⚠️ Interrupted by user")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    with db_session() as session:
        final_count = session.query(Property).filter_by(source_site='supercasas').count()
        print(f"\n✅ SuperCasas Total: {final_count} properties")

print("\n" + "="*60)
print("[SUPERCASAS RESCRAPE COMPLETE!]")
print("="*60)
