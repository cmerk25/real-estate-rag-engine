"""
Run Inmobiliaria Grupal Scraper with LIVE AI Validation
AI validates and enriches EACH property as it's scraped
"""
import argparse
import sys
import logging
import json
from typing import Dict, Any

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from core.database import db_session
from core.models import Property
from scrapers.sites.grupal_selenium import GrupalSeleniumScraper
from services.janitor.groq_validator import validate_property_with_groq

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('grupal_with_ai.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class AIEnhancedGrupalScraper(GrupalSeleniumScraper):
    """Grupal scraper with live AI validation"""

    def __init__(self, headless: bool = True, groq_api_key: str = None):
        super().__init__(headless=headless)
        self.groq_api_key = groq_api_key
        self.ai_validated = 0
        self.ai_failed = 0

    def save_property(self, data: Dict[str, Any]):
        """Save property with AI validation"""
        if not data:
            return

        # First, do AI validation/enrichment
        if self.groq_api_key:
            try:
                logger.info(f"🤖 AI validating: {data.get('title', 'Unknown')[:50]}")

                # Prepare property data for AI
                property_data = {
                    'title': data.get('title', ''),
                    'description': data.get('description', ''),
                    'price': data.get('price', 0),
                    'bedrooms': data.get('bedrooms', 0),
                    'bathrooms': data.get('bathrooms', 0),
                    'size_m2': data.get('size_m2', 0),
                    'city': data.get('city', ''),
                    'sector': data.get('sector', ''),
                    'image_urls': json.dumps(data.get('images', [])),
                }

                # AI validate and enrich
                ai_result = validate_property_with_groq(
                    property_id=0,  # Temporary
                    property_data=property_data,
                    api_key=self.groq_api_key
                )

                if ai_result and ai_result.get('success'):
                    # Merge AI results back into data
                    updates = ai_result.get('updates', {})

                    # Extract missing fields from description
                    if updates.get('bedrooms') and not data.get('bedrooms'):
                        data['bedrooms'] = updates['bedrooms']
                        logger.info(f"  ✓ AI extracted bedrooms: {updates['bedrooms']}")

                    if updates.get('bathrooms') and not data.get('bathrooms'):
                        data['bathrooms'] = updates['bathrooms']
                        logger.info(f"  ✓ AI extracted bathrooms: {updates['bathrooms']}")

                    if updates.get('size_m2') and not data.get('size_m2'):
                        data['size_m2'] = updates['size_m2']
                        logger.info(f"  ✓ AI extracted size: {updates['size_m2']} m²")

                    # Clean description
                    if updates.get('cleaned_description'):
                        data['description'] = updates['cleaned_description']
                        logger.info(f"  ✓ AI cleaned description")

                    # Filter images (remove agent photos/logos)
                    if updates.get('filtered_images'):
                        try:
                            filtered = json.loads(updates['filtered_images'])
                            if len(filtered) < len(data.get('images', [])):
                                data['images'] = filtered
                                logger.info(f"  ✓ AI filtered images: {len(data.get('images', []))} -> {len(filtered)}")
                        except json.JSONDecodeError:
                            pass

                    # Extract features
                    if updates.get('features_extracted'):
                        data['features_extracted'] = updates['features_extracted']
                        logger.info(f"  ✓ AI extracted features")

                    self.ai_validated += 1
                else:
                    logger.warning(f"  ⚠️ AI validation failed")
                    self.ai_failed += 1

            except Exception as e:
                logger.error(f"AI validation error: {e}")
                self.ai_failed += 1

        # Save to database (parent method)
        super().save_property(data)


def main():
    parser = argparse.ArgumentParser(description='Scrape Grupal with Live AI Validation')
    parser.add_argument('--max-pages', type=int, default=150, help='Max pages per listing type (auto-stops when no more found)')
    parser.add_argument('--headless', action='store_true', default=True, help='Run in headless mode')
    parser.add_argument('--no-headless', dest='headless', action='store_false', help='Run with visible browser')
    parser.add_argument('--groq-api-key', type=str, default=os.getenv('GROQ_API_KEY', ''), help='Groq API key for AI validation')
    parser.add_argument('--no-ai', action='store_true', help='Disable AI validation')
    args = parser.parse_args()

    groq_key = None if args.no_ai else args.groq_api_key

    # Show initial count
    with db_session() as session:
        initial_count = session.query(Property).filter_by(source_site='inmobiliariagrupal').count()
        print(f"📊 Starting with {initial_count} Grupal properties in database")

    print("")
    print("=" * 70)
    print("🤖 GRUPAL SCRAPER WITH LIVE AI VALIDATION")
    print("=" * 70)
    print("")
    if groq_key:
        print("AI Features:")
        print("  ✓ Extract missing beds/baths from descriptions")
        print("  ✓ Clean descriptions (remove HTML, agent info)")
        print("  ✓ Filter images (remove agent photos/logos)")
        print("  ✓ Extract features (pool, gym, security, etc.)")
        print("")
    else:
        print("⚠️ AI validation disabled (use --no-ai to disable)")
        print("")

    scraper = AIEnhancedGrupalScraper(headless=args.headless, groq_api_key=groq_key)

    try:
        # Scrape sales (89 pages expected)
        print("🏠 Scraping SALES listings (up to 150 pages)...")
        print("   Auto-stops when no more properties found")
        print("")
        scraper.run(max_pages=args.max_pages, listing_type_name='sale')

        print("")
        print("🏘️ Scraping RENTAL listings (up to 150 pages)...")
        print("   Auto-stops when no more properties found")
        print("")
        # Scrape rentals
        scraper.run(max_pages=args.max_pages, listing_type_name='rent')

    except KeyboardInterrupt:
        print("\n⚠️ Interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
    finally:
        # Show final count
        with db_session() as session:
            final_count = session.query(Property).filter_by(source_site='inmobiliariagrupal').count()
            new_count = final_count - initial_count

            print("")
            print("=" * 70)
            print("✅ GRUPAL SCRAPE COMPLETE")
            print("=" * 70)
            print(f"  Added: {new_count} new properties")
            print(f"  Total Grupal properties: {final_count}")
            if groq_key:
                print(f"  AI validated: {scraper.ai_validated}")
                print(f"  AI failed: {scraper.ai_failed}")
            print("")


if __name__ == "__main__":
    main()
