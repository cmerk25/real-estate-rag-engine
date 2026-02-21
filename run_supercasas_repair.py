"""
Supercasas Image Repair - Re-extracts images for properties with empty image_urls
Uses a simpler, more reliable extraction method
"""
import asyncio
import re
import sys
import json
import logging
import time

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('supercasas_repair.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def extract_images_from_page(driver, url: str) -> list:
    """Extract property images using multiple methods"""
    images = []
    seen = set()

    # Method 1: Direct selector for supercasas CDN
    try:
        img_elements = driver.find_elements('css selector', 'img[src*="supercasas"]')
        for img in img_elements:
            src = img.get_attribute('src') or img.get_attribute('data-src')
            if src and src not in seen:
                # Skip logos, icons, users
                if any(x in src.lower() for x in ['logo', 'icon', 'user', 'avatar', 'customer']):
                    continue
                # Only keep AdsPhotos (property images)
                if 'AdsPhotos' in src:
                    seen.add(src)
                    images.append(src)
    except Exception as e:
        logger.debug(f"Selector method failed: {e}")

    # Method 2: Regex search in page source for higher resolution
    if len(images) < 5:
        try:
            page_source = driver.page_source
            # Look for higher resolution images (500x500 or 1024x768)
            patterns = [
                r'https://img\.supercasas\.com/AdsPhotos/1024x768/\d+/\d+\.(?:jpg|jpeg|png|webp)',
                r'https://img\.supercasas\.com/AdsPhotos/500x500/\d+/\d+\.(?:jpg|jpeg|png|webp)',
                r'https://img\.supercasas\.com/AdsPhotos/\d+x\d+/\d+/\d+\.(?:jpg|jpeg|png|webp)',
            ]
            for pattern in patterns:
                matches = re.findall(pattern, page_source, re.IGNORECASE)
                for m in matches:
                    if m not in seen:
                        seen.add(m)
                        images.append(m)
        except Exception as e:
            logger.debug(f"Regex method failed: {e}")

    # Dedupe and limit
    unique_images = list(dict.fromkeys(images))[:20]
    return unique_images


def run_supercasas_repair():
    """Repair Supercasas properties with missing images"""
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from webdriver_manager.chrome import ChromeDriverManager
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.database import DATABASE_URL
    from core.models import Property

    logger.info("=" * 60)
    logger.info("SUPERCASAS IMAGE REPAIR")
    logger.info("=" * 60)

    # Setup database
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()

    # Get properties needing repair (empty or missing image_urls)
    all_props = session.query(Property).filter(
        Property.source_site == 'supercasas'
    ).all()

    props_to_repair = []
    for p in all_props:
        if not p.image_urls:
            props_to_repair.append(p)
        else:
            try:
                urls = json.loads(p.image_urls) if isinstance(p.image_urls, str) else p.image_urls
                if not urls or len(urls) == 0:
                    props_to_repair.append(p)
            except:
                props_to_repair.append(p)

    logger.info(f"Found {len(props_to_repair)} properties needing image repair")

    if not props_to_repair:
        logger.info("No properties need repair!")
        return

    # Setup Chrome
    options = webdriver.ChromeOptions()
    options.add_argument('--headless=new')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1920,1080')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    driver.implicitly_wait(5)

    repaired = 0
    errors = 0
    no_images = 0

    try:
        for i, prop in enumerate(props_to_repair, 1):
            url = prop.source_url

            try:
                driver.get(url)
                time.sleep(2)  # Wait for page load

                # Check for 404
                if '404' in driver.title or 'no encontrada' in driver.page_source.lower():
                    logger.info(f"[{i}/{len(props_to_repair)}] 404 - skipping: {url}")
                    no_images += 1
                    continue

                images = extract_images_from_page(driver, url)

                if images:
                    # Update property
                    prop.image_urls = json.dumps(images)
                    prop.main_image_url = images[0][:500]
                    repaired += 1

                    if repaired % 25 == 0:
                        session.commit()
                        logger.info(f"[{i}/{len(props_to_repair)}] Progress: {repaired} repaired, {errors} errors, {no_images} no images")
                    else:
                        logger.info(f"[{i}/{len(props_to_repair)}] Repaired ({len(images)} images): {prop.title[:40]}...")
                else:
                    no_images += 1
                    logger.debug(f"[{i}/{len(props_to_repair)}] No images found: {url}")

                time.sleep(1)  # Rate limit

            except Exception as e:
                logger.error(f"Error on {url}: {e}")
                errors += 1

    finally:
        driver.quit()
        session.commit()
        session.close()

    logger.info("=" * 60)
    logger.info(f"SUPERCASAS REPAIR COMPLETE")
    logger.info(f"Repaired: {repaired}")
    logger.info(f"No images found: {no_images}")
    logger.info(f"Errors: {errors}")
    logger.info("=" * 60)


if __name__ == "__main__":
    run_supercasas_repair()
