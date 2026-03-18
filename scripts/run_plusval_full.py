
import asyncio
import logging
from scrapers.sites.plusval import PlusvalScraper
from core.database import db_session
from core.models import Property

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

async def run_full_scrape():
    # max_pages=500 should be enough for most sites; loop will break if empty or too many duplicates
    # limit of 50 consecutive duplicates ensures we don't re-scrape everything if we just want updates,
    # but the user said "get all properties", so we might want to be careful.
    # The existing code has a check: if consecutive_duplicates >= 50: break.
    # If the database is empty, it won't hit duplicates.
    # If the database is full, it will stop early.
    
    scraper = PlusvalScraper(headless=True)
    print("Starting Plusval Full Scrape...")
    
    # Run for both Sale and Rent (default if listing_type not specified)
    # The run method default listing_type is 'sale', but if we want 'all', checking the code...
    # The code says if listing_type is not 'sale' or 'rent', it does both.
    # So let's pass 'all'
    
    await scraper.run(max_pages=500, update_mode=False, listing_type='all', max_duplicates=2000)
    
    print("Scrape finished.")

if __name__ == "__main__":
    asyncio.run(run_full_scrape())
