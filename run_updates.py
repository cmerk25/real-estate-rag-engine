
import asyncio
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import sys

from core.models import Property, ListingType
from core.database import DATABASE_URL
from services.update_service import UpdateService

# Import Scrapers
from scrapers.sites.mrhome import MrHomeScraper
from scrapers.sites.mudate import MudateScraper
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.plusval import PlusvalScraper
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.grupal import GrupalScraper
from scrapers.sites.supercasas_selenium import SuperCasasSeleniumScraper

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def update_site(site_name, scraper_class):
    """Update all properties for a specific site"""
    
    # Create DB Session
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # Get properties for this site
        # We process ALL properties to ensure they are up to date
        properties = session.query(Property).filter(Property.source_site == site_name).all()
        logger.info(f"Checking {len(properties)} properties for {site_name}")
        
        if not properties:
            logger.info(f"No properties found for {site_name}. Skipping.")
            return

        # Initialize Scraper
        logger.info(f"Initializing {site_name} scraper...")
        scraper = scraper_class()
        
        # Start browser/client if needed
        if hasattr(scraper, 'start_browser'):
             await scraper.start_browser()
        elif hasattr(scraper, 'start_client'):
             await scraper.start_client()
             
        update_service = UpdateService(site_name)
        
        updated_count = 0
        errors_count = 0
        
        for i, prop in enumerate(properties):
            # Log progress every 10 items
            if i % 10 == 0:
                logger.info(f"[{i+1}/{len(properties)}] Processing {site_name}...")
            
            try:
                data = None
                
                # Special Case: RemaxRD (API based, prefers ID)
                if site_name == 'remaxrd' and prop.source_id and prop.source_id.isdigit():
                     detail = await scraper.get_property_detail(int(prop.source_id))
                     if detail:
                         # Remax save_property requires specific args (data, detail, session, update_service)
                         # We pass 'detail' as data because it contains the info we need for update
                         scraper.save_property(detail, detail, session, update_service)
                         updated_count += 1
                         continue
                
                # Standard interfaces
                if hasattr(scraper, 'scrape_property'):
                    # Custom method I added or existing one
                    data = await scraper.scrape_property(prop.source_url)
                elif hasattr(scraper, 'parse'):
                    # Some parse methods take extra args like listing_type
                    if site_name == 'supercasas':
                         l_type = 'sale'
                         # check listing_type value
                         val = prop.listing_type
                         if val == ListingType.RENT or val == 'rent' or val == 'alquiler':
                             l_type = 'rent'
                         data = await scraper.parse(prop.source_url, l_type)
                    else:
                        data = await scraper.parse(prop.source_url)
                
                if data:
                    # Save logic
                    # If the scraper has 'save_property', use it.
                    # Note: Signatures vary slightly.
                    # MrHome, Mudate, TuCasaRD, Plusval: save_property(data, session, update_service)
                    # Grupal: save_property(data) -> internally uses its own update_service
                    # SuperCasas: save_property(data) -> internally uses its own update_service
                    
                    if callable(getattr(scraper, 'save_property', None)):
                        import inspect
                        sig = inspect.signature(scraper.save_property)
                        params = sig.parameters
                        
                        if 'session' in params and 'update_service' in params:
                            scraper.save_property(data, session, update_service)
                        elif 'session' in params:
                            scraper.save_property(data, session)
                        else:
                            # Assumes internal handling (Grupal, SuperCasas)
                            scraper.save_property(data)
                            
                        updated_count += 1
                    else:
                        # Fallback: Scraper returned data but has no save method? 
                        # This shouldn't happen with our scraper classes
                        logger.warning(f"No save_property method found for {site_name}")
                else:
                    logger.warning(f"Failed to scrape data for {prop.source_url}")
                    errors_count += 1

            except Exception as e:
                logger.error(f"Error updating {prop.source_url}: {e}")
                errors_count += 1
            
            # Commit periodically
            if i % 10 == 0:
                session.commit()

        session.commit()
        logger.info(f"Finished {site_name}. Updated: {updated_count}, Errors: {errors_count}")

    except Exception as e:
        logger.error(f"Critical error updating {site_name}: {e}")
    finally:
        # Cleanup
        if hasattr(scraper, 'close_browser'):
            await scraper.close_browser()
        elif hasattr(scraper, 'close_client'):
            await scraper.close_client()
        session.close()

async def main():
    logger.info("Starting global update of all properties...")
    
    sites = [
        ('mrhome', MrHomeScraper),
        ('mudate', MudateScraper),
        ('tucasard', TuCasaRDScraper),
        ('plusval', PlusvalScraper), 
        ('remaxrd', RemaxRDScraper),
        ('inmobiliariagrupal', GrupalScraper),
        ('supercasas', SuperCasasSeleniumScraper)
    ]
    
    for site_name, scraper_class in sites:
        logger.info(f"--- Processing {site_name} ---")
        try:
            await update_site(site_name, scraper_class)
        except Exception as e:
            logger.error(f"Failed to process site {site_name}: {e}")
    
    logger.info("Global update complete.")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
