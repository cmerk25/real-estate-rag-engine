"""Backfill Grupal properties that have 0-1 images by re-scraping them."""
import asyncio
import sys
import os
import json
import psycopg2
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

from scrapers.sites.grupal import GrupalScraper

async def main():
    conn = psycopg2.connect(
        host=os.environ['DB_HOST'], dbname=os.environ['DB_NAME'],
        user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'],
        port=os.environ['DB_PORT']
    )
    cur = conn.cursor()
    
    cur.execute("""
        SELECT id, source_url, COALESCE(json_array_length(image_urls::json), 0) as img_count
        FROM properties
        WHERE source_site = 'inmobiliariagrupal' AND status = 'available'
          AND COALESCE(json_array_length(image_urls::json), 0) <= 1
        ORDER BY id
    """)
    rows = cur.fetchall()
    total = len(rows)
    print(f'[Grupal Backfill] {total} properties to re-scrape', flush=True)
    
    scraper = GrupalScraper()
    await scraper.start_browser()
    
    fixed = 0
    failed = 0
    errors = 0
    
    for idx, (prop_id, url, old_count) in enumerate(rows):
        try:
            result = await scraper.parse(url)
            if result and len(result.get('image_urls', [])) > old_count:
                new_imgs = result['image_urls']
                main_img = new_imgs[0] if new_imgs else None
                cur.execute(
                    "UPDATE properties SET image_urls = %s, main_image_url = COALESCE(%s, main_image_url) WHERE id = %s",
                    (json.dumps(new_imgs), main_img, prop_id)
                )
                conn.commit()
                fixed += 1
            else:
                failed += 1
        except Exception as e:
            errors += 1
            # Restart browser every 500 errors
            if errors % 50 == 0:
                try:
                    await scraper.close_browser()
                    await scraper.start_browser()
                except:
                    pass
        
        if (idx + 1) % 100 == 0:
            print(f'  [{idx+1}/{total}] fixed={fixed} unchanged={failed} errors={errors}', flush=True)
    
    await scraper.close_browser()
    conn.close()
    print(f'\n[Grupal Backfill] DONE: {fixed} fixed, {failed} unchanged, {errors} errors out of {total}', flush=True)

if __name__ == '__main__':
    asyncio.run(main())
