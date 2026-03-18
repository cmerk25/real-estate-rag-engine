"""
Repair missing images for Bella Vista rental properties
Re-scrapes only properties that don't have images
"""
import asyncio
import re
import logging
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bella_vista_repair.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


async def repair_bella_vista_images():
    """Re-scrape Bella Vista properties without images"""
    from playwright.async_api import async_playwright
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL

    logger.info("=" * 80)
    logger.info("BELLA VISTA IMAGE REPAIR - Re-scraping properties without images")
    logger.info("=" * 80)

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()

    # Get properties without images
    props_without_images = session.execute(text("""
        SELECT id, title, source_url
        FROM properties
        WHERE status = 'available'
          AND city ILIKE '%bella vista%'
          AND listing_type::text = 'RENT'
          AND source_site = 'inmobiliariagrupal'
          AND (image_urls = '[]' OR image_urls IS NULL OR image_urls = '')
        ORDER BY scraped_at DESC
        LIMIT 50
    """)).fetchall()

    logger.info(f"Found {len(props_without_images)} Bella Vista rentals without images")

    if len(props_without_images) == 0:
        logger.info("No properties to repair! All have images.")
        return

    updated = 0
    errors = 0
    skipped = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        page = await context.new_page()

        for i, (prop_id, title, url) in enumerate(props_without_images, 1):
            try:
                logger.info(f"[{i}/{len(props_without_images)}] Scraping: {title[:50]}")

                await page.goto(url, timeout=30000, wait_until='domcontentloaded')
                await page.wait_for_timeout(2000)  # Wait for React/lazy loading

                # Scroll to trigger lazy loading
                await page.evaluate('window.scrollTo(0, 500)')
                await page.wait_for_timeout(500)
                await page.evaluate('window.scrollTo(0, 1000)')
                await page.wait_for_timeout(500)

                # Extract images
                images = await page.evaluate('''() => {
                    const images = [];

                    // Get all img tags
                    document.querySelectorAll('img').forEach(img => {
                        const src = img.src || img.getAttribute('data-src') || img.getAttribute('data-lazy-src');
                        if (src && src.startsWith('http')
                            && !src.includes('logo') && !src.includes('icon')
                            && !src.includes('avatar') && !src.includes('whatsapp')
                            && !src.includes('facebook') && !src.includes('marker')) {
                            images.push(src);
                        }
                    });

                    // Check background images
                    document.querySelectorAll('div').forEach(div => {
                        const bg = window.getComputedStyle(div).backgroundImage;
                        if (bg && bg !== 'none') {
                            const match = bg.match(/url\\([\"']?([^\"']+)[\"']?\\)/);
                            if (match && match[1].startsWith('http')
                                && !match[1].includes('logo') && !match[1].includes('icon')) {
                                images.push(match[1]);
                            }
                        }
                    });

                    // Remove duplicates and limit to 30 images
                    return [...new Set(images)].slice(0, 30);
                }''')

                if images and len(images) > 0:
                    # Format as PostgreSQL array
                    images_str = '{' + ','.join(images) + '}'

                    # Update property with images
                    session.execute(text("""
                        UPDATE properties
                        SET image_urls = :images,
                            main_image_url = :main_image,
                            updated_at = NOW()
                        WHERE id = :prop_id
                    """), {
                        'images': images_str,
                        'main_image': images[0] if images else None,
                        'prop_id': prop_id
                    })

                    updated += 1
                    logger.info(f"   [OK] Found {len(images)} images")

                    if updated % 10 == 0:
                        session.commit()
                        logger.info(f"Progress: {updated} updated, {errors} errors, {skipped} skipped")
                else:
                    logger.warning(f"   [SKIP] No images found on page")
                    skipped += 1

                # Rate limiting
                await asyncio.sleep(1.5)

            except Exception as e:
                logger.error(f"   [ERROR] {str(e)}")
                errors += 1
                await asyncio.sleep(2)

        await browser.close()

    session.commit()
    session.close()

    logger.info("=" * 80)
    logger.info(f"BELLA VISTA IMAGE REPAIR COMPLETE")
    logger.info(f"Updated: {updated} properties")
    logger.info(f"Errors: {errors}")
    logger.info(f"Skipped (no images on page): {skipped}")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(repair_bella_vista_images())
