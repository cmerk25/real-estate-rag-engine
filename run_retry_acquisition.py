import asyncio
import logging
import sys
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import ScrapingLog
from core.database import DATABASE_URL

# Scrapers
from run_mrhome import run_mrhome_scrape
from run_mudate import run_mudate_scrape
from run_tucasard import run_full_scrape as run_tucasard_scrape
from run_grupal import run_grupal_scrape
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

# Setup logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('retry_acquisition.log', encoding='utf-8')
    ]
)
logger = logging.getLogger('RetryAcquisition')

def cleanup_stuck_logs():
    """Mark running logs older than 30 mins as failed"""
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    cutoff = datetime.utcnow() - timedelta(minutes=30)
    stuck = session.query(ScrapingLog).filter(
        ScrapingLog.status == 'running',
        ScrapingLog.started_at < cutoff
    ).all()
    
    if stuck:
        logger.warning(f"Found {len(stuck)} stuck scraping logs. Marking as failed.")
        for log in stuck:
            log.status = 'failed'
            log.error_message = 'Process terminated unexpectedly (watchdog)'
            log.completed_at = datetime.utcnow()
        session.commit()
    session.close()

async def run_supercasas(max_pages=3):
    logger.info(">>> Starting SUPER CASAS SCRAPER (Selenium)")
    scraper = SuperCasasSeleniumScraper(headless=True)
    
    def _run_sync(type_name):
        scraper.run(max_pages=max_pages, listing_type_name=type_name)

    try:
        logger.info("   Scraping SALES listings...")
        await asyncio.to_thread(_run_sync, 'sale')
        # logger.info("   Scraping RENTAL listings...")
        # await asyncio.to_thread(_run_sync, 'rent') 
    except Exception as e:
        logger.error(f"SuperCasas error: {e}")
    finally:
        scraper.close_browser()

async def main():
    logger.info("🚀 STARTING RETRY SEQUENCE FOR STUCK SCRAPERS...")
    
    cleanup_stuck_logs()
    
    # Run them one by one
    
    # 1. MrHome
    try:
        logger.info(">>> Retry: MRHOME")
        await run_mrhome_scrape(fresh_start=False, max_pages=3)
    except Exception as e:
        logger.error(f"❌ MrHome failed: {e}")

    # 2. Mudate
    try:
        logger.info(">>> Retry: MUDATE")
        await run_mudate_scrape(fresh_start=False, max_pages=3)
    except Exception as e:
        logger.error(f"❌ Mudate failed: {e}")

    # 3. TuCasaRD
    try:
        logger.info(">>> Retry: TUCASARD")
        await run_tucasard_scrape(fresh_start=False, max_pages=3)
    except Exception as e:
        logger.error(f"❌ TuCasaRD failed: {e}")
        
    # 4. SuperCasas
    try:
        await run_supercasas(max_pages=3)
    except Exception as e:
        logger.error(f"❌ SuperCasas failed: {e}")

    logger.info("✅ RETRY SEQUENCE FINISHED.")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
