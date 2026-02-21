"""
Mudaté.net Property Scraper
Real estate listings from mudate.net
"""

import asyncio
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from playwright.async_api import async_playwright, Page, Browser

from core.database import db_session
from core.models import (
    Property, Agent, ScrapingLog,
    ListingType, PropertyType
)
from utils.progress_tracker import ProgressTracker
from services.update_service import UpdateService


class MudateScraper:
    """Scraper for mudate.net real estate listings"""
    
    BASE_URL = "https://mudate.net"
    SOURCE_NAME = "mudate"
    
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
    
    async def get_listing_urls(self, listing_type: str = "sale", max_pages: int = 5, start_page: int = 1) -> List[str]:
        """Get all property listing URLs from search pages
        
        Args:
            listing_type: 'sale' (listing_type=1) or 'rent' (listing_type=2)
            max_pages: Maximum pages to scrape
            start_page: Page to start from (for resume)
        """
        urls = []
        
        # Mudaté uses listing_type=1 for sales, listing_type=2 for rentals
        type_param = 1 if listing_type == "sale" else 2
        
        for page_num in range(start_page, max_pages + 1):
            url = f"{self.BASE_URL}/propiedades?listing_type={type_param}&page={page_num}&page_size=30"
            print(f"📄 Fetching page {page_num}: {url}")
            
            try:
                await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
                await asyncio.sleep(3)  # Wait for React
                
                # Get property links via JS
                page_urls = await self.page.evaluate('''() => {
                    const links = document.querySelectorAll('a[href*="/p/"]');
                    return [...new Set([...links].map(l => l.href).filter(h => /\/p\/[^"\'>\s]+-\d+/.test(h)))];
                }''')
                
                if not page_urls:
                    print(f"   No listings found")
                    break
                
                new_urls = [u for u in page_urls if u not in urls]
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
            
            # Scroll to trigger lazy loading
            await self.page.evaluate('window.scrollTo(0, document.body.scrollHeight / 2)')
            await asyncio.sleep(6)  # Increased wait for images to load
            
            data = await self.page.evaluate('''() => {
                    const getText = (selector) => {
                        const el = document.querySelector(selector);
                        return el ? el.innerText.trim() : null;
                    };
                    
                    let title = getText('h1');
                    if (!title) title = getText('h1.property-title');
                    if (!title) title = document.title;
                    if (!title) {
                        const ogTitle = document.querySelector('meta[property="og:title"]');
                        if (ogTitle) title = ogTitle.content;
                    }
                    
                    // Features are often in a list
                    let price = null;
                    let currency = 'USD';
                    let bedrooms = null;
                    let bathrooms = null;
                    let size = null;
                    let parking = null;
                    let sector = null;
                    
                    // Try generic selectors first
                    const getFeature = (iconClass) => {
                         // Find element with icon
                         const icon = document.querySelector(`i.${iconClass}, span.${iconClass}`);
                         if (icon && icon.parentElement) {
                             return icon.parentElement.innerText.trim();
                         }
                         return null;
                    };

                    // Header Price
                    const headerPrice = document.querySelector('h2.text-primary, .property-price, .price');
                    if (headerPrice) {
                        const txt = headerPrice.innerText;
                        if (!price) {
                            const nums = txt.match(/[\d,.]+/);
                            if (nums) price = parseFloat(nums[0].replace(/,/g, ''));
                        }
                        if (txt.includes('RD') || txt.includes('DOP')) currency = 'DOP';
                    }

                    // Features via classes/icons (often reliable)
                    // Beds
                    if (!bedrooms) {
                        const bedTxt = getFeature('flaticon-bed') || getFeature('fa-bed');
                        if (bedTxt) bedrooms = parseInt(bedTxt.match(/\d+/)[0]);
                    }
                    // Baths
                    if (!bathrooms) {
                        const bathTxt = getFeature('flaticon-bath') || getFeature('fa-bath');
                        if (bathTxt) bathrooms = parseFloat(bathTxt.match(/[\d.]+/)[0]);
                    }
                     // Parking
                    if (!parking) {
                        const ParkTxt = getFeature('flaticon-car') || getFeature('fa-car');
                        if (ParkTxt) parking = parseInt(ParkTxt.match(/\d+/)[0]);
                    }
                    // Area
                    if (!size) {
                         const areaTxt = getFeature('flaticon-ruler') || getFeature('fa-ruler');
                         if (areaTxt) size = parseFloat(areaTxt.match(/[\d,.]+/)[0].replace(/,/g, ''));
                    }

                    // Fallback to List parsing if still missing
                    document.querySelectorAll('ul li').forEach(li => {
                        const text = li.innerText;
                        
                        if (!price && text.includes('Precio')) {
                            const nums = text.match(/[\d,.]+/);
                            if (nums) price = parseFloat(nums[0].replace(/,/g, ''));
                            if (text.includes('RD') || text.includes('DOP')) currency = 'DOP';
                        }
                        else if (!bedrooms && (text.includes('Habitaciones') || text.includes('Habitación'))) {
                            const nums = text.match(/\d+/);
                            if (nums) bedrooms = parseInt(nums[0]);
                        }
                        else if (!bathrooms && (text.includes('Baños') || text.includes('Baño'))) {
                            const nums = text.match(/[\d.]+/);
                            if (nums) bathrooms = parseFloat(nums[0]);
                        }
                        else if (!parking && text.includes('Parqueo')) {
                            const nums = text.match(/\d+/);
                            if (nums) parking = parseInt(nums[0]);
                        }
                        else if (!size && (text.includes('Construcción') || text.includes('Metros'))) {
                            const nums = text.match(/[\d,.]+/);
                            if (nums) size = parseFloat(nums[0].replace(/,/g, ''));
                        }
                        else if (text.includes('Ubicación') || text.includes('Sector')) {
                             sector = text.replace('Ubicación:', '').replace('Sector:', '').trim();
                        }
                    });

                    // Location from specific element
                    if (!sector) {
                        const locEl = document.querySelector('.location, .property-location');
                        if (locEl) sector = locEl.innerText.trim();
                    }
                    if (!price) {
                         const priceHeader = document.querySelector('h2.font-bold'); // Common class
                         if (priceHeader) {
                             const text = priceHeader.innerText;
                             const nums = text.match(/[\d,.]+/);
                             if (nums) price = parseFloat(nums[0].replace(/,/g, ''));
                             if (text.includes('RD') || text.includes('DOP')) currency = 'DOP';
                         }
                    }

                    // === FINAL FALLBACK: FULL TEXT REGEX ===
                    if (!price || !bedrooms || !bathrooms) {
                        const fullText = document.body.innerText;
                        
                        // Price
                        if (!price) {
                            const pMatch = fullText.match(/(?:US\$|USD|RD\$|DOP)\s*([\d,]+)/i);
                            if (pMatch) {
                                price = parseFloat(pMatch[1].replace(/,/g, ''));
                                if (pMatch[0].includes('RD') || pMatch[0].includes('DOP')) currency = 'DOP';
                            }
                        }
                        
                        // Beds
                        if (!bedrooms) {
                            const bedMatch = fullText.match(/(\d+)\s*(?:Habitaci|Dormitori|Bed|Recamara)/i);
                            if (bedMatch) bedrooms = parseInt(bedMatch[1]);
                        }
                        
                        // Baths
                        if (!bathrooms) {
                            const bathMatch = fullText.match(/(\d+(?:\.\d+)?)\s*(?:Baño|Bath)/i);
                            if (bathMatch) bathrooms = parseFloat(bathMatch[1]);
                        }
                        
                        // Parking
                        if (!parking) {
                            const parkMatch = fullText.match(/(\d+)\s*(?:Parqueo|Estacionamiento)/i);
                            if (parkMatch) parking = parseInt(parkMatch[1]);
                        }
                        
                        // Area
                        if (!size) {
                            const areaMatch = fullText.match(/([\d,.]+)\s*(?:Mt|m2|Mts)/i);
                            if (areaMatch) size = parseFloat(areaMatch[1].replace(/,/g, ''));
                        }
                    }

                    // === Image Extraction ===
                    const images = [];
                    
                    // 1. High Priority: Carousel Images (User verified)
                    document.querySelectorAll('.carousel-cell img').forEach(img => {
                         let src = img.getAttribute('src') || img.getAttribute('data-src') || img.getAttribute('data-flickity-lazyload');
                         if (src) images.push(src);
                    });

                    // 2. Broad search (Fallback & Thumbnails)
                    if (images.length === 0) { 
                        console.log("DEBUG: No carousel images found, trying broad search...");
                        document.querySelectorAll('img').forEach(img => {
                             let src = img.getAttribute('src') || img.getAttribute('data-src') || img.getAttribute('data-flickity-lazyload');
                             if (!src) return;
                             images.push(src);
                        });
                    }
                    
                    // 3. Background images (last resort)
                    document.querySelectorAll('div').forEach(div => {
                        const style = div.getAttribute('style');
                        if (style && style.includes('background-image')) {
                            const match = style.match(/url\(['"]?(.*?)['"]?\)/);
                            if (match) images.push(match[1]);
                        }
                    });

                    // === Filtering & Cleaning ===
                    const validImages = [];
                    const seen = new Set();

                    for (let src of images) {
                        if (!src) continue;
                        if (src.startsWith('/')) src = window.location.origin + src;

                        // Deduplicate
                        if (seen.has(src)) continue;
                        seen.add(src);

                        // Strict Exclusion Rules
                        const lowerSrc = src.toLowerCase();
                        if (lowerSrc.endsWith('.svg') || 
                            lowerSrc.includes('whatsapp') || 
                            lowerSrc.includes('ic_') || 
                            lowerSrc.includes('logo') || 
                            lowerSrc.includes('icon') || 
                            lowerSrc.includes('avatar') || 
                            lowerSrc.includes('profile') || 
                            lowerSrc.includes('facebook') || 
                            lowerSrc.includes('twitter') || 
                            lowerSrc.includes('youtube') ||
                            lowerSrc.includes('instagram')) {
                            continue;
                        }

                        // Must be from likely property domains
                        if (src.includes('cloudfront.net') || (src.includes('mudate.net/assets') && !src.includes('theme'))) {
                            validImages.push(src);
                        }
                    }
                    
                    // Limit to 15 images
                    const limitedImages = validImages.slice(0, 15);

                    return {
                        title: title,
                        price: price,
                        rawPrice: price,
                        currency: currency,
                        bedrooms: bedrooms,
                        bathrooms: bathrooms,
                        size: size,
                        parking: parking,
                        sector: sector,
                        images: limitedImages,
                        fallback: true
                    };
                }''')

            if data and data.get('title'):
                print(f"   [OK] Extracted: Price={data.get('rawPrice')} Beds={data.get('bedrooms')}")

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
        if data.get('rawPrice') and data.get('currency'):
            price = float(data['rawPrice']) if data['rawPrice'] else None
            currency = data['currency']
        else:
            price, currency = self.parse_price(data.get('price', ''))
        
        # Determine listing type
        listing_type = ListingType.RENT if data.get('listingType') == 'rent' else ListingType.SALE
        
        # Prepare property data
        property_data = {
            'title': data.get('title', '')[:500],
            'description': data.get('description'),
            'price': price,
            'price_currency': currency,
            'bedrooms': data.get('bedrooms'),
            'bathrooms': data.get('bathrooms'),
            'construction_size': data.get('size'),
            'parking_spots': data.get('parking'),
            'sector': data.get('sector'),
            'city': data.get('city'),
            'listing_type': listing_type,
            'property_type': self.determine_property_type(data.get('title', '')),
            'image_urls': data.get('images', [])
        }
        
        # Prepare agent data
        agent_data = None
        if data.get('agentName'):
            agent_data = {
                'name': data['agentName'],
                'phone': data.get('agentPhone'),
                'email': data.get('agentEmail')
            }
        
        # Use UpdateService if provided
        if update_service:
            prop, action = update_service.save_or_update(
                session=session,
                source_url=data['url'],
                data=property_data,
                agent_data=agent_data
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
        
        # Handle agent
        if agent_data:
            agent = session.query(Agent).filter_by(
                name=agent_data['name'],
                source_site=self.SOURCE_NAME
            ).first()
            
            if not agent:
                agent = Agent(**agent_data, source_site=self.SOURCE_NAME)
                session.add(agent)
                session.flush()
            
            prop.agent_id = agent.id
        
        session.add(prop)
        print(f"   [OK] SAVED: {data['title'][:50]}...")
        return prop
    
    async def run(self, max_pages: int = 5, listing_type: str = "all", fresh_start: bool = False, update_mode: bool = False):
        """Run the scraper with resume capability
        
        Args:
            max_pages: Maximum pages to scrape
            listing_type: 'sale', 'rent', or 'all'
            fresh_start: If True, ignore saved progress
            update_mode: If True, use UpdateService to track changes
        """
        
        # Initialize UpdateService
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None
        
        # Determine types
        types_to_process = ['sale', 'rent'] if listing_type == 'all' else [listing_type]
        
        try:
            await self.start_browser()
            
            for current_type in types_to_process:
                # Determine operation type for URL
                if current_type == 'rent':
                    operation = 'rent'
                    type_label = 'Alquiler'
                else:
                    operation = 'sale'
                    type_label = 'Venta'
                
                print(f"\n{'='*60}")
                print(f"[START] Mudaté.net Scraper ({type_label}) {'[UPDATE MODE]' if update_mode else ''}")
                print(f"{'='*60}\n")
                
                # Initialize progress for THIS type
                progress = ProgressTracker(self.SOURCE_NAME, current_type)
                
                # Check for resume
                start_page = 1
                initial_count = 0
                if not fresh_start:
                    start_page, last_url, initial_count = progress.get_resume_point()
                    if start_page > 1:
                        print(f"   🔄 Resuming from page {start_page} ({initial_count} scraped)")
                
                # Create log
                with db_session() as session:
                    log = ScrapingLog(source_site=self.SOURCE_NAME, status=f'running_{current_type}')
                    session.add(log)
                    session.flush()
                    log_id = log.id
                
                saved = initial_count
                errors = 0
                current_loop_page = start_page
                
                urls = await self.get_listing_urls(operation, max_pages, start_page)
                print(f"\n📋 Found {len(urls)} properties to process\n")
                
                for i, url in enumerate(urls, 1):
                    # Progress indicator
                    print(f"[{i}/{len(urls)}]", end=" " if i % 5 != 0 else "\n")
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
                    if i % 30 == 0:
                        current_loop_page += 1
                
                # Mark complete for type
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
                            
                print(f"\n[OK] Finished {type_label} - Saved: {saved} | Errors: {errors}")
            
            # Global summary
            if update_service:
                update_service.print_summary()
            
        except KeyboardInterrupt:
            print(f"\n⚠️ Interrupted!")
        finally:
            await self.close_browser()


async def main():
    scraper = MudateScraper(headless=False)
    await scraper.run(max_pages=2)

if __name__ == "__main__":
    asyncio.run(main())
