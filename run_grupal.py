"""
Run InmobiliariaGrupal.com scraper - Sales and Rentals
"""

import asyncio
import logging
import argparse
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from scrapers.sites.grupal import GrupalScraper
from core.database import db_session
from core.models import Property

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('grupal_scraper.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)

async def run_grupal_scrape(max_pages: int = 5):
    """Run Grupal scraper for both sales and rentals"""
    
    print("\n" + "="*60)
    print("🏢 INMOBILIARIA GRUPAL SCRAPER")
    print("="*60)
    
    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='inmobiliariagrupal').count()
        print(f"📊 Starting with {initial_count} Grupal properties in database")
    
    scraper = GrupalScraper(headless=True)
    
    try:
        # Scrape sales
        print("\n" + "-"*60)
        print("📌 PHASE 1: Scraping SALES (Ventas)")
        print("-"*60)
        await scraper.run(max_pages=max_pages, listing_type_name='sale')
        
        # Scrape rentals
        print("\n" + "-"*60)
        print("📌 PHASE 2: Scraping RENTALS (Alquiler)")
        print("-"*60)
        await scraper.run(max_pages=max_pages, listing_type_name='rent')
        
    except KeyboardInterrupt:
        print("\n⚠️ Scrape interrupted - progress saved!")
    except Exception as e:
        logger.exception("Fatal error")
        print(f"\n❌ Error: {e}")
    finally:
        await scraper.close_browser()
    
    with db_session() as session:
        final_count = session.query(Property).filter_by(source_site='inmobiliariagrupal').count()
        print(f"\n✅ Total Grupal properties: {final_count} (+{final_count - initial_count} new)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Inmobiliaria Grupal Property Scraper')
    parser.add_argument('--max-pages', type=int, default=3, help='Maximum pages to scrape per type')
    args = parser.parse_args()
    
    asyncio.run(run_grupal_scrape(max_pages=args.max_pages))
