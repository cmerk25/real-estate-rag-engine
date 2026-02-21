"""
MASTER SCRIPT: Run all repair scrapers + download images
Runs overnight without stopping.
"""
import asyncio
import logging
import sys
import time
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('overnight_run.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


async def run_remax():
    """Run RemaxRD repair."""
    logger.info("="*50)
    logger.info("STARTING: RemaxRD Repair")
    logger.info("="*50)
    
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.remaxrd import RemaxRDScraper
    
    remax = RemaxRDScraper()
    await remax.start_client()
    
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('remaxrd')
    
    props = session.query(Property).filter(Property.source_site == 'remaxrd').all()
    logger.info(f"RemaxRD: {len(props)} properties")
    
    cnt, errs = 0, 0
    for i, p in enumerate(props):
        if p.source_id and p.source_id.isdigit():
            try:
                detail = await remax.get_property_detail(int(p.source_id))
                if detail:
                    try:
                        remax.save_property(detail, detail, session, service)
                        cnt += 1
                        if cnt % 50 == 0:
                            session.commit()
                            logger.info(f"RemaxRD: {cnt}/{len(props)} updated")
                    except Exception as db_err:
                        session.rollback()
                        errs += 1
            except:
                errs += 1
    session.commit()
    await remax.close_client()
    logger.info(f"RemaxRD DONE: {cnt} updated, {errs} errors")


async def run_mudate():
    """Run Mudate repair (Playwright)."""
    logger.info("="*50)
    logger.info("STARTING: Mudate Repair (Playwright)")
    logger.info("="*50)
    
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.mudate import MudateScraper
    
    scraper = MudateScraper(headless=True)
    await scraper.start_browser()
    
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('mudate')
    
    props = session.query(Property).filter(Property.source_site == 'mudate').all()
    logger.info(f"Mudate: {len(props)} properties")
    
    cnt, errs = 0, 0
    for i, p in enumerate(props):
        try:
            data = await scraper.scrape_property(p.source_url)
            if data and data.get('title'):
                try:
                    scraper.save_property(data, session, service)
                    cnt += 1
                    if cnt % 25 == 0:
                        session.commit()
                        logger.info(f"Mudate: {cnt}/{len(props)} updated")
                except:
                    session.rollback()
                    errs += 1
            await asyncio.sleep(1)
        except:
            errs += 1
    session.commit()
    await scraper.close_browser()
    logger.info(f"Mudate DONE: {cnt} updated, {errs} errors")


async def run_plusval():
    """Run Plusval repair (requests-based)."""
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
            await asyncio.sleep(0.5)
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


async def run_grupal():
    """Run Grupal repair (Playwright)."""
    logger.info("="*50)
    logger.info("STARTING: Grupal Repair (Playwright)")
    logger.info("="*50)
    
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.grupal import GrupalScraper
    
    scraper = GrupalScraper(headless=True)
    await scraper.start_browser()
    
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('inmobiliariagrupal')
    
    props = session.query(Property).filter(Property.source_site == 'inmobiliariagrupal').all()
    logger.info(f"Grupal: {len(props)} properties")
    
    cnt, errs = 0, 0
    for i, p in enumerate(props):
        try:
            data = await scraper.parse(p.source_url)
            if data and data.get('title'):
                prop, action = service.save_or_update(session=session, source_url=p.source_url, data=data)
                cnt += 1
                if cnt % 10 == 0:
                    session.commit()
                    logger.info(f"Grupal: {cnt}/{len(props)} updated")
            await asyncio.sleep(1.5)
        except:
            errs += 1
    session.commit()
    await scraper.close_browser()
    logger.info(f"Grupal DONE: {cnt} updated, {errs} errors")


async def run_supercasas():
    """Run Supercasas repair (Selenium)."""
    logger.info("="*50)
    logger.info("STARTING: Supercasas Repair (Selenium)")
    logger.info("="*50)

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService
    from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

    scraper = SuperCasasSeleniumScraper(headless=True)
    scraper.start_browser()

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    service = UpdateService('supercasas')

    props = session.query(Property).filter(Property.source_site == 'supercasas').all()
    logger.info(f"Supercasas: {len(props)} properties")

    cnt, errs = 0, 0
    for i, p in enumerate(props):
        try:
            data = scraper.parse(p.source_url)
            if data and data.get('title'):
                data['source_url'] = p.source_url
                prop, action = service.save_or_update(session=session, source_url=p.source_url, data=data)
                cnt += 1
                if cnt % 10 == 0:
                    session.commit()
                    logger.info(f"Supercasas: {cnt}/{len(props)} updated")
            await asyncio.sleep(2)  # Longer delay for Selenium
        except Exception as e:
            logger.debug(f"Error on {p.source_url}: {e}")
            errs += 1
    session.commit()
    scraper.close_browser()
    logger.info(f"Supercasas DONE: {cnt} updated, {errs} errors")


async def download_all_images():
    """Download images for all properties."""
    logger.info("="*50)
    logger.info("STARTING: Image Downloads")
    logger.info("="*50)
    
    import httpx
    import json
    from pathlib import Path
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.database import DATABASE_URL
    from core.models import Property
    
    IMAGES_PATH = Path(__file__).parent / "property_images"
    
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    
    props = session.query(Property).filter(Property.image_urls.isnot(None)).all()
    logger.info(f"Images: {len(props)} properties to process")
    
    client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
    cnt, skipped = 0, 0
    
    for i, prop in enumerate(props):
        if not prop.source_id:
            continue
            
        folder = IMAGES_PATH / prop.source_site / prop.source_id
        if (folder / "thumbnail.jpg").exists():
            skipped += 1
            continue
            
        folder.mkdir(parents=True, exist_ok=True)
        
        urls = prop.image_urls
        if isinstance(urls, str):
            try:
                urls = json.loads(urls)
            except:
                continue
        
        if urls:
            # Download thumbnail
            try:
                resp = await client.get(urls[0])
                if resp.status_code == 200:
                    ext = ".jpg"
                    if ".png" in urls[0].lower(): ext = ".png"
                    elif ".webp" in urls[0].lower(): ext = ".webp"
                    (folder / f"thumbnail{ext}").write_bytes(resp.content)
            except:
                pass
            
            # Download gallery
            for j, url in enumerate(urls):
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        ext = ".jpg"
                        if ".png" in url.lower(): ext = ".png"
                        elif ".webp" in url.lower(): ext = ".webp"
                        (folder / f"{str(j+1).zfill(3)}{ext}").write_bytes(resp.content)
                except:
                    pass
            cnt += 1
            
        if (i + 1) % 100 == 0:
            logger.info(f"Images: {i+1}/{len(props)} | Downloaded: {cnt} | Skipped: {skipped}")
    
    await client.aclose()
    logger.info(f"Images DONE: {cnt} downloaded, {skipped} skipped")


async def main():
    """Run everything in sequence."""
    start = datetime.now()
    logger.info("="*60)
    logger.info("OVERNIGHT RUN STARTED: " + start.strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("="*60)
    
    # Run all repairs
    await run_remax()
    await run_mudate()
    await run_plusval()
    await run_tucasa()
    await run_grupal()
    await run_supercasas()

    # Download images
    await download_all_images()
    
    end = datetime.now()
    duration = end - start
    logger.info("="*60)
    logger.info(f"OVERNIGHT RUN COMPLETE: {duration}")
    logger.info("="*60)


if __name__ == "__main__":
    asyncio.run(main())
