"""
Fix properties with language flag images - Fast parallel version
"""
import asyncio
import logging
from playwright.async_api import async_playwright
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database setup
DATABASE_URL = f"postgresql://{os.getenv('DB_USER', 'postgres')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5432')}/real_estate_db"
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)

stats = {'updated': 0, 'errors': 0, 'skipped': 0}


async def scrape_property(page, prop_id, title, url, session):
    """Scrape a single property for images"""
    try:
        await page.goto(url, timeout=20000, wait_until='load')
        await page.wait_for_timeout(800)

        # Quick scroll to trigger lazy loading
        await page.evaluate('window.scrollTo(0, 600)')
        await page.wait_for_timeout(300)

        # Extract images with flag filtering
        images = await page.evaluate('''() => {
            const imgs = [];

            // Helper to check if URL is a language flag
            const isValidImage = (src) => {
                const lower = src.toLowerCase();
                // Filter out UI elements
                if (lower.includes('logo') || lower.includes('icon') ||
                    lower.includes('avatar') || lower.includes('whatsapp') ||
                    lower.includes('facebook') || lower.includes('marker')) {
                    return false;
                }
                // Filter out language flags
                if (src.match(/\\/(en|es|fr|de|it|pt|zh|ja|ko|ru)\\.png$/i)) {
                    return false;
                }
                return true;
            };

            // Get all img tags
            document.querySelectorAll('img').forEach(img => {
                const src = img.src || img.getAttribute('data-src') || img.getAttribute('data-lazy-src');
                if (src && src.startsWith('http') && isValidImage(src)) {
                    imgs.push(src);
                }
            });

            // Check background images
            document.querySelectorAll('div').forEach(div => {
                const bg = window.getComputedStyle(div).backgroundImage;
                if (bg && bg !== 'none') {
                    const match = bg.match(/url\\([\"']?([^\"']+)[\"']?\\)/);
                    if (match && match[1].startsWith('http') && isValidImage(match[1])) {
                        imgs.push(match[1]);
                    }
                }
            });

            return [...new Set(imgs)].slice(0, 30);
        }''')

        if images and len(images) > 0:
            images_str = '{' + ','.join(images) + '}'
            session.execute(text("""
                UPDATE properties
                SET image_urls = :images, main_image_url = :main_image, updated_at = NOW()
                WHERE id = :prop_id
            """), {'images': images_str, 'main_image': images[0], 'prop_id': prop_id})
            stats['updated'] += 1
            return True
        else:
            stats['skipped'] += 1
            return False

    except Exception as e:
        stats['errors'] += 1
        logger.error(f"Error on property {prop_id}: {str(e)[:50]}")
        return False


async def worker(context, queue, session):
    """Worker that processes properties from queue"""
    page = await context.new_page()

    while True:
        item = await queue.get()
        if item is None:
            break

        prop_id, title, url = item
        await scrape_property(page, prop_id, title, url, session)
        queue.task_done()

    await page.close()


async def main():
    logger.info("="*80)
    logger.info("FIX FLAG IMAGES - Fast Parallel Processing")
    logger.info("="*80)

    session = Session()

    try:
        # Get properties with flag images
        result = session.execute(text("""
            SELECT id, title, source_url
            FROM properties
            WHERE source_site = 'inmobiliariagrupal'
              AND image_urls LIKE '%/en.png%'
        """))
        properties = result.fetchall()

        logger.info(f"Found {len(properties)} properties with flag images")

        if not properties:
            logger.info("No properties to fix!")
            return

        # Setup Playwright
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )

        # Create queue and workers
        queue = asyncio.Queue()
        NUM_WORKERS = 10

        # Start workers
        workers = [
            asyncio.create_task(worker(context, queue, session))
            for _ in range(NUM_WORKERS)
        ]

        # Add properties to queue
        for prop in properties:
            await queue.put((prop[0], prop[1], prop[2]))

        # Progress monitoring
        async def monitor_progress():
            start_time = asyncio.get_event_loop().time()
            total = len(properties)

            while not queue.empty() or stats['updated'] + stats['errors'] + stats['skipped'] < total:
                await asyncio.sleep(5)
                elapsed = asyncio.get_event_loop().time() - start_time
                processed = stats['updated'] + stats['errors'] + stats['skipped']
                rate = processed / elapsed if elapsed > 0 else 0
                remaining = total - processed
                eta = (remaining / rate / 60) if rate > 0 else 0

                logger.info(
                    f"[{processed}/{total}] {stats['updated']} updated | "
                    f"{stats['errors']} errors | {stats['skipped']} skipped | "
                    f"Rate: {rate:.1f}/s | ETA: {eta:.1f}min"
                )

        monitor_task = asyncio.create_task(monitor_progress())

        # Wait for queue to complete
        await queue.join()

        # Stop workers
        for _ in range(NUM_WORKERS):
            await queue.put(None)
        await asyncio.gather(*workers)

        monitor_task.cancel()

        # Commit changes
        session.commit()

        logger.info("="*80)
        logger.info(f"✓ COMPLETE!")
        logger.info(f"Updated: {stats['updated']} | Errors: {stats['errors']} | Skipped: {stats['skipped']}")
        logger.info("="*80)

        await context.close()
        await browser.close()
        await playwright.stop()

    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(main())
