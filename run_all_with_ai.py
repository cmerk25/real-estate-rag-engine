"""
AI-Enhanced Universal Scraper Runner
Runs ANY scraper with LIVE AI validation during scraping
Works by monkey-patching UpdateService to add AI validation
"""
import asyncio
import argparse
import logging
import sys
from typing import Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('scrapers_with_ai.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# Import scrapers
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.grupal_selenium import GrupalSeleniumScraper
from services.ai_enhancer import AIPropertyEnhancer
from services.update_service import UpdateService
from core.database import db_session
from core.models import Property


# Global AI enhancers for each source
ai_enhancers = {}


def patch_update_service(groq_api_key: str):
    """
    Monkey-patch UpdateService to add AI validation to ALL scrapers
    This makes ALL scrapers AI-enhanced without modifying them
    """
    original_save_or_update = UpdateService.save_or_update

    def ai_enhanced_save_or_update(
        self,
        session: Session,
        source_url: str,
        data: Dict[str, Any],
        agent_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[Optional[Property], str]:
        """Enhanced save_or_update with AI validation"""

        # Get or create AI enhancer for this source
        if self.source_name not in ai_enhancers:
            ai_enhancers[self.source_name] = AIPropertyEnhancer(
                groq_api_key=groq_api_key,
                source_name=self.source_name
            )

        # Enhance data with AI BEFORE saving
        enhanced_data = ai_enhancers[self.source_name].enhance(data)

        # Call original save method with enhanced data
        return original_save_or_update(self, session, source_url, enhanced_data, agent_data)

    # Replace the method
    UpdateService.save_or_update = ai_enhanced_save_or_update
    logger.info("✅ UpdateService patched with AI enhancement")


async def run_remaxrd(max_pages: int = 300):
    """Run RemaxRD with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 REMAXRD SCRAPER (AI-Enhanced)")
    print("=" * 70)
    scraper = RemaxRDScraper()
    await scraper.run(max_pages=max_pages, listing_type='all', fresh_start=False)


async def run_plusval():
    """Run Plusval with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 PLUSVAL SCRAPER (AI-Enhanced)")
    print("=" * 70)
    # Import and run
    from scrapers.sites.plusval import PlusvalScraper
    scraper = PlusvalScraper()
    await scraper.run()


def run_grupal(max_pages: int = 150):
    """Run Grupal with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 GRUPAL SCRAPER (AI-Enhanced)")
    print("=" * 70)
    scraper = GrupalSeleniumScraper(headless=True)
    try:
        scraper.run(max_pages=max_pages, listing_type_name='sale')
        scraper.run(max_pages=max_pages, listing_type_name='rent')
    finally:
        scraper.close_browser()


async def run_tucasard():
    """Run TuCasaRD with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 TUCASARD SCRAPER (AI-Enhanced)")
    print("=" * 70)
    from scrapers.sites.tucasard import TuCasaRDScraper
    scraper = TuCasaRDScraper()
    await scraper.run()


async def run_mrhome():
    """Run MrHome with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 MRHOME SCRAPER (AI-Enhanced)")
    print("=" * 70)
    from scrapers.sites.mrhome import MrHomeScraper
    scraper = MrHomeScraper()
    await scraper.run()


async def run_mudate():
    """Run MUDATE with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 MUDATE SCRAPER (AI-Enhanced)")
    print("=" * 70)
    from scrapers.sites.mudate import MudateScraper
    scraper = MudateScraper()
    await scraper.run()


async def run_supercasas():
    """Run SuperCasas with AI enhancement"""
    print("\n" + "=" * 70)
    print("🤖 SUPERCASAS SCRAPER (AI-Enhanced)")
    print("=" * 70)
    from scrapers.sites.supercasas import SuperCasasScraper
    scraper = SuperCasasScraper()
    await scraper.run()


async def main():
    parser = argparse.ArgumentParser(description='Run scrapers with AI enhancement')
    parser.add_argument('--scraper',
                        choices=['all', 'remaxrd', 'plusval', 'grupal', 'tucasard', 'mrhome', 'mudate', 'supercasas'],
                        default='all',
                        help='Which scraper to run')
    parser.add_argument('--groq-api-key',
                        type=str,
                        default=os.getenv('GROQ_API_KEY', ''),
                        help='Groq API key for AI validation')
    parser.add_argument('--no-ai', action='store_true', help='Disable AI enhancement')
    parser.add_argument('--max-pages', type=int, default=150, help='Max pages for pagination scrapers')

    args = parser.parse_args()

    # Show initial counts
    with db_session() as session:
        total = session.query(Property).count()
        print(f"\n📊 Starting with {total:,} total properties in database")

    # Patch UpdateService with AI if enabled
    if not args.no_ai:
        print("\n🤖 AI Enhancement: ENABLED")
        print(f"   Provider: Groq (llama-3.1-8b-instant)")
        print(f"   Features:")
        print(f"     ✓ Extract missing beds/baths from descriptions")
        print(f"     ✓ Clean descriptions (remove HTML, agent info)")
        print(f"     ✓ Filter images (no agent photos/logos)")
        print(f"     ✓ Extract features and location data")
        patch_update_service(args.groq_api_key)
    else:
        print("\n⚠️ AI Enhancement: DISABLED")

    # Run scrapers
    try:
        if args.scraper == 'all':
            print("\n🚀 Running ALL 7 scrapers with AI enhancement...")
            await run_remaxrd(args.max_pages)
            await run_plusval()
            run_grupal(args.max_pages)
            await run_tucasard()
            await run_mrhome()
            await run_mudate()
            await run_supercasas()
        elif args.scraper == 'remaxrd':
            await run_remaxrd(args.max_pages)
        elif args.scraper == 'plusval':
            await run_plusval()
        elif args.scraper == 'grupal':
            run_grupal(args.max_pages)
        elif args.scraper == 'tucasard':
            await run_tucasard()
        elif args.scraper == 'mrhome':
            await run_mrhome()
        elif args.scraper == 'mudate':
            await run_mudate()
        elif args.scraper == 'supercasas':
            await run_supercasas()

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise

    # Show final stats
    with db_session() as session:
        total = session.query(Property).count()
        print(f"\n📊 Ending with {total:,} total properties in database")

    # Print AI enhancement stats
    if not args.no_ai:
        print("\n" + "=" * 70)
        print("🤖 AI ENHANCEMENT SUMMARY")
        print("=" * 70)
        for source_name, enhancer in ai_enhancers.items():
            print(f"\n[{source_name.upper()}]")
            enhancer.print_stats()


if __name__ == "__main__":
    asyncio.run(main())
