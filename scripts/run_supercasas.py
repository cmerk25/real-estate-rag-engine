"""
Run SuperCasas Scraper (Selenium Version)
Usage: python run_supercasas.py [--max-pages N]
"""
import argparse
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
        logging.FileHandler('supercasas_selenium.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description='Scrape SuperCasas.com (Selenium)')
    parser.add_argument('--max-pages', type=int, default=5, help='Max pages per listing type')
    parser.add_argument('--headless', action='store_true', default=True, help='Run in headless mode')
    parser.add_argument('--no-headless', dest='headless', action='store_false', help='Run with visible browser')
    parser.add_argument('--type', choices=['sale', 'rent', 'both'], default='both', help='Listing type to scrape')
    args = parser.parse_args()
    
    # Show initial count
    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='supercasas').count()
        print(f"📊 Starting with {initial_count} SuperCasas properties in database")
    
    scraper = SuperCasasSeleniumScraper(headless=args.headless)
    
    try:
        if args.type in ['sale', 'both']:
            # Scrape sales
            print("\n🏠 Scraping SALES listings...")
            scraper.run(max_pages=args.max_pages, listing_type_name='sale')
        
        if args.type in ['rent', 'both']:
            # Scrape rentals
            print("\n🏘️ Scraping RENTAL listings...")
            scraper.run(max_pages=args.max_pages, listing_type_name='rent')
        
    except KeyboardInterrupt:
        print("\n⚠️ Interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
    finally:
        # Show final count
        with db_session() as session:
            final_count = session.query(Property).filter_by(source_site='supercasas').count()
            new_count = final_count - initial_count
            print(f"\n✅ Done! Added {new_count} new properties (Total: {final_count})")

if __name__ == "__main__":
    main()
