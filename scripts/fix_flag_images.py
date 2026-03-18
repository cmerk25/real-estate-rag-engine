"""
Fix properties with language flag images
"""
import asyncio
from core.database import SessionLocal
from core.models import Property
from scrapers.sites.grupal import GrupalScraper
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

async def fix_properties_with_flags():
    """Re-scrape properties that have language flag images"""

    session = SessionLocal()

    try:
        # Find properties with /en.png or /es.png in their images
        properties = session.query(Property).filter(
            Property.source_site == 'inmobiliariagrupal',
            Property.image_urls.like('%/en.png%')
        ).all()

        logging.info(f"Found {len(properties)} properties with flag images")

        scraper = GrupalScraper()
        await scraper.initialize()

        try:
            updated_count = 0
            for prop in properties:
                try:
                    logging.info(f"Re-scraping property ID {prop.id}: {prop.title[:50]}...")

                    # Re-scrape the property
                    updated_data = await scraper.scrape_property(prop.source_url)

                    if updated_data and updated_data.get('images'):
                        # Update images
                        prop.image_urls = updated_data['images']
                        if updated_data['images']:
                            prop.main_image_url = updated_data['images'][0]

                        session.commit()
                        updated_count += 1
                        logging.info(f"  ✓ Updated with {len(updated_data['images'])} images")
                    else:
                        logging.warning(f"  ✗ No images found")

                except Exception as e:
                    logging.error(f"  ✗ Error: {e}")
                    session.rollback()
                    continue

                # Small delay between requests
                await asyncio.sleep(1)

            logging.info(f"\n✓ Fixed {updated_count}/{len(properties)} properties")

        finally:
            await scraper.close()

    finally:
        session.close()

if __name__ == "__main__":
    asyncio.run(fix_properties_with_flags())
