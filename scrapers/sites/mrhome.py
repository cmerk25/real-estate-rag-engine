"""
MrHome.com.do Property Scraper
Real estate listings from mrhome.com.do
"""

import asyncio
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from playwright.async_api import async_playwright, Page, Browser

from core.database import db_session
from core.models import (
    Property, ScrapingLog,
    ListingType, PropertyType
)
from utils.progress_tracker import ProgressTracker
from services.update_service import UpdateService


class MrHomeScraper:
    """Scraper for mrhome.com.do real estate listings"""
    
    BASE_URL = "https://mrhome.com.do"
    SOURCE_NAME = "mrhome"
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self._playwright = None
    
    async def start_browser(self):
        """Start the Playwright browser"""
        self._playwright = await async_playwright().start()
        self.browser = await self._playwright.chromium.launch(headless=self.headless)
        context = await self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        self.page = await context.new_page()
        print(f"🌐 Browser started (headless={self.headless})")
    
    async def close_browser(self):
        """Close the browser properly"""
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()
        print("🌐 Browser closed")
    
    def parse_price(self, text: str) -> tuple:
        """Parse price string to extract amount and currency"""
        if not text:
            return None, 'USD'
        
        text = text.upper()
        
        # Determine currency
        if 'RD$' in text or 'DOP' in text:
            currency = 'DOP'
        else:
            currency = 'USD'
        
        # Extract number
        numbers = re.findall(r'[\d,]+\.?\d*', text.replace(',', ''))
        if numbers:
            try:
                return float(numbers[0].replace(',', '')), currency
            except (ValueError, TypeError):
                pass
        return None, currency
    
    def determine_listing_type(self, text: str) -> ListingType:
        """Determine if listing is for sale or rent"""
        text = (text or '').lower()
        if 'alquiler' in text or 'rent' in text:
            return ListingType.RENT
        return ListingType.SALE
    
    def determine_property_type(self, text: str) -> PropertyType:
        """Determine property type from text"""
        text = (text or '').lower()
        if 'apartamento' in text or 'apartment' in text:
            return PropertyType.APARTMENT
        elif 'casa' in text or 'house' in text or 'villa' in text:
            return PropertyType.HOUSE
        elif 'terreno' in text or 'solar' in text or 'land' in text:
            return PropertyType.LAND
        elif 'local' in text or 'comercial' in text or 'office' in text:
            return PropertyType.COMMERCIAL
        return PropertyType.OTHER
    
    async def get_listing_urls(self, listing_type: str = "comprar", max_pages: int = 5, start_page: int = 1) -> List[str]:
        """Get all property listing URLs from search pages
        
        Args:
            listing_type: 'comprar' for sales, 'alquilar' for rentals
            max_pages: Maximum pages to scrape
            start_page: Page to start from (for resume)
        """
        urls = []
        
        for page_num in range(start_page, max_pages + 1):
            if page_num == 1:
                url = f"{self.BASE_URL}/?s=&operacion={listing_type}"
            else:
                url = f"{self.BASE_URL}/?paged={page_num}&s=&operacion={listing_type}"
            
            print(f"📄 Fetching page {page_num}: {url}")
            
            try:
                await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
                await asyncio.sleep(3)
                
                # Get property links via JS
                page_urls = await self.page.evaluate('''() => {
                    const links = document.querySelectorAll('a.text-secondary.text-decoration-none');
                    return [...new Set([...links].map(l => l.href).filter(h => h.includes('/propiedad/')))];
                }''')
                
                if not page_urls:
                    print(f"   No listings found")
                    break
                
                new_urls = [u for u in page_urls if u not in urls]
                if not new_urls:
                    print(f"   No new listings found")
                    break
                urls.extend(new_urls)
                print(f"   Found {len(new_urls)} listings (Total: {len(urls)})")

                await asyncio.sleep(2)
                
            except Exception as e:
                print(f"   ⚠️ Error: {e}")
                break
        
        return urls
    
    async def scrape_property(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape a single property page"""
        try:
            print(f"🏠 Scraping: {url}")
            await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
            await asyncio.sleep(3)
            
            # Extract data via JavaScript
            data = await self.page.evaluate('''() => {
                const getText = (sel) => document.querySelector(sel)?.innerText?.trim() || null;
                
                // Get title
                const title = document.querySelector('h1')?.innerText?.trim() || null;
                
                // Get price - try multiple sources
                // 1. Unpack from #price attributes (most reliable)
                let price = null;
                const priceEl = document.querySelector('#price');
                if (priceEl && priceEl.getAttribute('price-format')) {
                    price = priceEl.getAttribute('price-format');
                } else if (priceEl) {
                    price = priceEl.innerText.trim();
                }
                
                // 2. Fallback to generic text search if needed
                if (!price) {
                    const priceSpan = document.querySelector('#propertyAmount');
                    if (priceSpan) price = priceSpan.innerText.trim();
                }

                // Get features using specific icons and classes
                let bedrooms = null, bathrooms = null, size = null, parking = null;
                
                const getFeatureText = (iconClass) => {
                    const el = document.querySelector(`.atrinfo_details .${iconClass}`);
                    return el ? el.closest('.atrinfo_details').innerText.trim() : null;
                };

                // Bedrooms (lucide-bed-double)
                const bedText = getFeatureText('lucide-bed-double');
                if (bedText) {
                    const match = bedText.match(/(\d+)/);
                    if (match) bedrooms = parseInt(match[1]);
                }

                // Bathrooms (lucide-bath)
                const bathText = getFeatureText('lucide-bath');
                if (bathText) {
                    const match = bathText.match(/(\d+(?:\.\d+)?)/);
                    if (match) bathrooms = parseFloat(match[1]);
                }

                // Parking (lucide-car-front)
                const parkText = getFeatureText('lucide-car-front');
                if (parkText) {
                    const match = parkText.match(/(\d+)/);
                    if (match) parking = parseInt(match[1]);
                }

                // Size (lucide-ruler-dimension-line)
                const sizeText = getFeatureText('lucide-ruler-dimension-line');
                if (sizeText) {
                    const match = sizeText.match(/([\d,.]+)/);
                    if (match) size = parseFloat(match[1].replace(',', ''));
                }
                
                // Get location
                const location = document.querySelector('.location')?.innerText?.trim() || null;
                
                // Get description
                const descHeading = [...document.querySelectorAll('h2, h3, h4')].find(
                    h => h.innerText.toLowerCase().includes('descripción')
                );
                let description = null;
                if (descHeading && descHeading.nextElementSibling) {
                    description = descHeading.nextElementSibling.innerText?.trim();
                }
                
                // Get images
                const images = [...document.querySelectorAll('a[href*="cloudfront.net"] img, img[src*="cloudfront"]')]
                    .map(img => img.src || img.closest('a')?.href)
                    .filter(src => src && !src.includes('logo'));
                
                return {
                    title,
                    price,
                    bedrooms,
                    bathrooms,
                    size,
                    parking,
                    location,
                    description,
                    images
                };
            }''')
            
            if data:
                data['url'] = url
                data['source_site'] = self.SOURCE_NAME
            
            return data
            
        except Exception as e:
            print(f"   [ERROR] Error scraping: {e}")
            return None
    
    def save_property(self, data: Dict[str, Any], session, update_service: UpdateService = None) -> Optional[Property]:
        """Save or update property to database using UpdateService"""
        if not data.get('title'):
            return None

        # Parse price
        price, currency = self.parse_price(data.get('price', ''))

        # Parse bathrooms as float (supports 3.5 etc.)
        raw_baths = data.get('bathrooms')
        bathrooms = None
        if raw_baths is not None:
            try:
                bathrooms = float(raw_baths)
            except (ValueError, TypeError):
                pass

        # Prepare property data
        property_data = {
            'title': data.get('title', '')[:500],
            'description': data.get('description'),
            'price': price,
            'price_currency': currency,
            'bedrooms': data.get('bedrooms'),
            'bathrooms': bathrooms,
            'construction_size': data.get('size'),
            'parking_spots': data.get('parking'),
            'sector': data.get('location'),
            'listing_type': ListingType.RENT if data.get('listingType') == 'rent' else ListingType.SALE,
            'property_type': self.determine_property_type(data.get('title', '')),
            'image_urls': data.get('images', [])
        }
        
        # Use UpdateService if provided
        if update_service:
            prop, action = update_service.save_or_update(
                session=session,
                source_url=data['url'],
                data=property_data,
                agent_data=None  # MrHome doesn't expose agent info
            )
            return prop
        
        # Legacy behavior
        existing = session.query(Property).filter_by(source_url=data['url']).first()
        if existing:
            print(f"   ⏭️ Already exists: {data['title'][:40]}...")
            return None
        
        # Create property
        prop = Property(
            source_site=self.SOURCE_NAME,
            source_url=data['url'],
            **property_data
        )
        
        session.add(prop)
        print(f"   [OK] SAVED: {data['title'][:50]}...")
        return prop
    
    async def run(self, max_pages: int = 5, listing_type: str = "all", fresh_start: bool = False, update_mode: bool = False):
        """Run the scraper with resume capability
        
        Args:
            max_pages: Maximum pages per listing type
            listing_type: 'sale', 'rent', or 'all'
            fresh_start: If True, ignore saved progress
            update_mode: If True, use UpdateService to track changes
        """
        
        # Initialize UpdateService
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None
        
        # Determine types to process
        types_to_process = ['sale', 'rent'] if listing_type == 'all' else [listing_type]
        
        try:
            await self.start_browser()
            
            for current_type in types_to_process:
                # Setup operation
                operation = 'alquilar' if current_type == 'rent' else 'comprar'
                print(f"\n{'='*60}")
                print(f"[START] MrHome.com.do Scraper ({current_type.upper()}) {'[UPDATE MODE]' if update_mode else ''}")
                print(f"{'='*60}\n")
                
                # Initialize progress for this specific type
                progress = ProgressTracker(self.SOURCE_NAME, current_type)
                
                # Check for resume
                start_page = 1
                initial_count = 0
                if not fresh_start:
                    start_page, last_url, initial_count = progress.get_resume_point()
                    if start_page > 1:
                        print(f"   🔄 Resuming from page {start_page}")
                
                saved = initial_count
                errors = 0
                current_loop_page = start_page # Use local var for loop
                
                # Create log
                with db_session() as session:
                    log = ScrapingLog(source_site=self.SOURCE_NAME, status=f'running_{current_type}')
                    session.add(log)
                    session.flush()
                    log_id = log.id

                urls = await self.get_listing_urls(operation, max_pages, start_page)
                print(f"\n📋 Found {len(urls)} properties to process\n")
                
                for i, url in enumerate(urls, 1):
                    print(f"\n[{i}/{len(urls)}]", end=" ")
                    try:
                        data = await self.scrape_property(url)
                        if data:
                            data['listingType'] = current_type
                        if data and data.get('title'):
                            with db_session() as session:
                                if self.save_property(data, session, update_service):
                                    saved += 1
                                    progress.save_progress(current_loop_page, url, saved)
                        await asyncio.sleep(2)
                    except Exception as e:
                        print(f"   [ERROR] {e}")
                        errors += 1
                        if update_service:
                            update_service.stats["errors"] += 1
                    
                    # Update page estimate
                    if i % 12 == 0:
                        current_loop_page += 1
                
                # Mark complete for this type
                progress.mark_complete(saved)
                
                # Update log
                with db_session() as session:
                    log = session.query(ScrapingLog).get(log_id)
                    if log:
                        log.completed_at = datetime.utcnow()
                        log.status = 'completed'
                        log.properties_found = len(urls)
                        log.properties_new = saved - initial_count
                        log.errors_count = errors
                        if update_service:
                            log.properties_updated = update_service.stats.get("updated", 0)
                
                print(f"\n[OK] Finished {current_type} - Saved: {saved} | Errors: {errors}")

            # Print global summary if update service
            if update_service:
                update_service.print_summary()
                
        except KeyboardInterrupt:
            print(f"\n⚠️ Interrupted!")
        finally:
            await self.close_browser()


async def main():
    scraper = MrHomeScraper(headless=False)
    await scraper.run(max_pages=2)

if __name__ == "__main__":
    asyncio.run(main())
