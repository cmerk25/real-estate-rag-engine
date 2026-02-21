"""
Run Plusval (requests) and TuCasa (Playwright) repairs.
"""
import asyncio
import logging
import traceback
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('overnight_run.log', mode='a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


async def run_plusval():
    """Run Plusval repair (requests-based - no browser needed)."""
    logger.info("="*50)
    logger.info("STARTING: Plusval Repair (Requests)")
    logger.info("="*50)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.plusval import PlusvalScraper

    scraper = PlusvalScraper(headless=True)

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('plusval')

    props = session.query(Property).filter(Property.source_site == 'plusval').all()
    logger.info(f"Plusval: {len(props)} properties")

    cnt, errs = 0, 0
    for i, p in enumerate(props):
        try:
            data = await scraper.scrape_property(p.source_url)
            if data and data.get('title'):
                data['source_url'] = p.source_url
                prop, action = service.save_or_update(session=session, source_url=p.source_url, data=data)
                cnt += 1
                if cnt % 25 == 0:
                    session.commit()
                    logger.info(f"Plusval: {cnt}/{len(props)} updated")
            await asyncio.sleep(0.3)  # Faster since no browser
        except Exception as e:
            logger.debug(f"Error: {e}")
            errs += 1
    session.commit()
    logger.info(f"Plusval DONE: {cnt} updated, {errs} errors")


async def run_tucasa():
    """Run TuCasa repair (Playwright)."""
    logger.info("="*50)
    logger.info("STARTING: TuCasa Repair (Playwright)")
    logger.info("="*50)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.tucasard import TuCasaRDScraper

    scraper = TuCasaRDScraper(headless=True)
    await scraper.start_browser()

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('tucasard')

    props = session.query(Property).filter(Property.source_site == 'tucasard').all()
    logger.info(f"TuCasa: {len(props)} properties")

    cnt, errs = 0, 0
    for i, p in enumerate(props):
        try:
            data = await scraper.scrape_property(p.source_url)
            if data and data.get('title'):
                data['source_url'] = p.source_url
                prop, action = service.save_or_update(session=session, source_url=p.source_url, data=data)
                cnt += 1
                if cnt % 25 == 0:
                    session.commit()
                    logger.info(f"TuCasa: {cnt}/{len(props)} updated")
            await asyncio.sleep(1)
        except Exception as e:
            logger.debug(f"Error: {e}")
            errs += 1
    session.commit()
    await scraper.close_browser()
    logger.info(f"TuCasa DONE: {cnt} updated, {errs} errors")


async def main():
    """Run Plusval and TuCasa repairs."""
    start = datetime.now()
    logger.info("="*60)
    logger.info("PLUSVAL + TUCASA RUN: " + start.strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("="*60)

    # Run Plusval (requests-based)
    try:
        await run_plusval()
    except Exception as e:
        logger.error(f"Plusval FAILED: {e}")
        logger.error(traceback.format_exc())

    # Run TuCasa (Playwright)
    try:
        await run_tucasa()
    except Exception as e:
        logger.error(f"TuCasa FAILED: {e}")
        logger.error(traceback.format_exc())

    end = datetime.now()
    duration = end - start
    logger.info("="*60)
    logger.info(f"PLUSVAL + TUCASA COMPLETE: {duration}")
    logger.info("="*60)


if __name__ == "__main__":
    asyncio.run(main())
