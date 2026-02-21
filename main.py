"""
Real Estate Scraper CLI
Supports: TuCasaRD, RemaxRD, Mudate, MrHome
With update mode for tracking price changes and removed listings
"""

import asyncio
import argparse
from core.database import init_db, db_session
from core.models import Property, Project, Agent, PriceHistory

# Import all scrapers
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.mudate import MudateScraper
from scrapers.sites.mrhome import MrHomeScraper
from scrapers.sites.plusval import PlusvalScraper


# Available scrapers
SCRAPERS = {
    'tucasard': TuCasaRDScraper,
    'remaxrd': RemaxRDScraper,
    'mudate': MudateScraper,
    'mrhome': MrHomeScraper,
    'plusval': PlusvalScraper,
}


async def run_scraper(site: str, headless: bool, max_pages: int, update_mode: bool = False, listing_type: str = "all"):
    """Run a scraper for the specified site"""
    
    if site not in SCRAPERS:
        print(f"❌ Unknown site: {site}")
        print(f"   Available: {', '.join(SCRAPERS.keys())}")
        return
    
    scraper_class = SCRAPERS[site]
    
    # RemaxRD doesn't need headless param (uses API)
    if site == 'remaxrd':
        scraper = scraper_class()
    else:
        scraper = scraper_class(headless=headless)
    
    await scraper.run(max_pages=max_pages, update_mode=update_mode, listing_type=listing_type)


def show_stats():
    """Show database statistics with change tracking info"""
    with db_session() as session:
        properties = session.query(Property).count()
        active = session.query(Property).filter(Property.status != 'removed').count()
        removed = session.query(Property).filter(Property.status == 'removed').count()
        projects = session.query(Project).count()
        agents = session.query(Agent).count()
        price_changes = session.query(PriceHistory).count()
        
        print("\n📊 Database Statistics:")
        print(f"   Properties: {properties} (Active: {active}, Removed: {removed})")
        print(f"   Projects: {projects}")
        print(f"   Agents: {agents}")
        print(f"   Price History Records: {price_changes}")
        
        # By source
        print("\n   By Source:")
        for source in SCRAPERS.keys():
            count = session.query(Property).filter_by(source_site=source).count()
            if count > 0:
                print(f"      {source}: {count}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Real Estate Scraper CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --scrape tucasard --pages 10
  python main.py --update tucasard --pages 5        # Update mode with change tracking
  python main.py --update all --pages 3             # Update all scrapers
  python main.py --stats                            # Show database statistics
  
For viewing changes, run: python show_changes.py --help
        """
    )
    
    # Database commands
    parser.add_argument("--init-db", action="store_true", help="Initialize database tables")
    parser.add_argument("--reset-db", action="store_true", help="Drop and recreate all tables (WARNING: deletes data)")
    parser.add_argument("--stats", action="store_true", help="Show database statistics")
    
    # Scraping options (legacy - no update tracking)
    parser.add_argument("--scrape", type=str, choices=['tucasard', 'remaxrd', 'mudate', 'mrhome', 'plusval', 'all'], 
                        help="Site to scrape (no change tracking)")
    
    # Update mode (with change tracking)
    parser.add_argument("--update", type=str, choices=['tucasard', 'remaxrd', 'mudate', 'mrhome', 'plusval', 'all'],
                        help="Update mode: scrape with price/removal tracking")
    
    # Common options
    parser.add_argument("--pages", type=int, default=5, help="Max pages to scrape (default: 5)")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode", default=False)
    parser.add_argument("--type", type=str, choices=['sale', 'rent', 'all'], default='all',
                        help="Listing type to scrape (default: all)")
    
    args = parser.parse_args()
    
    # Database commands
    if args.reset_db:
        confirm = input("⚠️ This will DELETE ALL DATA. Type 'yes' to confirm: ")
        if confirm.lower() == 'yes':
            print("Resetting database...")
            init_db(drop_existing=True)
        else:
            print("Cancelled.")
        return
    
    if args.init_db:
        print("⚙️ Initializing database...")
        init_db()
        return
    
    if args.stats:
        show_stats()
        return
    
    # Scraping commands (legacy - no update)
    if args.scrape:
        if args.scrape == 'all':
            for site in SCRAPERS.keys():
                asyncio.run(run_scraper(site, args.headless, args.pages, update_mode=False, listing_type=args.type))
        else:
            asyncio.run(run_scraper(args.scrape, args.headless, args.pages, update_mode=False, listing_type=args.type))
        return
    
    # Update mode (with change tracking)
    if args.update:
        print("🔄 Running in UPDATE MODE - tracking price changes")
        if args.update == 'all':
            for site in SCRAPERS.keys():
                asyncio.run(run_scraper(site, args.headless, args.pages, update_mode=True, listing_type=args.type))
        else:
            asyncio.run(run_scraper(args.update, args.headless, args.pages, update_mode=True, listing_type=args.type))
        return
    
    # No command specified
    parser.print_help()


if __name__ == "__main__":
    main()
