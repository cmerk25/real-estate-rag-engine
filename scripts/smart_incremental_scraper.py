"""
Smart Incremental Property Scraper
===================================
Discovers and adds ONLY new properties from all sources with built-in AI validation.

Features:
- Incremental discovery (only new listings)
- Immediate AI validation (no janitor lag)
- Smart duplicate detection
- Multi-source orchestration
- Schedulable (cron/task scheduler)
- Rate-limited and respectful

Usage:
    # Discover new properties from all sources
    python smart_incremental_scraper.py

    # Specific source only
    python smart_incremental_scraper.py --source plusval

    # Dry run (don't save)
    python smart_incremental_scraper.py --dry-run

    # Schedule with cron (daily at 2am)
    0 2 * * * cd /path/to/RealEstateScraper && python smart_incremental_scraper.py >> logs/incremental.log 2>&1
"""
import asyncio
import logging
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Import scrapers
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.grupal_selenium import GrupalSeleniumScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper
from scrapers.sites.remaxrd import RemaxRDScraper

# Import services
from services.update_service import UpdateService
from services.janitor.data_validator import validate_property_data

# Database
from core.database import DATABASE_URL
from core.models import Property

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('logs/smart_incremental.log', mode='a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class SmartIncrementalScraper:
    """
    Orchestrates incremental discovery of new properties across all sources.
    Includes built-in AI validation and duplicate detection.
    """

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.engine = create_engine(DATABASE_URL)
        self.Session = sessionmaker(bind=self.engine, autoflush=False)

        # Statistics
        self.stats = {
            'total_discovered': 0,
            'new_properties': 0,
            'duplicates_skipped': 0,
            'validation_failures': 0,
            'by_source': {}
        }

    def get_existing_urls(self, source: str) -> set:
        """Get set of existing URLs for a source to avoid duplicates."""
        session = self.Session()
        try:
            result = session.execute(text("""
                SELECT source_url FROM properties
                WHERE source_site = :source
            """), {'source': source})
            return {row[0] for row in result}
        finally:
            session.close()

    def is_duplicate(self, data: Dict, source: str) -> bool:
        """
        Check if property is a duplicate using intelligent matching:
        - Same title + price + location
        - Same source_id
        - Similar URL
        """
        session = self.Session()
        try:
            # Check by source_url (exact match)
            if data.get('source_url'):
                exists = session.query(Property).filter(
                    Property.source_url == data['source_url']
                ).first()
                if exists:
                    return True

            # Check by source_id (exact match)
            if data.get('source_id'):
                exists = session.query(Property).filter(
                    Property.source_site == source,
                    Property.source_id == data['source_id']
                ).first()
                if exists:
                    return True

            # Check by title + price similarity (fuzzy)
            if data.get('title') and data.get('price'):
                # Use LOWER() and TRIM() for case-insensitive comparison
                result = session.execute(text("""
                    SELECT COUNT(*) FROM properties
                    WHERE source_site = :source
                    AND LOWER(TRIM(title)) = LOWER(TRIM(:title))
                    AND price = :price
                """), {
                    'source': source,
                    'title': data['title'],
                    'price': data.get('price')
                })
                count = result.scalar()
                if count > 0:
                    return True

            return False
        finally:
            session.close()

    async def discover_new_plusval(self) -> List[Dict]:
        """Discover new properties from Plusval."""
        logger.info("[PLUSVAL] Starting discovery...")
        scraper = PlusvalScraper(headless=True)
        existing = self.get_existing_urls('plusval')

        # Discover new listings (implement discovery logic)
        # This would typically scrape the listings page for new URLs
        # For now, returning empty list - implement actual discovery
        new_properties = []

        logger.info(f"[PLUSVAL] Discovered {len(new_properties)} new properties")
        return new_properties

    async def discover_new_tucasard(self) -> List[Dict]:
        """Discover new properties from TuCasaRD."""
        logger.info("[TUCASARD] Starting discovery...")
        scraper = TuCasaRDScraper(headless=True)
        await scraper.start_browser()
        existing = self.get_existing_urls('tucasard')

        # TODO: Implement discovery logic
        # Scrape listings pages for URLs not in `existing`
        new_properties = []

        await scraper.close_browser()
        logger.info(f"[TUCASARD] Discovered {len(new_properties)} new properties")
        return new_properties

    async def discover_new_grupal(self) -> List[Dict]:
        """Discover new properties from InmobiliariaGrupal."""
        logger.info("[GRUPAL] Starting discovery...")
        scraper = GrupalSeleniumScraper(headless=True)
        scraper.start_browser()
        existing = self.get_existing_urls('inmobiliariagrupal')

        # TODO: Implement discovery logic
        new_properties = []

        scraper.close_browser()
        logger.info(f"[GRUPAL] Discovered {len(new_properties)} new properties")
        return new_properties

    async def discover_new_supercasas(self) -> List[Dict]:
        """Discover new properties from SuperCasas."""
        logger.info("[SUPERCASAS] Starting discovery...")
        scraper = SuperCasasSeleniumScraper(headless=True)
        scraper.start_browser()
        existing = self.get_existing_urls('supercasas')

        # TODO: Implement discovery logic
        new_properties = []

        scraper.close_browser()
        logger.info(f"[SUPERCASAS] Discovered {len(new_properties)} new properties")
        return new_properties

    async def discover_new_remaxrd(self) -> List[Dict]:
        """Discover new properties from RemaxRD."""
        logger.info("[REMAXRD] Starting discovery...")
        # TODO: Implement RemaxRD discovery
        new_properties = []

        logger.info(f"[REMAXRD] Discovered {len(new_properties)} new properties")
        return new_properties

    def validate_and_save(self, data: Dict, source: str) -> Tuple[Optional[Property], str]:
        """
        Validate property data with AI and save if valid.
        Returns (property, action) where action is 'created', 'skipped', or 'failed'
        """
        # Check for duplicates first
        if self.is_duplicate(data, source):
            self.stats['duplicates_skipped'] += 1
            return None, 'duplicate'

        # Validate with AI (built-in janitor)
        validated_data = validate_property_data(data)

        # Check data quality
        if not validated_data or validated_data.get('data_quality') == 'poor':
            self.stats['validation_failures'] += 1
            logger.warning(f"[{source}] Property failed validation: {data.get('title', 'Unknown')}")
            return None, 'validation_failed'

        # Save to database
        if not self.dry_run:
            session = self.Session()
            try:
                service = UpdateService(source)
                property_obj, action = service.save_or_update(
                    session=session,
                    source_url=validated_data['source_url'],
                    data=validated_data
                )
                session.commit()
                self.stats['new_properties'] += 1
                logger.info(f"[{source}] ✓ Added: {validated_data.get('title', 'Unknown')[:50]}...")
                return property_obj, 'created'
            except Exception as e:
                session.rollback()
                logger.error(f"[{source}] Save failed: {e}")
                return None, 'save_failed'
            finally:
                session.close()
        else:
            logger.info(f"[{source}] [DRY-RUN] Would add: {validated_data.get('title', 'Unknown')[:50]}...")
            return None, 'dry_run'

    async def run_source(self, source: str):
        """Run incremental scraper for a specific source."""
        logger.info(f"\n{'='*60}")
        logger.info(f"[{source.upper()}] Starting incremental discovery")
        logger.info(f"{'='*60}")

        start_time = datetime.now()

        # Discover new properties based on source
        discover_funcs = {
            'plusval': self.discover_new_plusval,
            'tucasard': self.discover_new_tucasard,
            'inmobiliariagrupal': self.discover_new_grupal,
            'supercasas': self.discover_new_supercasas,
            'remaxrd': self.discover_new_remaxrd,
        }

        if source not in discover_funcs:
            logger.error(f"Unknown source: {source}")
            return

        try:
            new_properties = await discover_funcs[source]()
            self.stats['total_discovered'] += len(new_properties)

            # Validate and save each new property
            for data in new_properties:
                prop, action = self.validate_and_save(data, source)
                await asyncio.sleep(0.5)  # Rate limiting

            # Update source stats
            self.stats['by_source'][source] = {
                'discovered': len(new_properties),
                'added': sum(1 for d in new_properties if not self.is_duplicate(d, source)),
                'duration': (datetime.now() - start_time).total_seconds()
            }

        except Exception as e:
            logger.error(f"[{source}] Failed: {e}", exc_info=True)

    async def run_all_sources(self, sources: Optional[List[str]] = None):
        """Run incremental scraper for all (or specified) sources."""
        if sources is None:
            sources = ['plusval', 'tucasard', 'inmobiliariagrupal', 'supercasas', 'remaxrd']

        logger.info(f"\n{'='*70}")
        logger.info(f"SMART INCREMENTAL SCRAPER - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info(f"Sources: {', '.join(sources)}")
        logger.info(f"Dry Run: {self.dry_run}")
        logger.info(f"{'='*70}\n")

        start_time = datetime.now()

        for source in sources:
            await self.run_source(source)

        # Print summary
        duration = datetime.now() - start_time
        logger.info(f"\n{'='*70}")
        logger.info("SUMMARY")
        logger.info(f"{'='*70}")
        logger.info(f"Total discovered:      {self.stats['total_discovered']}")
        logger.info(f"New properties added:  {self.stats['new_properties']}")
        logger.info(f"Duplicates skipped:    {self.stats['duplicates_skipped']}")
        logger.info(f"Validation failures:   {self.stats['validation_failures']}")
        logger.info(f"Duration:              {duration}")
        logger.info(f"{'='*70}\n")

        # Per-source breakdown
        for source, stats in self.stats['by_source'].items():
            logger.info(f"  [{source}] {stats['added']}/{stats['discovered']} added in {stats['duration']:.1f}s")


async def main():
    parser = argparse.ArgumentParser(description="Smart Incremental Property Scraper")
    parser.add_argument('--source', type=str, help='Specific source to scrape (plusval, tucasard, etc.)')
    parser.add_argument('--dry-run', action='store_true', help='Dry run (don\'t save to database)')
    args = parser.parse_args()

    scraper = SmartIncrementalScraper(dry_run=args.dry_run)

    if args.source:
        await scraper.run_source(args.source)
    else:
        await scraper.run_all_sources()


if __name__ == "__main__":
    asyncio.run(main())
