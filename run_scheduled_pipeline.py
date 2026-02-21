"""
Scheduled Pipeline Orchestrator
Re-scrapes all 7 sources, detects price changes, logs results.
Designed for weekly execution via Windows Task Scheduler.

Usage:
  python run_scheduled_pipeline.py                  # Run all sources
  python run_scheduled_pipeline.py --pages 3        # Custom page limit
  python run_scheduled_pipeline.py --source mrhome  # Single source
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

sys.path.insert(0, '.')

import asyncio
import logging
import time
import argparse
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from core.models import Property, PriceHistory, ListingType
from core.database import DATABASE_URL
from services.update_service import UpdateService

# Scraper imports
from scrapers.sites.mrhome import MrHomeScraper
from scrapers.sites.mudate import MudateScraper
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.grupal import GrupalScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

# Logging setup
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "scheduled_runs.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline")

SITES = [
    ('remaxrd',             RemaxRDScraper),
    ('plusval',              PlusvalScraper),
    ('mrhome',              MrHomeScraper),
    ('tucasard',            TuCasaRDScraper),
    ('mudate',              MudateScraper),
    ('supercasas',          SuperCasasSeleniumScraper),
    ('inmobiliariagrupal',  GrupalScraper),
]


async def update_site(site_name, scraper_class, max_pages):
    """Run update-mode scrape for a single site (same pattern as run_updates.py)."""
    logger.info(f"Starting {site_name} (max_pages={max_pages})")
    start = time.time()

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        properties = session.query(Property).filter(Property.source_site == site_name).all()
        logger.info(f"  {len(properties)} existing properties to check")

        if not properties:
            logger.info(f"  No properties for {site_name}, skipping")
            return {"site": site_name, "status": "skipped", "updated": 0, "errors": 0}

        scraper = scraper_class()
        if hasattr(scraper, 'start_browser'):
            await scraper.start_browser()
        elif hasattr(scraper, 'start_client'):
            await scraper.start_client()

        update_service = UpdateService(site_name)
        updated = 0
        errors = 0

        for i, prop in enumerate(properties):
            if i % 50 == 0 and i > 0:
                logger.info(f"  [{i}/{len(properties)}] {site_name}...")
                session.commit()

            try:
                data = None

                if site_name == 'remaxrd' and prop.source_id and prop.source_id.isdigit():
                    detail = await scraper.get_property_detail(int(prop.source_id))
                    if detail:
                        scraper.save_property(detail, detail, session, update_service)
                        updated += 1
                        continue

                if hasattr(scraper, 'scrape_property'):
                    data = await scraper.scrape_property(prop.source_url)
                elif hasattr(scraper, 'parse'):
                    if site_name == 'supercasas':
                        l_type = 'rent' if prop.listing_type in (ListingType.RENT, 'rent') else 'sale'
                        data = await scraper.parse(prop.source_url, l_type)
                    else:
                        data = await scraper.parse(prop.source_url)

                if data:
                    import inspect
                    if callable(getattr(scraper, 'save_property', None)):
                        sig = inspect.signature(scraper.save_property)
                        params = sig.parameters
                        if 'session' in params and 'update_service' in params:
                            scraper.save_property(data, session, update_service)
                        elif 'session' in params:
                            scraper.save_property(data, session)
                        else:
                            scraper.save_property(data)
                        updated += 1
                else:
                    errors += 1

            except Exception as e:
                errors += 1

        session.commit()
        elapsed = time.time() - start

        logger.info(f"  Finished {site_name}: {updated} updated, {errors} errors ({elapsed:.0f}s)")
        return {"site": site_name, "status": "ok", "updated": updated, "errors": errors, "time": elapsed}

    except Exception as e:
        logger.error(f"  Critical error for {site_name}: {e}")
        return {"site": site_name, "status": "failed", "error": str(e)}
    finally:
        if 'scraper' in locals():
            if hasattr(scraper, 'close_browser'):
                await scraper.close_browser()
            elif hasattr(scraper, 'close_client'):
                await scraper.close_client()
        session.close()


def log_summary():
    """Log price changes and database summary."""
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        total = session.query(Property).count()
        active = session.query(Property).filter(Property.status == 'available').count()

        # Price changes in last 7 days
        from datetime import timedelta
        week_ago = datetime.utcnow() - timedelta(days=7)
        changes = session.query(PriceHistory).filter(PriceHistory.changed_at >= week_ago).count()
        drops = session.query(PriceHistory).filter(
            PriceHistory.changed_at >= week_ago,
            PriceHistory.change_percent < 0
        ).count()

        # By source
        source_counts = session.query(
            Property.source_site, func.count(Property.id)
        ).group_by(Property.source_site).all()

        logger.info("--- DATABASE SUMMARY ---")
        logger.info(f"  Total: {total:,} | Active: {active:,}")
        logger.info(f"  Price changes (7d): {changes} (drops: {drops})")
        for src, cnt in sorted(source_counts, key=lambda x: -x[1]):
            logger.info(f"    {src}: {cnt:,}")

    finally:
        session.close()


async def main(max_pages=5, source_filter=None):
    start_time = datetime.now()

    logger.info("=" * 60)
    logger.info(f"SCHEDULED PIPELINE START: {start_time.strftime('%Y-%m-%d %H:%M')}")
    logger.info(f"Pages per source: {max_pages}")
    logger.info("=" * 60)

    sites = SITES
    if source_filter:
        sites = [(n, c) for n, c in sites if n == source_filter]
        if not sites:
            logger.error(f"Source '{source_filter}' not found")
            return

    results = []
    for site_name, scraper_class in sites:
        logger.info(f"\n--- {site_name.upper()} ---")
        result = await update_site(site_name, scraper_class, max_pages)
        results.append(result)

    # Summary
    logger.info("\n--- SCRAPE RESULTS ---")
    for r in results:
        status = r.get('status', '?')
        updated = r.get('updated', 0)
        errors = r.get('errors', 0)
        t = r.get('time', 0)
        logger.info(f"  {r['site']:<22} {status:>8} | updated: {updated} | errors: {errors} | {t:.0f}s")

    log_summary()

    elapsed = (datetime.now() - start_time).total_seconds()
    logger.info(f"\nPIPELINE COMPLETE in {elapsed:.0f}s ({elapsed/60:.1f} min)")
    logger.info("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scheduled Pipeline Orchestrator")
    parser.add_argument("--pages", type=int, default=5, help="Max pages per source (default: 5)")
    parser.add_argument("--source", type=str, help="Only update this source")
    args = parser.parse_args()

    asyncio.run(main(max_pages=args.pages, source_filter=args.source))
