import re
import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from playwright.async_api import async_playwright

from scrapers.base_scraper import BaseScraper
from core.database import db_session
from core.models import ListingType, PropertyType
from services.update_service import UpdateService

logger = logging.getLogger(__name__)

class GrupalScraper(BaseScraper):
    """Scraper for Inmobiliariagrupal.com"""
    
    BASE_URL = "https://www.inmobiliariagrupal.com"
    SOURCE_NAME = "inmobiliariagrupal"
    
    def __init__(self, headless: bool = True):
        super().__init__(headless)
        self.update_service = UpdateService(self.SOURCE_NAME)

    async def start_browser(self):
        """Override start_browser to use fixed Windows UA for better compatibility"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled"]
        )
        
        # Fixed Windows UA matching the user's OS likelihood
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
        self.context = await self.browser.new_context(
            user_agent=ua,
            viewport={'width': 1920, 'height': 1080},
            locale='es-ES',
            timezone_id='America/Santo_Domingo',
            ignore_https_errors=True
        )
        
        # Anti-detection scripts
        await self.context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        await self.context.add_init_script("Object.defineProperty(navigator, 'platform', {get: () => 'Win32'})")
        
        self.page = await self.context.new_page()
        logger.info("Browser started (Grupal Customized)")

    async def get_listing_urls(self, listing_type_id: int, max_pages: int = 5) -> List[str]:
        """Get listing URLs for a specific type (1=Sale, 2=Rent)"""
        urls = []
        if not self.page:
            await self.start_browser()
            
        for page_num in range(1, max_pages + 1):
            url = f"{self.BASE_URL}/propiedades?listing_type={listing_type_id}&currency=US&page={page_num}"
            logger.info(f"Scraping page {page_num}: {url}")
            
            try:
                await self.page.goto(url, timeout=60000, wait_until="domcontentloaded")
                # Wait for actual property links to appear instead of a fixed delay
                try:
                    await self.page.wait_for_selector('a[href*="/propiedad/"]', timeout=12000)
                except Exception:
                    pass  # Continue even if no links found (will break on empty check below)
                
                # Extract links
                # Property cards are anchors with href starting with /propiedad/
                new_links = await self.page.evaluate("""() => {
                    const anchors = Array.from(document.querySelectorAll('a[href*="/propiedad/"]'));
                    return anchors.map(a => a.href).filter(href => !href.includes('whatsapp'));
                }""")
                
                new_links = list(set(new_links)) # Deduplicate
                logger.info(f"Found {len(new_links)} listings on page {page_num}")
                
                if not new_links:
                    logger.info("No more listings found.")
                    break
                    
                urls.extend(new_links)
                
            except Exception as e:
                logger.error(f"Error on page {page_num}: {e}")
                
        return list(set(urls))

    async def run(self, max_pages: int = 5, listing_type_name: str = 'sale'):
        """Main execution method"""
        type_id = 1 # Sale
        if listing_type_name == 'rent':
            type_id = 2
            
        logger.info(f"Starting scrape for {listing_type_name} (ID: {type_id})")
        urls = await self.get_listing_urls(type_id, max_pages)
        logger.info(f"Total unique URLs to scrape: {len(urls)}")
        
        semaphore = asyncio.Semaphore(4)  # 4 concurrent browser tabs

        async def scrape_one(i: int, url: str):
            async with semaphore:
                logger.info(f"[{i+1}/{len(urls)}] Scraping: {url}")
                data = await self.parse(url)
                if data:
                    self.save_property(data)
                    logger.info(f"Saved: {data.get('title')}")
                else:
                    logger.warning(f"Failed to scrape: {url}")

        await asyncio.gather(*[scrape_one(i, url) for i, url in enumerate(urls)], return_exceptions=True)
                
    async def parse(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape a single property page"""
        if not self.browser or not self.context:
            await self.start_browser()

        try:
            page = await self.context.new_page()
        except Exception as e:
            logger.error(f"Could not open new page for {url}: {e}")
            return None
        try:
            logger.info(f"Navigating to {url}")
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)  # Brief wait for React hydration

            # Scroll to trigger lazy loading
            await page.evaluate("window.scrollTo(0, 500)")
            await page.wait_for_timeout(300)

            # Wait for h1 to have actual text content (not just exist empty)
            try:
                await page.wait_for_function(
                    "() => document.querySelector('h1')?.innerText?.trim().length > 0",
                    timeout=10000
                )
            except Exception:
                logger.warning(f"Timeout waiting for h1 content on {url}")
                # Continue anyway - try to extract what we can

            # --- Extraction Logic ---
            
            # Title
            title = await page.evaluate("() => document.querySelector('h1')?.innerText")
            
            # Price & Currency
            # Try to find element with US$ or RD$
            price_text = await page.evaluate("""() => {
                const el = Array.from(document.querySelectorAll('*')).find(e => 
                    e.innerText && (e.innerText.includes('US$') || e.innerText.includes('RD$')) 
                    && e.children.length === 0
                );
                return el ? el.innerText : null;
            }""")
            
            price = 0.0
            currency = 'USD'
            if price_text:
                price_text = price_text.upper().replace(',', '').strip()
                if 'RD$' in price_text or 'DOP' in price_text:
                    currency = 'DOP'
                    clean_price = re.search(r'[\d.]+', price_text.replace('RD$', '').replace('DOP', ''))
                else:
                    currency = 'USD'
                    clean_price = re.search(r'[\d.]+', price_text.replace('US$', '').replace('USD', ''))
                
                if clean_price:
                    try:
                        price = float(clean_price.group())
                    except ValueError:
                        pass

            # "Resumen" Section (Bedrooms, Bathrooms, Size, Location)
            # We extract the full text between 'Resumen' and 'Descripción' headers
            resumen_text = await page.evaluate("""() => {
                const h5s = Array.from(document.querySelectorAll('h5'));
                const start = h5s.find(h => h.innerText === 'Resumen');
                if (!start) return '';
                return start.parentElement.innerText; 
            }""")
            
            # Parse Resumen Text
            bedrooms = 0
            bathrooms = 0.0  # Float to preserve .5 values
            parking = 0
            construction_size = 0.0
            sector = None
            city = None
            code = None
            
            if resumen_text:
                # Code
                m_code = re.search(r'Código\s+(\d+)', resumen_text)
                if m_code: code = m_code.group(1)
                
                # Bedrooms
                m_beds = re.search(r'(\d+)\s+Habitaciones', resumen_text)
                if m_beds: bedrooms = int(m_beds.group(1))
                
                # Bathrooms (stored as float to preserve .5 values)
                m_baths = re.search(r'(\d+(\.\d+)?)\s+Baños', resumen_text)
                if m_baths:
                    bathrooms = float(m_baths.group(1))

                # Half Bath - add 0.5 for each half bath
                m_half = re.search(r'(\d+)\s+Medio Baño', resumen_text)
                if m_half:
                    bathrooms += int(m_half.group(1)) * 0.5
                
                # Parking
                m_park = re.search(r'(\d+)\s+Parqueos', resumen_text)
                if m_park: parking = int(m_park.group(1))
                
                # Size
                m_size = re.search(r'([\d,.]+)\s+Mt2', resumen_text)
                if m_size:
                    try:
                        construction_size = float(m_size.group(1).replace(',', ''))
                    except (ValueError, TypeError):
                        pass
                
                # Location (Ciudad / Sector)
                # Typically format: Value Label. capturing is tricky without fixed order.
                # Regex heuristic: "Santo Domingo Ciudad" -> "Santo Domingo" is value
                # Using Javascript extraction of pairs might be better if structured.
                # Let's try regex for specific known labels.
                
                # "Ciudad\n[Value]" or "[Value]\nCiudad"?
                # Exploration showed "[Value] [Label]" e.g. "Santo Domingo D.N. Ciudad"
                # So we look for text BEFORE "Ciudad" and "Sector".
                # But it's mixed with newlines.
                pass 

            # Refined Location Extraction via JS structure
            location_data = await page.evaluate("""() => {
                const items = Array.from(document.querySelectorAll('.sc-dhKdcB')).map(el => {
                    const label = el.querySelector('.sc-gnpbhM')?.innerText;
                    const value = el.querySelector('.sc-jlZhew')?.innerText;
                    return { label, value };
                });
                return items;
            }""")
            
            for item in location_data:
                if not item['value'] or not item['label']: continue
                label = item['label'].lower()
                val = item['value'].strip()
                
                if 'ciudad' in label: city = val
                if 'sector' in label: sector = val
                if 'código' in label: code = val
                if 'habitaciones' in label:
                    try: bedrooms = int(re.search(r'\d+', val).group())
                    except (ValueError, TypeError, AttributeError): pass
                if 'baños' in label:
                    try:
                        bathrooms = float(re.search(r'[\d.]+', val).group())
                    except (ValueError, TypeError, AttributeError): pass
                if 'medio' in label:
                    try:
                        half_val = int(re.search(r'\d+', val).group())
                        if half_val > 0: bathrooms += half_val * 0.5
                    except (ValueError, TypeError, AttributeError): pass
                if 'parqueos' in label:
                    try: parking = int(re.search(r'\d+', val).group())
                    except (ValueError, TypeError, AttributeError): pass
                if 'mt2' in label:
                    try: construction_size = float(re.search(r'[\d.]+', val.replace(',','')).group())
                    except (ValueError, TypeError, AttributeError): pass


            # Description
            description = await page.evaluate("""() => {
                const h5s = Array.from(document.querySelectorAll('h5'));
                const header = h5s.find(h => h.innerText === 'Descripción');
                return header ? header.nextElementSibling?.innerText : '';
            }""")
            
            # Amenities
            amenities = await page.evaluate("""() => {
                const h5s = Array.from(document.querySelectorAll('h5'));
                const header = h5s.find(h => h.innerText === 'Amenidades');
                if (!header) return [];
                const container = header.parentElement;
                // Try to find list items or just split text
                const listItems = Array.from(container.querySelectorAll('li')).map(li => li.innerText);
                if (listItems.length > 0) return listItems;
                return container.innerText.split('\\n').filter(t => t.length > 3 && t !== 'Amenidades');
            }""")

            # Images - Robust extraction with lazy loading support
            images = await page.evaluate("""() => {
                const images = [];

                // Helper to check if URL is a language flag or other UI element
                const isValidPropertyImage = (src) => {
                    const lower = src.toLowerCase();
                    // Filter out logos, icons, and UI elements
                    if (lower.includes('logo') || lower.includes('icon') ||
                        lower.includes('avatar') || lower.includes('whatsapp') ||
                        lower.includes('facebook') || lower.includes('marker')) {
                        return false;
                    }
                    // Filter out language flags (en.png, es.png, etc.)
                    if (src.match(/\\/(en|es|fr|de|it|pt|zh|ja|ko|ru)\\.png$/i)) {
                        return false;
                    }
                    return true;
                };

                // Get all img tags (check src, data-src, data-lazy-src)
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src || img.getAttribute('data-src') || img.getAttribute('data-lazy-src');
                    if (src && src.startsWith('http') && isValidPropertyImage(src)) {
                        images.push(src);
                    }
                });

                // Check background images
                document.querySelectorAll('div').forEach(div => {
                    const bg = window.getComputedStyle(div).backgroundImage;
                    if (bg && bg !== 'none') {
                        const match = bg.match(/url\\([\"']?([^\"']+)[\"']?\\)/);
                        if (match && match[1].startsWith('http') && isValidPropertyImage(match[1])) {
                            images.push(match[1]);
                        }
                    }
                });

                // Remove duplicates and limit to 30 images
                return [...new Set(images)].slice(0, 30);
            }""")
            
            # Agent
            agent_name = await page.evaluate("() => document.querySelector('.agent-name')?.innerText || 'Inmobiliaria Grupal'")
            
            # URL
            property_url = page.url

            # Listing Type (Infer from Title or inputs)
            listing_type = ListingType.SALE
            title_lower = title.lower() if title else ''
            if 'alquiler' in title_lower or 'renta' in title_lower:
                listing_type = ListingType.RENT
            
            # Construct Data
            data = {
                'source_site': self.SOURCE_NAME,
                'source_id': code if code else url.split('-')[-1],
                'source_url': url,
                'title': title,
                'description': description,
                'price': price,
                'price_currency': currency,
                'listing_type': listing_type,
                'property_type': self._determine_property_type(title),
                'bedrooms': bedrooms,
                'bathrooms': bathrooms,  # Float to preserve .5 values
                'parking_spots': parking,
                'construction_size': construction_size,
                'city': city or 'Santo Domingo',
                'sector': sector,
                'image_urls': images,
                'amenities': amenities,
                'agent_name': agent_name
            }
            
            return data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return None
        finally:
            await page.close()

    def _determine_property_type(self, title: str) -> PropertyType:
        if not title: return PropertyType.OTHER
        title = title.lower()
        if 'apartamento' in title: return PropertyType.APARTMENT
        if 'casa' in title: return PropertyType.HOUSE
        if 'villa' in title: return PropertyType.VILLA
        if 'penthouse' in title: return PropertyType.PENTHOUSE
        if 'solar' in title or 'terreno' in title: return PropertyType.LAND
        if 'local' in title or 'comercial' in title: return PropertyType.COMMERCIAL
        if 'oficina' in title: return PropertyType.OFFICE
        return PropertyType.OTHER

    def save_property(self, data: Dict[str, Any]):
        """Save using update service"""
        if not data: return
        with db_session() as session:
            self.update_service.save_or_update(
                session=session,
                source_url=data['source_url'],
                data=data
            )

