"""
TuCasaRD Scraper - Extracts property listings from tucasard.com
"""

import asyncio
import json
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from core.database import db_session
from core.models import (
    Property, Agent, ScrapingLog,
    ListingType, PropertyType
)
from utils.progress_tracker import ProgressTracker
from services.update_service import UpdateService


class TuCasaRDScraper:
    """Scraper for tucasard.com"""
    
    BASE_URL = "https://tucasard.com"
    SOURCE_NAME = "tucasard"
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser = None
        self.context = None
        self.page = None
        self.playwright = None
        
    async def start_browser(self):
        """Initialize Playwright browser"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        self.context = await self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        self.page = await self.context.new_page()
        print("Browser started")
        
    async def close_browser(self):
        """Close browser safely"""
        try:
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
            print("Browser closed")
        except Exception:
            pass
    
    def parse_price(self, price_str: str) -> tuple:
        """Parse price string to float and currency"""
        if not price_str:
            return None, "USD"
        
        currency = "DOP" if "RD" in price_str else "USD"
        
        # Extract numbers
        numbers = re.findall(r'[\d,]+', price_str)
        if numbers:
            try:
                # Take the largest number (likely the price)
                price = max([float(n.replace(',', '')) for n in numbers])
                return price, currency
            except (ValueError, TypeError):
                pass
        return None, currency
    
    def parse_listing_type(self, text: str) -> Optional[ListingType]:
        """Parse listing type from text"""
        if not text:
            return None
        text = text.lower()
        if 'venta' in text or 'sale' in text:
            return ListingType.SALE
        elif 'alquiler' in text or 'renta' in text or 'rent' in text:
            return ListingType.RENT
        return None
    
    def parse_property_type(self, text: str) -> Optional[PropertyType]:
        """Parse property type from text"""
        if not text:
            return None
        text = text.lower()
        if 'apartamento' in text:
            return PropertyType.APARTMENT
        elif 'casa' in text:
            return PropertyType.HOUSE
        elif 'villa' in text:
            return PropertyType.VILLA
        elif 'penthouse' in text:
            return PropertyType.PENTHOUSE
        elif 'terreno' in text or 'solar' in text:
            return PropertyType.LAND
        return PropertyType.OTHER

    async def get_listing_urls(self, page_url: str, max_pages: int = 5, start_page: int = 1) -> List[str]:
        """Get all property listing URLs
        
        Args:
            page_url: Base URL for listings
            max_pages: Maximum pages to scrape
            start_page: Page to start from (for resume)
        """
        urls = []
        
        for page_num in range(start_page, max_pages + 1):
            url = f"{page_url}?page={page_num}" if '?' not in page_url else f"{page_url}&page={page_num}"
            print(f"📄 Fetching page {page_num}: {url}")
            
            try:
                await self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
                await asyncio.sleep(4)  # Wait for React
                
                # Get links via JS
                page_urls = await self.page.evaluate('''() => {
                    const links = document.querySelectorAll('a[href*="/propiedad/"]');
                    return [...new Set([...links].map(l => l.href))];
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
            await asyncio.sleep(4)
            
            # Simple extraction - get full page text and parse with Python
            page_data = await self.page.evaluate('''() => {
                const data = {};
                
                // Title - Priority 1: H1 tag
                const h1 = document.querySelector('h1');
                if (h1 && h1.innerText.length > 5 && !/tucasard|bienvenidos|propiedades/i.test(h1.innerText)) {
                    data.title = h1.innerText.trim();
                } else {
                    // Title - Priority 2: Look for specific property title classes common in AlterEstate
                    const titleClass = document.querySelector('.property-title, .listing-title, .detail-title');
                    if (titleClass) {
                        data.title = titleClass.innerText.trim();
                    } else {
                        // Title - Priority 3: Search divs/h2/h3 but exclude header/nav/footer
                        const candidateEls = [...document.querySelectorAll('div, h2, h3')];
                        for (const el of candidateEls) {
                            // Skip if in header/nav/footer
                            if (el.closest('header') || el.closest('nav') || el.closest('footer')) continue;
                            
                            const text = el.innerText.trim();
                            
                            // Skip very long text or very short
                            if (text.length > 10 && text.length < 150) {
                                // Check for property keywords
                                if (/^(apartamento|casa|villa|penthouse|terreno|solar|proyecto|local|edificio)\s/i.test(text)) {
                                    // Get just the first line
                                    data.title = text.split('\\n')[0].trim();
                                    break;
                                }
                            }
                        }
                    }
                }
                
                // Title - Priority 4: Document Title (Browser Tab)
                if (!data.title || data.title === "N/A" || data.title.length < 5) {
                    let pageTitle = document.title;
                    // Remove common suffixes
                    pageTitle = pageTitle.split('|')[0].trim();
                    pageTitle = pageTitle.split('-')[0].trim(); 
                    if (pageTitle.length > 5) {
                        data.title = pageTitle;
                    }
                }
                
                // Full page text for parsing
                data.fullText = document.body.innerText;
                
                // Contact links
                const telLink = document.querySelector('a[href^="tel:"]');
                data.phone = telLink ? telLink.href.replace('tel:', '') : null;
                
                const mailLink = document.querySelector('a[href^="mailto:"]');
                data.email = mailLink ? mailLink.href.replace('mailto:', '') : null;
                
                const waLink = document.querySelector('a[href*="whatsapp"]');
                data.whatsapp = waLink ? waLink.href : null;
                
                // Agent Name - usually in h4 tags near contact info
                // Look for h4 that is NOT a section header
                const h4s = [...document.querySelectorAll('h4, h5')];
                for (const h4 of h4s) {
                    const text = h4.innerText.trim();
                    if (text && text.length > 3 && text.length < 50 
                        && !/resumen|descripción|ubicación|características|propiedades|contacto/i.test(text)) {
                        // If it's near a contact button, it's likely the agent
                        if (h4.closest('div').querySelector('a[href^="tel:"], a[href*="whatsapp"]')) {
                            data.agent_name = text;
                            break;
                        }
                    }
                }
                if (!data.agent_name) {
                    // Fallback: look for "Agente" or similar
                    const agentLabel = [...document.querySelectorAll('span, p, div')].find(el => el.innerText.includes('Agente:'));
                    if (agentLabel) {
                        data.agent_name = agentLabel.innerText.replace('Agente:', '').trim();
                    }
                }
                
                // Images - TuCasaRD uses cloudfront for images
                const images = [];
                
                // Check all img tags
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src;
                    if (src && (src.includes('cloudfront') || src.includes('cloudinary')) 
                        && !src.includes('logo') && !src.includes('icon') && !src.includes('avatar')) {
                        images.push(src);
                    }
                });
                
                // Also check background images (carousel often uses these)
                document.querySelectorAll('div').forEach(div => {
                    const bg = window.getComputedStyle(div).backgroundImage;
                    if (bg && bg !== 'none') {
                        const match = bg.match(/url\\([\"']?([^\"']+)[\"']?\\)/);
                        if (match && (match[1].includes('cloudfront') || match[1].includes('cloudinary'))) {
                            images.push(match[1]);
                        }
                    }
                });
                
                // Remove duplicates and limit
                data.images = [...new Set(images)].slice(0, 50);
                
                // URL ID
                const match = window.location.pathname.match(/(\\d+)$/);
                data.source_id = match ? match[1] : null;
                
                // Listing Type specific search (Breadcrumbs/Badges)
                const breadcrumbs = [...document.querySelectorAll('.breadcrumb, .breadcrumbs, nav[aria-label="breadcrumb"] li, .current-item')].map(e => e.innerText.toLowerCase());
                const badge = [...document.querySelectorAll('.badge, .label, .status')].map(e => e.innerText.toLowerCase());
                
                const typeText = [...breadcrumbs, ...badge].join(' ');
                if (typeText.includes('venta')) data.listing_type_specific = 'sale';
                else if (typeText.includes('alquiler') || typeText.includes('renta')) data.listing_type_specific = 'rent';
                
                return data;
            }''')
            
            page_data['source_url'] = url
            
            # Parse details from full text using Python regex (more reliable)
            text = page_data.get('fullText', '')
            
            # Price
            price_match = re.search(r'(US\$|RD\$)\s*([\d,]+)', text)
            if price_match:
                page_data['price_text'] = price_match.group(0)
            
            # Bedrooms
            bed_match = re.search(r'(\d+)\s*(?:Habitaci|Dormitori)', text, re.I)
            if bed_match:
                page_data['bedrooms'] = int(bed_match.group(1))
            
            # Bathrooms (stored as float to preserve .5 values)
            bath_match = re.search(r'([\d.]+)\s*Baño', text, re.I)
            if bath_match:
                page_data['bathrooms'] = float(bath_match.group(1))
            
            # Parking
            park_match = re.search(r'(\d+)\s*Parqueo', text, re.I)
            if park_match:
                page_data['parking'] = int(park_match.group(1))
            
            # Size
            size_match = re.search(r'(\d[\d,.]*)\s*(?:m²|m2|metros)', text, re.I)
            if size_match:
                try:
                    size_str = size_match.group(1).replace(',', '').replace('.', '', size_match.group(1).count('.') - 1)
                    if size_str and size_str != '.':
                        page_data['size'] = float(size_str)
                except (ValueError, TypeError):
                    pass
            
            # Location
            city_match = re.search(r'Ciudad[:\s]+([^\n]+)', text, re.I)
            if city_match:
                page_data['city'] = city_match.group(1).strip()
            
            sector_match = re.search(r'Sector[:\s]+([^\n]+)', text, re.I)
            if sector_match:
                page_data['sector'] = sector_match.group(1).strip()
            
            # Types
            if page_data.get('listing_type_specific'):
                 page_data['listing_type'] = page_data['listing_type_specific']
            else:
                 page_data['listing_type'] = 'sale' if 'venta' in text.lower() else ('rent' if 'alquiler' in text.lower() else None)
                 
            page_data['property_type'] = 'apartamento' if 'apartamento' in text.lower() else ('casa' if 'casa' in text.lower() else None)
            
            print(f"   ✓ Title: {page_data.get('title', 'N/A')[:40]}...")
            
            return page_data
            
        except Exception as e:
            print(f"   [ERROR] Error: {e}")
            return None

    def save_property(self, data: Dict[str, Any], session: Session, update_service: UpdateService = None) -> Optional[Property]:
        """Save or update scraped property to database using UpdateService"""
        if not data.get('title'):
            return None
        
        # Parse price
        price, currency = self.parse_price(data.get('price_text', ''))
        
        # Prepare property data for UpdateService
        property_data = {
            'title': data['title'],
            'source_id': data.get('source_id'),
            'price': price,
            'price_currency': currency,
            'listing_type': self.parse_listing_type(data.get('listing_type')),
            'property_type': self.parse_property_type(data.get('property_type')),
            'sector': data.get('sector'),
            'city': data.get('city'),
            'bedrooms': data.get('bedrooms'),
            'bathrooms': data.get('bathrooms'),
            'parking_spots': data.get('parking'),
            'construction_size': data.get('size'),
            'image_urls': data.get('images', [])
        }
        
        # Prepare agent data
        agent_data = None
        if data.get('phone') or data.get('email') or data.get('agent_name'):
            agent_data = {
                'name': data.get('agent_name', 'TuCasaRD Agent'),
                'phone': data.get('phone'),
                'email': data.get('email'),
                'whatsapp': data.get('whatsapp')
            }
        
        # Use UpdateService if provided
        if update_service:
            prop, action = update_service.save_or_update(
                session=session,
                source_url=data['source_url'],
                data=property_data,
                agent_data=agent_data
            )
            return prop
        
        # Fallback to legacy behavior (for backward compatibility)
        existing = session.query(Property).filter_by(source_url=data['source_url']).first()
        if existing:
            print(f"   ⏭️ Already exists")
            return existing
        
        # Create agent if we have contact info
        agent_id = None
        if agent_data:
            agent = session.query(Agent).filter_by(
                phone=agent_data.get('phone'),
                source_site=self.SOURCE_NAME
            ).first()
            
            if not agent:
                agent = Agent(**agent_data, source_site=self.SOURCE_NAME)
                session.add(agent)
                session.flush()
            agent_id = agent.id
        
        # Create property
        prop = Property(
            source_site=self.SOURCE_NAME,
            source_url=data['source_url'],
            agent_id=agent_id,
            scraped_at=datetime.utcnow(),
            **property_data
        )
        
        session.add(prop)
        print(f"   [OK] SAVED to database")
        return prop


    async def run(self, listing_url: str = None, max_pages: int = 3, listing_type: str = "all", fresh_start: bool = False, update_mode: bool = False):
        """Run the scraper matching the robust logic of other scrapers"""
        
        # Determine which operations to run
        operations = []
        if listing_type == 'all':
            operations = [
                ('sale', '1'), 
                ('rent', '2')
            ]
        elif listing_type == 'sale':
            operations = [('sale', '1')]
        elif listing_type == 'rent':
            operations = [('rent', '2')]
        else:
            operations = [('sale', '1')]

        # Initialize UpdateService if needed
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None

        # Log start
        with db_session() as session:
            log = ScrapingLog(source_site=self.SOURCE_NAME, status='running')
            session.add(log)
            session.flush()
            log_id = log.id

        total_saved = 0
        total_errors = 0
        
        try:
            await self.start_browser()
            
            for op_name, op_code in operations:
                print(f"\n{'='*60}")
                print(f"🔄 Starting run for: {op_name.upper()}")
                print(f"{'='*60}\n")
                
                # Construct URL with Listing Type filter
                # listing_type=1 (Venta), listing_type=2 (Alquiler)
                current_url = f"{self.BASE_URL}/propiedades?listing_type={op_code}"
                
                urls = await self.get_listing_urls(current_url, max_pages, 1)
                print(f"\n📋 Found {len(urls)} {op_name} properties to process\n")
                
                for i, url in enumerate(urls, 1):
                    print(f"\n[{op_name.upper()} {i}/{len(urls)}]", end=" ")
                    try:
                        data = await self.scrape_property(url)
                        if data and data.get('title'):
                            # Enforce listing type (use string, not enum - parse_listing_type expects string)
                            data['listing_type'] = op_name
                                
                            with db_session() as session:
                                if self.save_property(data, session, update_service):
                                    total_saved += 1
                        await asyncio.sleep(1)
                    except Exception as e:
                        print(f"   [ERROR] {e}")
                        total_errors += 1
                        if update_service:
                            update_service.stats["errors"] += 1

            # Mark complete
            with db_session() as session:
                log = session.query(ScrapingLog).get(log_id)
                if log:
                    log.completed_at = datetime.utcnow()
                    log.status = 'completed'
                    log.properties_new = total_saved
                    log.errors_count = total_errors
                    if update_service:
                        log.properties_updated = update_service.stats.get("updated", 0)

            if update_service:
                update_service.print_summary()
            else:
                print(f"\n[OK] DONE! Total Saved: {total_saved} | Errors: {total_errors}")

        except Exception as e:
            print(f"\n[ERROR] CRITICAL ERROR: {e}")
        finally:
            await self.close_browser()



async def main():
    scraper = TuCasaRDScraper(headless=False)
    await scraper.run(max_pages=1)

if __name__ == "__main__":
    asyncio.run(main())
