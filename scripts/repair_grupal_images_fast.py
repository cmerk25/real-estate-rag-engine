"""
FAST Grupal image repair with parallel processing
Processes 10 properties simultaneously for 10x speed
"""
import asyncio
import logging
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[
        logging.FileHandler('grupal_fast_repair.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Stats
stats = {'updated': 0, 'errors': 0, 'skipped': 0}


async def scrape_property(page, prop_id, title, url, session):
    """Scrape a single property for images"""
    try:
        await page.goto(url, timeout=20000, wait_until='load')
        await page.wait_for_timeout(800)  # Reduced wait time

        # Quick scroll
        await page.evaluate('window.scrollTo(0, 600)')
        await page.wait_for_timeout(300)

        # Extract images
        images = await page.evaluate('''() => {
            const imgs = [];
            document.querySelectorAll('img').forEach(img => {
                const src = img.src || img.getAttribute('data-src');
                if (src && src.startsWith('http') && !src.includes('logo')
                    && !src.includes('icon') && !src.includes('whatsapp')) {
                    imgs.push(src);
                }
            });
            return [...new Set(imgs)].slice(0, 30);
        }''')

        if images and len(images) > 0:
            from sqlalchemy import text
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
        logger.error(f"Error: {str(e)[:50]}")
        return False


async def worker(context, queue, session):
    """Worker that processes properties from queue"""
    page = await context.new_page()

    while True:
        item = await queue.get()
        if item is None:  # Poison pill to stop worker
            break

        prop_id, title, url = item
        await scrape_property(page, prop_id, title, url, session)
        queue.task_done()

    await page.close()


async def repair_fast():
    """Fast parallel repair"""
    from playwright.async_api import async_playwright
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from core.database import DATABASE_URL

    logger.info("="*80)
    logger.info("FAST GRUPAL IMAGE REPAIR - 10x Parallel Processing")
    logger.info("="*80)

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()

    # Get properties
    props = session.execute(text("""
        SELECT id, title, source_url
        FROM properties
        WHERE status = 'available' AND source_site = 'inmobiliariagrupal'
          AND (image_urls = '[]' OR image_urls IS NULL OR image_urls = '')
        ORDER BY scraped_at DESC
    """)).fetchall()

    total = len(props)
    logger.info(f"Found {total:,} properties")

    start_time = datetime.now()
    queue = asyncio.Queue()

    # Add all properties to queue
    for prop in props:
        await queue.put(prop)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1366, 'height': 768},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )

        # Create 10 parallel workers
        NUM_WORKERS = 10
        workers = [
            asyncio.create_task(worker(context, queue, session))
            for _ in range(NUM_WORKERS)
        ]

        # Monitor progress
        while not queue.empty():
            await asyncio.sleep(5)
            done = total - queue.qsize()
            elapsed = (datetime.now() - start_time).total_seconds()
            rate = done / elapsed if elapsed > 0 else 0
            remaining_time = (total - done) / rate / 60 if rate > 0 else 0

            logger.info(f"[{done}/{total}] {stats['updated']} updated | "
                       f"{stats['errors']} errors | {stats['skipped']} skipped | "
                       f"Rate: {rate:.1f}/s | ETA: {remaining_time:.1f}min")

            # Commit progress
            session.commit()

        # Wait for queue to be empty
        await queue.join()

        # Stop workers
        for _ in range(NUM_WORKERS):
            await queue.put(None)
        await asyncio.gather(*workers)

        await browser.close()

    session.commit()
    session.close()

    elapsed = (datetime.now() - start_time).total_seconds()
    logger.info("="*80)
    logger.info(f"COMPLETE in {elapsed/60:.1f} minutes")
    logger.info(f"Updated: {stats['updated']:,} | Errors: {stats['errors']:,} | Skipped: {stats['skipped']:,}")
    logger.info(f"Rate: {total/elapsed:.1f} properties/second")
    logger.info("="*80)


if __name__ == "__main__":
    asyncio.run(repair_fast())
