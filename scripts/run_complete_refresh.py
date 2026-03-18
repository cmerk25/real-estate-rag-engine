#!/usr/bin/env python3
"""
Complete Data Refresh Pipeline
1. Run ALL scrapers (RemaxRD, Mudate, MrHome, Plusval, TuCasa, Grupal, Supercasas)
2. Download images
3. Enrich ALL properties with metadata
"""
import asyncio
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('complete_refresh.log', mode='a'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def run_script(script_name, description):
    """Run a Python script and log results."""
    logger.info("="*60)
    logger.info(f"STARTING: {description}")
    logger.info(f"Script: {script_name}")
    logger.info("="*60)

    start = datetime.now()
    try:
        result = subprocess.run(
            [sys.executable, script_name],
            cwd=Path(__file__).parent,
            capture_output=False,
            text=True,
            timeout=7200  # 2 hour timeout per scraper
        )

        duration = datetime.now() - start
        if result.returncode == 0:
            logger.info(f"[SUCCESS] {description} completed in {duration}")
            return True
        else:
            logger.error(f"[FAILED] {description} failed with code {result.returncode}")
            return False
    except subprocess.TimeoutExpired:
        logger.error(f"[TIMEOUT] {description} exceeded 2 hour timeout")
        return False
    except Exception as e:
        logger.error(f"[ERROR] {description} failed: {e}")
        return False


async def main():
    """Run complete data refresh pipeline."""
    pipeline_start = datetime.now()

    logger.info("="*70)
    logger.info("COMPLETE DATA REFRESH PIPELINE")
    logger.info(f"Started: {pipeline_start.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*70)

    # Phase 1: Run all scrapers
    scrapers = [
        ("run_remaxrd.py", "RemaxRD Scraper (API-based, ~6k properties)"),
        ("run_mudate.py", "Mudate Scraper (Playwright, ~1.5k properties)"),
        ("run_mrhome.py", "MrHome Scraper (Playwright, ~1.6k properties)"),
        ("run_plusval_full.py", "Plusval Scraper (Requests, ~6.5k properties)"),
        ("run_tucasard.py", "TuCasa Scraper (Playwright, ~2k properties)"),
        ("run_grupal_selenium.py", "Grupal Scraper (Selenium, ~500 properties)"),
        ("run_supercasas.py", "Supercasas Scraper (Selenium, ~2k properties)"),
    ]

    logger.info("\n" + "="*70)
    logger.info("PHASE 1: SCRAPING NEW LISTINGS")
    logger.info("="*70)

    scraper_results = {}
    for script, description in scrapers:
        success = run_script(script, description)
        scraper_results[description] = success

        if not success:
            logger.warning(f"Continuing despite failure in {description}")

    # Phase 2: Download images
    logger.info("\n" + "="*70)
    logger.info("PHASE 2: DOWNLOADING IMAGES")
    logger.info("="*70)

    run_script("download_images.py", "Image Downloads (All Sources)")

    # Phase 3: Enrich all properties
    logger.info("\n" + "="*70)
    logger.info("PHASE 3: METADATA ENRICHMENT")
    logger.info("Enriching ALL properties with structured features")
    logger.info("Estimated time: ~10 hours for 21k properties at 36/min")
    logger.info("="*70)

    enrichment_success = run_script(
        "run_full_enrichment.py",
        "Full Metadata Enrichment (ALL properties)"
    )

    # Pipeline summary
    pipeline_end = datetime.now()
    duration = pipeline_end - pipeline_start

    logger.info("\n" + "="*70)
    logger.info("PIPELINE COMPLETE")
    logger.info("="*70)
    logger.info(f"Started:  {pipeline_start.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Finished: {pipeline_end.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Duration: {duration}")
    logger.info("")

    # Scraper results
    logger.info("Scraper Results:")
    for description, success in scraper_results.items():
        status = "[OK]" if success else "[FAILED]"
        logger.info(f"  {status} {description}")

    logger.info(f"\nEnrichment: {'[OK]' if enrichment_success else '[FAILED]'}")
    logger.info("="*70)

    # Final database stats
    try:
        from sqlalchemy import create_engine, text
        from core.database import DATABASE_URL

        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            total = conn.execute(text("SELECT COUNT(*) FROM properties")).scalar()
            enriched = conn.execute(text(
                "SELECT COUNT(*) FROM properties WHERE features_extracted IS NOT NULL"
            )).scalar()

            logger.info("\nFinal Statistics:")
            logger.info(f"  Total properties: {total:,}")
            logger.info(f"  Enriched: {enriched:,} ({enriched/total*100:.1f}%)")
            logger.info(f"  Pending enrichment: {total-enriched:,}")
    except Exception as e:
        logger.error(f"Could not fetch final stats: {e}")

    logger.info("\n" + "="*70)
    logger.info("See logs/llm_calls.jsonl for detailed enrichment logs")
    logger.info("See complete_refresh.log for full pipeline log")
    logger.info("="*70)


if __name__ == "__main__":
    asyncio.run(main())
