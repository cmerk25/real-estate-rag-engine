import asyncio
import logging
import sys

# Import Scrapers / Run functions
from run_mrhome import run_mrhome_scrape
from run_mudate import run_mudate_scrape
from run_tucasard import run_full_scrape as run_tucasard_scrape
from run_grupal import run_grupal_scrape
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

# Setup logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('global_acquisition.log', encoding='utf-8')
    ]
)
logger = logging.getLogger('RunAll')

async def run_remax(max_pages=20):
   logger.info(">>> Starting REMAX RD SCRAPER (API-based)")
   scraper = RemaxRDScraper()
   await scraper.run(max_pages=max_pages, listing_type='all', fresh_start=False)

async def run_supercasas(max_pages=3):
    logger.info(">>> Starting SUPER CASAS SCRAPER (Selenium)")
    scraper = SuperCasasSeleniumScraper(headless=True)
    
    def _run_sync(type_name):
        scraper.run(max_pages=max_pages, listing_type_name=type_name)

    try:
        logger.info("   Scraping SALES listings...")
        await asyncio.to_thread(_run_sync, 'sale')
        logger.info("   Scraping RENTAL listings...")
        await asyncio.to_thread(_run_sync, 'rent')
    finally:
        scraper.close_browser()

async def run_plusval(max_pages=10):
    logger.info(">>> Starting PLUSVAL SCRAPER")
    scraper = PlusvalScraper(headless=True)
    # Plusval scraper handles 'all' to run both sale and rent
    await scraper.run(max_pages=max_pages, update_mode=False, listing_type='all', max_duplicates=50)

async def main():
    logger.info("🚀 STARTING GLOBAL SCRAPE FOR NEW PROPERTIES (ACQUISITION MODE)...")
    
    # 1. Plusval (Static Requests, fastish)
    try:
        await run_plusval(max_pages=20) 
    except Exception as e:
        logger.error(f"❌ Plusval failed: {e}")

    # 2. Remax (API, fast)
    try:
        await run_remax(max_pages=20) 
    except Exception as e:
        logger.error(f"❌ Remax failed: {e}")

    # 3. MrHome (Playwright)
    try:
        logger.info(">>> Starting MRHOME")
        await run_mrhome_scrape(fresh_start=False, max_pages=5)
    except Exception as e:
        logger.error(f"❌ MrHome failed: {e}")

    # 4. Mudate (Playwright)
    try:
        logger.info(">>> Starting MUDATE")
        await run_mudate_scrape(fresh_start=False, max_pages=5)
    except Exception as e:
        logger.error(f"❌ Mudate failed: {e}")

    # 5. TuCasaRD (Playwright)
    try:
        logger.info(">>> Starting TUCASARD")
        await run_tucasard_scrape(fresh_start=False, max_pages=5)
    except Exception as e:
        logger.error(f"❌ TuCasaRD failed: {e}")

    # 6. Grupal (Playwright)
    try:
        logger.info(">>> Starting GRUPAL")
        await run_grupal_scrape(max_pages=3)
    except Exception as e:
        logger.error(f"❌ Grupal failed: {e}")

    # 7. SuperCasas (Selenium)
    try:
        await run_supercasas(max_pages=3)
    except Exception as e:
        logger.error(f"❌ SuperCasas failed: {e}")

    logger.info("✅ ALL SCRAPERS FINISHED.")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
