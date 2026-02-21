import asyncio
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import Property
from core.database import DATABASE_URL
from scrapers.sites.mrhome import MrHomeScraper
from services.update_service import UpdateService

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from datetime import datetime, timedelta
# ... imports ...

async def update_all_mrhome():
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    # Get all MrHome properties not scraped in the last 30 minutes
    cutoff = datetime.utcnow() - timedelta(minutes=30)
    properties = session.query(Property).filter(
        Property.source_site == 'mrhome',
        (Property.scraped_at < cutoff) | (Property.scraped_at == None)
    ).all()
    
    logger.info(f"Found {len(properties)} MrHome properties to update.")
    
    if not properties:
        return

    scraper = MrHomeScraper()
    await scraper.start_browser()
    
    # Initialize update service to handle saving
    update_service = UpdateService("mrhome")
    
    count = 0
    errors = 0
    
    try:
        for prop in properties:
            count += 1
            logger.info(f"[{count}/{len(properties)}] Updating: {prop.source_url}")
            
            try:
                # Scrape data
                data = await scraper.scrape_property(prop.source_url)
                
                if data:
                    # Save/Update using the scraper's save_property method which handles validation and parsing
                    # This internally calls update_service.save_or_update
                    updated_prop = scraper.save_property(data, session, update_service)
                    
                    if count % 10 == 0:
                        session.commit()
                        logger.info("Committed batch.")
                else:
                    logger.warning(f"Failed to scrape data for {prop.source_url}")
                    errors += 1
                    
            except Exception as e:
                logger.error(f"Error updating {prop.source_url}: {e}")
                session.rollback()
                errors += 1
                
    finally:
        session.commit()
        session.close()
        await scraper.close_browser()
        
    logger.info("Update complete.")
    logger.info(f"Total processed: {count}")
    logger.info(f"Errors: {errors}")

if __name__ == "__main__":
    asyncio.run(update_all_mrhome())
