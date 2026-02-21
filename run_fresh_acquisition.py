import asyncio
import logging
import sys
from run_mrhome import run_mrhome_scrape
from run_mudate import run_mudate_scrape
from run_tucasard import run_full_scrape as run_tucasard_scrape

# Setup logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('fresh_acquisition.log', encoding='utf-8')
    ]
)
logger = logging.getLogger('FreshAcquisition')

async def main():
    logger.info("🚀 STARTING FRESH ACQUISITION (First 5 pages)...")
    
    # 1. MrHome
    try:
        logger.info(">>> MRHOME (Fresh)")
        await run_mrhome_scrape(fresh_start=True, max_pages=5)
    except Exception as e:
        logger.error(f"❌ MrHome failed: {e}")

    # 2. Mudate
    try:
        logger.info(">>> MUDATE (Fresh)")
        await run_mudate_scrape(fresh_start=True, max_pages=5)
    except Exception as e:
        logger.error(f"❌ Mudate failed: {e}")

    # 3. TuCasaRD
    try:
        logger.info(">>> TUCASARD (Fresh)")
        await run_tucasard_scrape(fresh_start=True, max_pages=5)
    except Exception as e:
        logger.error(f"❌ TuCasaRD failed: {e}")

    logger.info("✅ FRESH ACQUISITION FINISHED.")

if __name__ == "__main__":
    # Valid for Playwright on Windows (Default is ProactorEventLoop)
    # asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
