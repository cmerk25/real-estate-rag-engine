"""
Run all scrapers EXCEPT Remax (already finished)
Then download images for all properties.
"""
import asyncio
import logging
import sys

# Import Scrapers / Run functions
from run_mrhome import run_mrhome_scrape
from run_mudate import run_mudate_scrape
from run_tucasard import run_full_scrape as run_tucasard_scrape
from run_grupal import run_grupal_scrape
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper
from download_images import download_images

# Setup logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('scrape_run.log', encoding='utf-8')
    ]
)
logger = logging.getLogger('RunAllExceptRemax')

async def run_supercasas(max_pages=5):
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

async def run_plusval(max_pages=20):
    logger.info(">>> Starting PLUSVAL SCRAPER")
    scraper = PlusvalScraper(headless=True)
    await scraper.run(max_pages=max_pages, update_mode=False, listing_type='all', max_duplicates=50)

async def main():
    logger.info("🚀 STARTING ALL SCRAPERS (EXCEPT REMAX)...")
    
    # 1. Plusval (Static Requests)
    try:
        await run_plusval(max_pages=25) 
    except Exception as e:
        logger.error(f"❌ Plusval failed: {e}")

    # 2. MrHome (Playwright)
    try:
        logger.info(">>> Starting MRHOME")
        await run_mrhome_scrape(fresh_start=False, max_pages=10)
    except Exception as e:
        logger.error(f"❌ MrHome failed: {e}")

    # 3. Mudate (Playwright)
    try:
        logger.info(">>> Starting MUDATE")
        await run_mudate_scrape(fresh_start=False, max_pages=10)
    except Exception as e:
        logger.error(f"❌ Mudate failed: {e}")

    # 4. TuCasaRD (Playwright)
    try:
        logger.info(">>> Starting TUCASARD")
        await run_tucasard_scrape(fresh_start=False, max_pages=10)
    except Exception as e:
        logger.error(f"❌ TuCasaRD failed: {e}")

    # 5. Grupal (Playwright)
    try:
        logger.info(">>> Starting GRUPAL")
        await run_grupal_scrape(max_pages=5)
    except Exception as e:
        logger.error(f"❌ Grupal failed: {e}")

    # 6. SuperCasas (Selenium)
    try:
        await run_supercasas(max_pages=5)
    except Exception as e:
        logger.error(f"❌ SuperCasas failed: {e}")

    logger.info("✅ ALL SCRAPERS FINISHED!")
    
    # 7. Download images for ALL properties
    logger.info("📸 STARTING IMAGE DOWNLOAD...")
    try:
        await download_images(source_site=None, limit=5000)  # All sites, up to 5000 properties
    except Exception as e:
        logger.error(f"❌ Image download failed: {e}")
    
    logger.info("🎉 ALL DONE!")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
