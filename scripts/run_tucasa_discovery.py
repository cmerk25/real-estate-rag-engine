"""
TuCasa Discovery Scraper - Discovers new properties and downloads thumbnails
"""
import asyncio
import httpx
import logging
import sys
from pathlib import Path
from datetime import datetime

# Force UTF-8 encoding
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('tucasa_discovery.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

IMAGES_PATH = Path(__file__).parent / "property_images"


async def download_images(source_id: str, image_urls: list, client: httpx.AsyncClient):
    """Download thumbnail and images for a property"""
    if not source_id or not image_urls:
        return 0

    folder = IMAGES_PATH / "tucasard" / source_id

    # Skip if already downloaded
    if folder.exists() and any(folder.glob("thumbnail.*")):
        return 0

    folder.mkdir(parents=True, exist_ok=True)
    downloaded = 0

    for i, url in enumerate(image_urls[:20]):  # Max 20 images
        try:
            resp = await client.get(url)
            if resp.status_code == 200:
                # Determine extension
                ext = ".jpg"
                content_type = resp.headers.get('content-type', '')
                if 'png' in content_type or '.png' in url.lower():
                    ext = ".png"
                elif 'webp' in content_type or '.webp' in url.lower():
                    ext = ".webp"

                # First image is thumbnail
                if i == 0:
                    (folder / f"thumbnail{ext}").write_bytes(resp.content)

                # All images numbered
                (folder / f"{str(i+1).zfill(3)}{ext}").write_bytes(resp.content)
                downloaded += 1
        except Exception as e:
            logger.debug(f"Image download error: {e}")

    return downloaded


async def run_tucasa_discovery(max_pages: int = 50):
    """Run TuCasa discovery scraper"""
    logger.info("=" * 60)
    logger.info("TUCASA DISCOVERY SCRAPER")
    logger.info("=" * 60)

    from scrapers.sites.tucasard import TuCasaRDScraper
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.database import DATABASE_URL
    from services.update_service import UpdateService

    scraper = TuCasaRDScraper(headless=True)
    await scraper.start_browser()

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    update_service = UpdateService('tucasard')

    # HTTP client for image downloads
    client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)

    total_saved = 0
    total_images = 0
    total_errors = 0

    try:
        # Scrape both sale and rent
        for listing_type, type_code in [('sale', '1'), ('rent', '2')]:
            logger.info(f"\n{'='*50}")
            logger.info(f"Scraping {listing_type.upper()} listings")
            logger.info(f"{'='*50}")

            base_url = f"https://tucasard.com/propiedades?listing_type={type_code}"

            # Get all listing URLs
            urls = await scraper.get_listing_urls(base_url, max_pages)
            logger.info(f"Found {len(urls)} {listing_type} listings")

            for i, url in enumerate(urls, 1):
                try:
                    logger.info(f"[{listing_type.upper()} {i}/{len(urls)}] {url}")

                    data = await scraper.scrape_property(url)
                    if data and data.get('title'):
                        # Save to database
                        prop = scraper.save_property(data, session, update_service)
                        if prop:
                            total_saved += 1

                            # Download images
                            source_id = data.get('source_id')
                            images = data.get('images', [])
                            if source_id and images:
                                img_count = await download_images(source_id, images, client)
                                total_images += img_count
                                if img_count > 0:
                                    logger.info(f"   Downloaded {img_count} images")

                            if total_saved % 25 == 0:
                                session.commit()
                                logger.info(f"Progress: {total_saved} saved, {total_images} images")

                    await asyncio.sleep(1.5)  # Rate limit

                except Exception as e:
                    logger.error(f"Error: {e}")
                    total_errors += 1

            session.commit()

    except Exception as e:
        logger.error(f"Critical error: {e}")

    finally:
        await scraper.close_browser()
        await client.aclose()
        session.commit()
        session.close()

    logger.info("\n" + "=" * 60)
    logger.info(f"TUCASA DISCOVERY COMPLETE")
    logger.info(f"Saved: {total_saved} properties")
    logger.info(f"Images: {total_images} downloaded")
    logger.info(f"Errors: {total_errors}")
    logger.info("=" * 60)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--pages', type=int, default=50, help='Max pages to scrape')
    args = parser.parse_args()

    asyncio.run(run_tucasa_discovery(max_pages=args.pages))
