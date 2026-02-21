"""
REMAX RD Scraper Runner
Run with: python run_remaxrd.py [--fresh] [--pages N]

Uses direct API calls - no browser required!
"""

import asyncio
import argparse
from scrapers.sites.remaxrd import RemaxRDScraper


def main():
    parser = argparse.ArgumentParser(description='REMAX RD Property Scraper')
    parser.add_argument('--fresh', action='store_true', help='Start fresh, ignore saved progress')
    parser.add_argument('--pages', type=int, default=300, help='Max pages to scrape per listing type (API has ~285 pages)')
    parser.add_argument('--type', choices=['sale', 'rent', 'all'], default='all', help='Listing type to scrape')
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("[REMAX RD SCRAPER] API-based")
    print("=" * 60)
    
    scraper = RemaxRDScraper()
    asyncio.run(scraper.run(
        max_pages=args.pages,
        listing_type=args.type,
        fresh_start=args.fresh
    ))


if __name__ == "__main__":
    main()
