"""
Repair ALL Grupal properties without images
Re-scrapes all 3,267 properties missing images
"""
import asyncio
import logging
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('grupal_full_repair.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


async def repair_all_grupal_images():
    """Re-scrape all Grupal properties without images"""
    from playwright.async_api import async_playwright
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from core.database import DATABASE_URL

    logger.info("=" * 80)
    logger.info("GRUPAL FULL IMAGE REPAIR - Re-scraping ALL properties without images")
    logger.info("=" * 80)

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()

    # Get ALL properties without images from inmobiliariagrupal
    props_without_images = session.execute(text("""
        SELECT id, title, source_url
        FROM properties
        WHERE status = 'available'
          AND source_site = 'inmobiliariagrupal'
          AND (image_urls = '[]' OR image_urls IS NULL OR image_urls = '')
        ORDER BY scraped_at DESC
    """)).fetchall()

    total_props = len(props_without_images)
    logger.info(f"Found {total_props:,} Grupal properties without images")

    if total_props == 0:
        logger.info("No properties to repair! All have images.")
        return

    updated = 0
    errors = 0
    skipped = 0
    start_time = datetime.now()

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            ignore_https_errors=True
        )

        # Anti-detection
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        page = await context.new_page()

        for i, (prop_id, title, url) in enumerate(props_without_images, 1):
            try:
                if i % 100 == 1:  # Log every 100 properties
                    elapsed = (datetime.now() - start_time).total_seconds()
                    rate = i / elapsed if elapsed > 0 else 0
                    remaining = (total_props - i) / rate if rate > 0 else 0
                    logger.info(f"[{i}/{total_props}] Progress: {updated} updated, {errors} errors, {skipped} skipped")
                    logger.info(f"  Rate: {rate:.1f} props/sec, ETA: {remaining/60:.1f} minutes")

                await page.goto(url, timeout=30000, wait_until='domcontentloaded')
                await page.wait_for_timeout(1500)  # Wait for lazy loading

                # Scroll to trigger lazy loading
                await page.evaluate('window.scrollTo(0, 500)')
                await page.wait_for_timeout(400)
                await page.evaluate('window.scrollTo(0, 1000)')
                await page.wait_for_timeout(400)

                # Extract images - same robust method as fixed scraper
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

                    # Commit every 50 properties
                    if updated % 50 == 0:
                        session.commit()
                        logger.info(f"[CHECKPOINT] Committed {updated} updates")
                else:
                    skipped += 1

                # Rate limiting - 1 second between requests
                await asyncio.sleep(1.0)

            except Exception as e:
                logger.error(f"[{i}/{total_props}] Error on {url}: {str(e)}")
                errors += 1
                await asyncio.sleep(2)

        await browser.close()

    # Final commit
    session.commit()
    session.close()

    elapsed_total = (datetime.now() - start_time).total_seconds()
    logger.info("=" * 80)
    logger.info(f"GRUPAL FULL IMAGE REPAIR COMPLETE")
    logger.info(f"Total time: {elapsed_total/60:.1f} minutes ({elapsed_total/3600:.1f} hours)")
    logger.info(f"Updated: {updated:,} properties")
    logger.info(f"Errors: {errors:,}")
    logger.info(f"Skipped (no images on page): {skipped:,}")
    logger.info(f"Rate: {total_props/elapsed_total:.1f} properties/second")
    logger.info("=" * 80)


if __name__ == "__main__":
    asyncio.run(repair_all_grupal_images())
