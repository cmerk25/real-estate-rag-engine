"""
Smart Property Repair Script
=============================
Re-scrapes properties with missing critical data (images, price, beds, baths, location).

Features:
- Targets only properties with incomplete data (or ALL with --force)
- Uses original source_url to re-scrape
- Source-specific scraper selection
- AI validation on repair (Gemini or Groq)
- Batch processing for speed (Groq only)
- Resume capability (auto-saves progress)
- Safe (doesn't delete, only updates)

Usage:
    # Repair all incomplete properties
    python smart_repair.py

    # Force re-validate ALL properties (not just incomplete)
    python smart_repair.py --force

    # Use Groq for faster processing with batch concurrency
    python smart_repair.py --use-groq --groq-api-key gsk_xxx --batch-size 10

    # Repair specific source only
    python smart_repair.py --source supercasas

    # Limit repairs (for testing)
    python smart_repair.py --limit 100

    # Dry run (show what would be repaired)
    python smart_repair.py --dry-run

    # Check status before repair
    python audit_completeness.py
"""
import asyncio
import logging
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Set
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import json

# Import scrapers
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.grupal_selenium import GrupalSeleniumScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.mrhome import MrHomeScraper
from scrapers.sites.mudate import MudateScraper

# Import services
from services.janitor.data_validator import validate_property_with_ai
from services.janitor.groq_validator import validate_property_with_groq, estimate_groq_cost

# Database
from core.database import DATABASE_URL
# from core.models import Property  # Not needed for repair

from pathlib import Path

# Ensure logs directory exists
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'smart_repair.log', mode='a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class SmartRepair:
    """
    Intelligently repairs properties with missing data by re-scraping from source_url.
    """

    def __init__(self, dry_run: bool = False, resume_file: str = "repair_progress.json", use_groq: bool = False, groq_api_key: str = None, batch_size: int = 1, force_all: bool = False):
        self.dry_run = dry_run
        self.force_all = force_all
        self.engine = create_engine(DATABASE_URL)
        self.Session = sessionmaker(bind=self.engine, autoflush=False)

        # AI provider configuration
        self.use_groq = use_groq
        self.groq_api_key = groq_api_key
        self.batch_size = batch_size

        # Resume capability
        self.resume_file = Path(__file__).parent / 'logs' / resume_file
        self.processed_ids: Set[int] = self._load_progress()

        # Statistics
        self.stats = {
            'total_incomplete': 0,
            'attempted_repairs': 0,
            'successful_repairs': 0,
            'failed_repairs': 0,
            'skipped_already_processed': 0,
            'by_source': {}
        }

        # Scraper instances (lazy initialization)
        self._scrapers = {}

    def _load_progress(self) -> Set[int]:
        """Load already-processed property IDs from resume file."""
        if self.resume_file.exists():
            try:
                with open(self.resume_file, 'r') as f:
                    data = json.load(f)
                    processed = set(data.get('processed_ids', []))
                    if processed:
                        logger.info(f"[RESUME] Loaded {len(processed)} already-processed properties")
                    return processed
            except Exception as e:
                logger.warning(f"[RESUME] Failed to load progress file: {e}")
        return set()

    def _save_progress(self, property_id: int):
        """Save processed property ID to resume file."""
        if self.dry_run:
            return

        self.processed_ids.add(property_id)

        try:
            # Save every 10 properties to avoid excessive I/O
            if len(self.processed_ids) % 10 == 0:
                with open(self.resume_file, 'w') as f:
                    json.dump({
                        'processed_ids': list(self.processed_ids),
                        'last_updated': datetime.now().isoformat(),
                        'total_processed': len(self.processed_ids)
                    }, f, indent=2)
        except Exception as e:
            logger.warning(f"[RESUME] Failed to save progress: {e}")

    def get_scraper(self, source_site: str):
        """Get or create scraper instance for a source."""
        if source_site in self._scrapers:
            return self._scrapers[source_site]

        scraper_map = {
            'plusval': PlusvalScraper,
            'tucasard': TuCasaRDScraper,
            'inmobiliariagrupal': GrupalSeleniumScraper,
            'supercasas': SuperCasasSeleniumScraper,
            'remaxrd': RemaxRDScraper,
            'mrhome': MrHomeScraper,
            'mudate': MudateScraper
        }

        scraper_class = scraper_map.get(source_site.lower())
        if not scraper_class:
            logger.warning(f"No scraper found for source: {source_site}")
            return None

        self._scrapers[source_site] = scraper_class()
        return self._scrapers[source_site]

    def get_incomplete_properties(self, source_filter: Optional[str] = None, limit: Optional[int] = None, offset: int = 0) -> List[Dict]:
        """
        Query database for properties with missing critical data.
        If force_all is True, returns ALL available properties regardless of completeness.

        Criteria for "incomplete" (when force_all=False):
        - Missing images (NULL, '[]', or length <= 5)
        - Missing price (NULL or <= 0)
        - Missing bedrooms (NULL or <= 0)
        - Missing bathrooms (NULL or <= 0)
        - Missing location (both city and sector empty)
        """
        with self.engine.connect() as conn:
            query = """
                SELECT
                    id,
                    source_site,
                    source_url,
                    title,
                    image_urls,
                    price,
                    bedrooms,
                    bathrooms,
                    city,
                    sector
                FROM properties
                WHERE status = 'available'
                AND source_url IS NOT NULL AND source_url != ''
            """

            # Only add incomplete criteria if NOT in force_all mode
            if not self.force_all:
                query += """
                AND (
                    image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5
                    OR price IS NULL OR price <= 0
                    OR bedrooms IS NULL OR bedrooms <= 0
                    OR bathrooms IS NULL OR bathrooms <= 0
                    OR (city IS NULL OR city = '') AND (sector IS NULL OR sector = '')
                )
                """

            if source_filter:
                query += f" AND source_site = '{source_filter}'"

            query += " ORDER BY source_site, id"

            if offset > 0:
                query += f" OFFSET {offset}"

            if limit:
                query += f" LIMIT {limit}"

            result = conn.execute(text(query))
            return [dict(row._mapping) for row in result]

    def identify_missing_fields(self, prop: Dict) -> List[str]:
        """Identify which fields are missing for a property."""
        missing = []

        # Check images
        imgs = prop.get('image_urls')
        if not imgs or imgs in ['[]', 'null'] or len(imgs) <= 5:
            missing.append('images')

        # Check price
        if not prop.get('price') or prop['price'] <= 0:
            missing.append('price')

        # Check bedrooms
        if not prop.get('bedrooms') or prop['bedrooms'] <= 0:
            missing.append('bedrooms')

        # Check bathrooms
        if not prop.get('bathrooms') or prop['bathrooms'] <= 0:
            missing.append('bathrooms')

        # Check location
        if (not prop.get('city') or prop['city'] == '') and (not prop.get('sector') or prop['sector'] == ''):
            missing.append('location')

        return missing

    async def repair_property(self, prop: Dict) -> bool:
        """
        Re-scrape a single property from its source_url and update database.
        Returns True if successful, False otherwise.
        """
        prop_id = prop['id']
        source_site = prop['source_site']
        source_url = prop['source_url']
        missing_fields = self.identify_missing_fields(prop)

        logger.info(f"[{prop_id}] Repairing {source_site} property (missing: {', '.join(missing_fields)})")
        logger.info(f"  URL: {source_url}")

        if self.dry_run:
            logger.info(f"  [DRY RUN] Would re-scrape this property")
            return False

        # Get appropriate scraper
        scraper = self.get_scraper(source_site)
        if not scraper:
            logger.error(f"  [SKIP] No scraper available for {source_site}")
            return False

        try:
            # Re-scrape the property
            logger.info(f"  Re-scraping from source...")

            # Different scrapers have different methods
            if hasattr(scraper, 'scrape_single_url'):
                # For scrapers with single URL method
                repaired_data = await scraper.scrape_single_url(source_url)
            elif hasattr(scraper, 'scrape_property'):
                # For scrapers with scrape_property method
                repaired_data = scraper.scrape_property(source_url)
            else:
                logger.error(f"  [SKIP] Scraper {source_site} doesn't support single URL scraping")
                return False

            if not repaired_data:
                logger.warning(f"  [FAIL] Re-scrape returned no data")
                return False

            # AI validation
            if self.use_groq and self.groq_api_key:
                logger.info(f"  Validating with Groq AI (llama-3.1-8b)...")
                validated_data = validate_property_with_groq(repaired_data, self.groq_api_key, model="llama-3.1-8b-instant")
            else:
                logger.info(f"  Validating with Gemini AI...")
                validated_data = validate_property_with_ai(repaired_data)

            if not validated_data:
                logger.warning(f"  [FAIL] AI validation failed")
                return False

            # Update database
            logger.info(f"  Updating database...")
            with self.engine.connect() as conn:
                # Build update query for only missing fields
                updates = []
                params = {'prop_id': prop_id}

                # Update images if missing
                if 'images' in missing_fields and validated_data.get('image_urls'):
                    updates.append("image_urls = :image_urls")
                    params['image_urls'] = json.dumps(validated_data['image_urls'])

                # Update price if missing
                if 'price' in missing_fields and validated_data.get('price'):
                    updates.append("price = :price")
                    params['price'] = validated_data['price']
                    if validated_data.get('price_currency'):
                        updates.append("price_currency = :price_currency")
                        params['price_currency'] = validated_data['price_currency']

                # Update bedrooms if missing
                if 'bedrooms' in missing_fields and validated_data.get('bedrooms'):
                    updates.append("bedrooms = :bedrooms")
                    params['bedrooms'] = validated_data['bedrooms']

                # Update bathrooms if missing
                if 'bathrooms' in missing_fields and validated_data.get('bathrooms'):
                    updates.append("bathrooms = :bathrooms")
                    params['bathrooms'] = validated_data['bathrooms']

                # Update location if missing
                if 'location' in missing_fields:
                    if validated_data.get('city'):
                        updates.append("city = :city")
                        params['city'] = validated_data['city']
                    if validated_data.get('sector'):
                        updates.append("sector = :sector")
                        params['sector'] = validated_data['sector']

                # Update data_status to ready
                updates.append("data_status = 'ready'")
                updates.append("updated_at = CURRENT_TIMESTAMP")

                if updates:
                    update_sql = f"UPDATE properties SET {', '.join(updates)} WHERE id = :prop_id"
                    conn.execute(text(update_sql), params)
                    conn.commit()

                    logger.info(f"  [OK] Successfully repaired property {prop_id}")
                    return True
                else:
                    logger.warning(f"  [SKIP] No valid updates to apply")
                    return False

        except Exception as e:
            logger.error(f"  [ERROR] Failed to repair property {prop_id}: {str(e)}")
            return False

    async def run(self, source_filter: Optional[str] = None, limit: Optional[int] = None, offset: int = 0):
        """
        Main execution flow:
        1. Query incomplete properties
        2. Re-scrape each one
        3. Validate with AI
        4. Update database
        """
        start_time = datetime.now()

        logger.info("=" * 70)
        logger.info("SMART PROPERTY REPAIR")
        logger.info("=" * 70)

        if self.force_all:
            logger.info("[FORCE MODE] Processing ALL properties (not just incomplete)")

        if self.use_groq:
            logger.info(f"AI Provider: Groq (llama-3.1-8b-instant)")
            if self.batch_size > 1:
                logger.info(f"Batch processing: {self.batch_size} concurrent properties")
            cost_estimate = estimate_groq_cost(19257, "llama-3.1-8b-instant")
            logger.info(f"Estimated cost: ${cost_estimate['total_cost_usd']} for all properties")
        else:
            logger.info(f"AI Provider: Gemini 2.0 Flash (free tier)")

        if self.dry_run:
            logger.info("[DRY RUN MODE - No changes will be made]")
        if source_filter:
            logger.info(f"Source filter: {source_filter}")
        if offset > 0:
            logger.info(f"Offset: {offset} properties (skip first {offset})")
        if limit:
            logger.info(f"Limit: {limit} properties")
        logger.info("")

        # Get properties to process
        if self.force_all:
            logger.info("Querying ALL available properties...")
        else:
            logger.info("Querying incomplete properties...")
        incomplete_props = self.get_incomplete_properties(source_filter, limit, offset)
        self.stats['total_incomplete'] = len(incomplete_props)

        if not incomplete_props:
            if self.force_all:
                logger.info("No properties found!")
            else:
                logger.info("No incomplete properties found!")
            return

        if self.force_all:
            logger.info(f"Found {len(incomplete_props)} properties to process")
        else:
            logger.info(f"Found {len(incomplete_props)} properties needing repair")

        # Group by source
        by_source = {}
        for prop in incomplete_props:
            src = prop['source_site']
            if src not in by_source:
                by_source[src] = []
            by_source[src].append(prop)

        logger.info("\nBreakdown by source:")
        for src, props in by_source.items():
            logger.info(f"  {src}: {len(props)} properties")
        logger.info("")

        # Filter out already processed properties
        properties_to_process = [
            (i + 1, prop) for i, prop in enumerate(incomplete_props)
            if prop['id'] not in self.processed_ids
        ]
        self.stats['skipped_already_processed'] = len(incomplete_props) - len(properties_to_process)

        if self.stats['skipped_already_processed'] > 0:
            logger.info(f"Skipping {self.stats['skipped_already_processed']} already-processed properties")

        if not properties_to_process:
            logger.info("All properties already processed!")
            return

        # Process properties in batches for concurrent execution
        if self.batch_size > 1 and self.use_groq:
            logger.info(f"\nProcessing in batches of {self.batch_size} (concurrent)...")

            # Split into batches
            for batch_start in range(0, len(properties_to_process), self.batch_size):
                batch = properties_to_process[batch_start:batch_start + self.batch_size]
                batch_num = (batch_start // self.batch_size) + 1
                total_batches = (len(properties_to_process) + self.batch_size - 1) // self.batch_size

                logger.info(f"\n[Batch {batch_num}/{total_batches}] Processing {len(batch)} properties concurrently...")

                # Create tasks for concurrent execution
                tasks = []
                for idx, prop in batch:
                    prop_id = prop['id']
                    logger.info(f"  [{idx}/{len(incomplete_props)}] Queuing property {prop_id}...")
                    self.stats['attempted_repairs'] += 1
                    tasks.append(self.repair_property(prop))

                # Execute batch concurrently
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Process results
                for (idx, prop), success in zip(batch, results):
                    prop_id = prop['id']

                    # Save progress
                    self._save_progress(prop_id)

                    # Handle exceptions
                    if isinstance(success, Exception):
                        logger.error(f"  [{idx}] Property {prop_id} failed with exception: {success}")
                        success = False

                    # Update stats
                    if success:
                        self.stats['successful_repairs'] += 1
                        src = prop['source_site']
                        if src not in self.stats['by_source']:
                            self.stats['by_source'][src] = {'success': 0, 'failed': 0}
                        self.stats['by_source'][src]['success'] += 1
                    else:
                        self.stats['failed_repairs'] += 1
                        src = prop['source_site']
                        if src not in self.stats['by_source']:
                            self.stats['by_source'][src] = {'success': 0, 'failed': 0}
                        self.stats['by_source'][src]['failed'] += 1

                logger.info(f"[Batch {batch_num}] Complete: {sum(1 for r in results if r and not isinstance(r, Exception))}/{len(batch)} successful")

                # Small delay between batches
                if batch_start + self.batch_size < len(properties_to_process):
                    await asyncio.sleep(1)
        else:
            # Sequential processing (original behavior)
            for idx, prop in properties_to_process:
                prop_id = prop['id']
                logger.info(f"\n[{idx}/{len(incomplete_props)}] Processing property {prop_id}...")

                self.stats['attempted_repairs'] += 1
                success = await self.repair_property(prop)

                # Save progress
                self._save_progress(prop_id)

                if success:
                    self.stats['successful_repairs'] += 1
                    src = prop['source_site']
                    if src not in self.stats['by_source']:
                        self.stats['by_source'][src] = {'success': 0, 'failed': 0}
                    self.stats['by_source'][src]['success'] += 1
                else:
                    self.stats['failed_repairs'] += 1
                    src = prop['source_site']
                    if src not in self.stats['by_source']:
                        self.stats['by_source'][src] = {'success': 0, 'failed': 0}
                    self.stats['by_source'][src]['failed'] += 1

                # Small delay between repairs
                await asyncio.sleep(2)

        # Final statistics
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds() / 60

        logger.info("\n" + "=" * 70)
        logger.info("REPAIR COMPLETE")
        logger.info("=" * 70)
        logger.info(f"Duration: {duration:.1f} minutes")
        logger.info(f"Total incomplete: {self.stats['total_incomplete']}")
        if self.stats['skipped_already_processed'] > 0:
            logger.info(f"Already processed (resumed): {self.stats['skipped_already_processed']}")
        logger.info(f"Attempted repairs: {self.stats['attempted_repairs']}")
        logger.info(f"Successful: {self.stats['successful_repairs']}")
        logger.info(f"Failed: {self.stats['failed_repairs']}")

        if self.stats['by_source']:
            logger.info("\nBreakdown by source:")
            for src, counts in self.stats['by_source'].items():
                logger.info(f"  {src}: {counts['success']} success, {counts['failed']} failed")

        # Final progress save
        if not self.dry_run and len(self.processed_ids) > 0:
            with open(self.resume_file, 'w') as f:
                json.dump({
                    'processed_ids': list(self.processed_ids),
                    'last_updated': datetime.now().isoformat(),
                    'total_processed': len(self.processed_ids),
                    'completed': self.stats['failed_repairs'] == 0
                }, f, indent=2)
            logger.info(f"\nProgress saved to: {self.resume_file}")
            logger.info("If interrupted, rerun to resume from where it stopped")

        logger.info("\nRun 'python audit_completeness.py' to verify repairs")
        logger.info("=" * 70)


async def main():
    parser = argparse.ArgumentParser(
        description="Smart Property Repair - Re-scrape properties with missing data"
    )
    parser.add_argument(
        "--source",
        type=str,
        help="Only repair properties from this source (e.g., 'supercasas')"
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of properties to repair (for testing)"
    )
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="Skip first N properties (for parallel processing)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be repaired without making changes"
    )
    parser.add_argument(
        "--clear-progress",
        action="store_true",
        help="Clear resume file and start fresh (ignores previous progress)"
    )
    parser.add_argument(
        "--resume-file",
        type=str,
        default="repair_progress.json",
        help="Resume file name (default: repair_progress.json)"
    )
    parser.add_argument(
        "--use-groq",
        action="store_true",
        help="Use Groq AI instead of Gemini (faster, ~$1 for all properties)"
    )
    parser.add_argument(
        "--groq-api-key",
        type=str,
        help="Groq API key (required if --use-groq)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help="Number of properties to process concurrently (Groq only, default: 1)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Process ALL properties regardless of completeness (force re-validation of everything)"
    )

    args = parser.parse_args()

    # Validate Groq arguments
    if args.use_groq and not args.groq_api_key:
        print("Error: --groq-api-key is required when using --use-groq")
        return

    # Handle clear progress flag
    if args.clear_progress:
        progress_file = Path(__file__).parent / 'logs' / args.resume_file
        if progress_file.exists():
            progress_file.unlink()
            print(f"Progress file cleared: {progress_file}")
        else:
            print("No progress file found to clear")
        return

    # Validate batch size
    batch_size = args.batch_size if args.use_groq else 1
    if batch_size > 1 and not args.use_groq:
        print("Warning: --batch-size only works with --use-groq, ignoring")
        batch_size = 1

    repairer = SmartRepair(
        dry_run=args.dry_run,
        resume_file=args.resume_file,
        use_groq=args.use_groq,
        groq_api_key=args.groq_api_key,
        batch_size=batch_size,
        force_all=args.force
    )
    await repairer.run(source_filter=args.source, limit=args.limit, offset=args.offset)


if __name__ == "__main__":
    asyncio.run(main())
