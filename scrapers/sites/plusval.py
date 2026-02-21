
import asyncio
import logging
from bs4 import BeautifulSoup
import requests
from fake_useragent import UserAgent
import re
from datetime import datetime
from typing import Optional, Dict, Any
from core.database import db_session
from core.models import Property, ListingType, PropertyType
from services.update_service import UpdateService
from core.models import ScrapingLog

logger = logging.getLogger(__name__)

class PlusvalScraper:
    SOURCE_NAME = "plusval"
    BASE_URL = "https://plusval.com.do"

    def __init__(self, headless=True):
        self.source_site = self.SOURCE_NAME
        self.headless = headless 

    async def scrape_property(self, url: str) -> Optional[dict]:
        """Scrape a single property page"""
        try:
            logger.info(f"Navigating to {url}")
            ua = UserAgent()
            headers = {'User-Agent': ua.random}
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"Failed to fetch {url}: {response.status_code}")
                return None
                
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Basic info extraction (Best effort without specific detail page selectors)
            # Try OG tags first as they are reliable
            title = soup.find("meta", property="og:title")
            title = title["content"] if title else soup.title.string if soup.title else "Unknown"
            
            description = soup.find("meta", property="og:description")
            description = description["content"] if description else ""
            
            # Extract all property images from Flickity carousel
            image_urls = []

            # Method 1: Find all img tags with Plusval CDN URLs
            for img in soup.find_all('img', src=re.compile(r'cdn\.plusval\.com\.do/properties/')):
                src = img.get('src')
                if src:
                    image_urls.append(src)

            # Method 2: Find lazy-loaded images (data-flickity-lazyload)
            for img in soup.find_all('img', attrs={'data-flickity-lazyload': True}):
                src = img.get('data-flickity-lazyload')
                if src and 'cdn.plusval.com.do/properties/' in src:
                    image_urls.append(src)

            # Method 3: Fallback to og:image if no carousel images found
            if not image_urls:
                image = soup.find("meta", property="og:image")
                if image and image.get("content"):
                    image_urls.append(image["content"])

            # Remove duplicates and limit to 30
            image_urls = list(dict.fromkeys(image_urls))[:30]
            
            # Try to find price
            price = 0.0
            currency = 'USD'
            # Look for price classes similar to search page or generic
            price_tag = soup.select_one('.price, .property-price, .listing-price, h2.text-primary-100')
            if price_tag:
                price_text = price_tag.get_text(strip=True)
                if 'RD' in price_text: currency = 'DOP'
                clean_price = re.sub(r'[^\d.]', '', price_text)
                try: price = float(clean_price)
                except (ValueError, TypeError): pass

            # Extract Features (Beds, Baths, etc.)
            html_str = response.text
            
            def extract_val_detail(regex_pattern):
                match = re.search(regex_pattern, html_str, re.I)
                if match: return match.group(1)
                return None

            bedrooms = extract_val_detail(r'(\d+)\s*(?:Habitaci|Dormitori|Bed)')
            if not bedrooms:
                 bedrooms = extract_val_detail(r'(?:icon-bedroom|fa-bed)[^>]*>.*?(\d+)')
            
            bathrooms = extract_val_detail(r'([\d.]+)\s*(?:Baño|Bath)')  # Support decimal values
            if not bathrooms:
                 bathrooms = extract_val_detail(r'(?:icon-bathroom|fa-bath)[^>]*>.*?([\d.]+)')
                 
            parking = extract_val_detail(r'(\d+)\s*(?:Parqueo|Estacionamiento|Car)')
            if not parking:
                 parking = extract_val_detail(r'(?:icon-parking|fa-car)[^>]*>.*?(\d+)')
                 
            area = extract_val_detail(r'([\d,.]+)\s*(?:Mt|m2|Mts)')
            if not area:
                 area = extract_val_detail(r'(?:icon-area|fa-ruler)[^>]*>.*?([\d,.]+)')

            # Parse values
            def parse_num(val):
                if not val: return None
                try: return int(float(re.sub(r'[^\d.]', '', val)))
                except (ValueError, TypeError): return None

            def parse_float(val):
                if not val: return None
                try: return float(re.sub(r'[^\d.]', '', val))
                except (ValueError, TypeError): return None

            bedrooms_val = parse_num(bedrooms)
            bathrooms_val = parse_float(bathrooms)  # Float to preserve .5 values
            parking_val = parse_num(parking)
            area_val = parse_float(area)

            # Extract ID from URL
            source_id = "unknown"
            match = re.search(r'-(\d+)$', url)
            if match: source_id = match.group(1)

            # Construct data dict
            data = {
                'title': title,
                'description': description,
                'source_id': source_id,
                'source_url': url,
                'price': price,
                'price_currency': currency,
                'image_urls': image_urls,  # Now uses full gallery instead of single image
                'bedrooms': bedrooms_val,
                'bathrooms': bathrooms_val,
                'parking_spots': parking_val,
                'construction_size': area_val,
                'scraped_at': datetime.utcnow(),
                'updated_at': datetime.utcnow()
            }
            return data
            
        except Exception as e:
            logger.error(f"Error scraping property {url}: {e}")
            return None

    async def run(self, max_pages=1, update_mode=False, listing_type='sale', max_duplicates=50):
        """
        Scrape Plusval using static requests + BeautifulSoup.
        """
        logger.info(f"[START] Plusval Scraper (Static) Started (Duplicates Limit: {max_duplicates})")
        
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None
        
        # Create Log
        log_id = None
        with db_session() as session:
            log = ScrapingLog(source_site=self.SOURCE_NAME, status='running')
            session.add(log)
            session.flush()
            log_id = log.id

        ua = UserAgent()
        total_processed = 0
        new_count = 0
        errors = 0
        consecutive_duplicates = 0
        
        # Determine URL
        # Plusval URL structure: /propiedades/venta or /propiedades/alquiler
        # listing_type: 'sale', 'rent', 'all'.
        # We will map 'sale' -> 'venta', 'rent' -> 'alquiler'.
        
        modes = []
        if listing_type == 'sale':
            modes = [('venta', ListingType.SALE)]
        elif listing_type == 'rent':
            modes = [('alquiler', ListingType.RENT)]
        else:
            modes = [('venta', ListingType.SALE), ('alquiler', ListingType.RENT)]

        try:
            for url_slug, current_listing_type in modes:
                consecutive_duplicates = 0 # Reset for each listing type
                
                action_id = "1" if url_slug == 'venta' else "2"
                
                for page in range(1, max_pages + 1):
                    # Use standard search endpoint: /buscar?action=X&coin=2&source=home&page=Y
                    # action: 1=Sale, 2=Rent
                    # IMPORTANT: Use /buscar as /propiedades may be deprecated or blocking
                    url = f"{self.BASE_URL}/buscar?action={action_id}&coin=2&source=home&page={page}"
                    logger.info(f"📄 Processing Page {page} ({url_slug}): {url}")
                    
                    try:
                        # 1. Fetch Page
                        headers = {'User-Agent': ua.random}
                        response = requests.get(url, headers=headers, timeout=30)
                        
                        if response.status_code != 200:
                            logger.error(f"[ERROR] Failed to fetch {url}: {response.status_code}")
                            errors += 1
                            continue

                        # 2. Parse HTML
                        soup = BeautifulSoup(response.text, 'html.parser')
                        html_str = response.text
                        
                        # 3. Find Cards
                        cards = soup.select('ul.property-list > li, ul.exclusive-projects-list > li')
                        if not cards:
                             # Try alternate selector for grid views
                             cards = soup.select('.rst-card')
                        if not cards:
                             # Try alternate selector if layout changed
                             cards = soup.select('.rst-card')
                        
                        logger.info(f"   Found {len(cards)} cards")
                        
                        if not cards:
                            logger.info("   No cards found. End of pagination.")
                            break
                        
                        stop_pagination = False
                        for card in cards:
                            try:
                                # Validate it's a property card (has link)
                                link_tag = card.select_one('a.property')
                                if not link_tag:
                                    link_tag = card.select_one('h4 a')
                                    # Fallback for some layouts (like v2 regex found)
                                    if not link_tag:
                                        link_tag = card.select_one('a[href*="/propiedad/"]')
                                    
                                if not link_tag:
                                    continue 

                                href = link_tag.get('href')
                                if not href or 'javascript' in href.lower() or href == '#':
                                    continue

                                full_url = f"{self.BASE_URL}{href}" if href.startswith('/') else href
                                
                                # Extract ID from URL
                                source_id = "DEBUG_UNKNOWN"
                                if href:
                                    # Match /propiedad/slug-12345 or /propiedad/12345
                                    match = re.search(r'-(\d+)$', href)
                                    if not match: match = re.search(r'/propiedad/(\d+)', href)
                                    
                                    if match:
                                        source_id = match.group(1)
                                    else:
                                        import hashlib
                                        source_id = hashlib.md5(full_url.encode()).hexdigest()

                                # Early Duplicate Check
                                is_new = False
                                with db_session() as session:
                                    exists = session.query(Property.id).filter_by(
                                        source_site=self.SOURCE_NAME, 
                                        source_id=source_id
                                    ).first()
                                    
                                    if exists:
                                        consecutive_duplicates += 1
                                    else:
                                        consecutive_duplicates = 0
                                        is_new = True

                                if consecutive_duplicates >= max_duplicates:
                                    logger.info(f"🛑 limit of {consecutive_duplicates} consecutive duplicates reached for {url_slug}.")
                                    stop_pagination = True
                                    break

                                # CRITICAL FIX: Actually scrape the individual property page to get images
                                if is_new:
                                    property_data = await self.scrape_property(full_url)
                                    if not property_data:
                                        logger.warning(f"Failed to scrape {full_url}")
                                        errors += 1
                                        continue

                                    # Override listing type from card context
                                    property_data['listing_type'] = current_listing_type

                                    # Save Data
                                    with db_session() as session:
                                        if self.save_property(property_data, session, update_service):
                                            new_count += 1

                                    total_processed += 1

                                    # Add small delay to be polite
                                    await asyncio.sleep(0.5)
                                    continue  # Skip the old card extraction code below

                                # OLD CODE (kept for reference but skipped due to continue above):
                                # Title
                                title_tag = card.select_one('h4')
                                title = title_tag.get_text(strip=True) if title_tag else "Unknown Title"

                                # Price
                                price_section = card.select_one('p.lead.text-primary-100')
                                if not price_section:
                                    price_section = card.select_one('.price')
                                    
                                price = 0.0
                                currency = 'USD'
                                if price_section:
                                    price_text = price_section.get_text(strip=True)
                                    if 'US' in price_text or '$' in price_text: currency = 'USD'
                                    if 'RD' in price_text: currency = 'DOP'
                                    
                                    clean_price = re.sub(r'[^\d.]', '', price_text)
                                    if clean_price:
                                        try: price = float(clean_price)
                                        except (ValueError, TypeError): pass
                                
                                # Location
                                sector = "Unknown"
                                loc_tag = card.select_one('span:has(i.fa-map-marker-alt)')
                                if not loc_tag: loc_tag = card.select_one('.location')
                                if loc_tag: sector = loc_tag.get_text(strip=True)
                                    
                                # Features - Hybrid Extraction (Soup + Regex fallback)
                                card_html = str(card)
                                
                                def extract_val(icon_classes, regex_pattern):
                                    # 1. Try selector first
                                    for ic in icon_classes:
                                        icon = card.select_one(f'i.{ic}')
                                        if icon and icon.parent:
                                            txt = icon.parent.get_text(strip=True)
                                            nums = re.findall(r'[\d.]+', txt)
                                            if nums: return nums[0]
                                    
                                    # 2. Try regex on HTML
                                    match = re.search(regex_pattern, card_html, re.I)
                                    if match: return match.group(1)
                                    return "0"

                                bedrooms = int(float(extract_val(['icon-bedroom', 'fa-bed'], r'(?:icon-bedroom|fa-bed)[^>]*>.*?(\d+)\s*(?:Hab|Bed)')))
                                bathrooms = float(extract_val(['icon-bathroom', 'fa-bath'], r'(?:icon-bathroom|fa-bath)[^>]*>.*?([\d.]+)\s*(?:Ba|Bath)'))  # Float to preserve .5 values
                                parking_spots = int(float(extract_val(['icon-parking', 'fa-car'], r'(?:icon-parking|fa-car)[^>]*>.*?(\d+)\s*(?:Parq|Car)')))
                                construction_size = float(extract_val(['icon-area', 'fa-ruler-combined'], r'(?:icon-area|fa-ruler)[^>]*>.*?([\d,.]+)\s*(?:Mt|m2)'))


                                # Extract ID from URL
                                source_id = "unknown"
                                if href:
                                    match = re.search(r'-(\d+)$', href)
                                    if match:
                                        source_id = match.group(1)

                                property_data = {
                                    'title': title,
                                    'source_id': source_id,
                                    'source_url': full_url,
                                    'price': price,
                                    'price_currency': currency,
                                    'listing_type': current_listing_type,
                                    'property_type': PropertyType.APARTMENT, # Default
                                    'status': 'available',
                                    
                                    'sector': sector, # Need better extraction if possible
                                    'country': 'República Dominicana',
                                    
                                    'bedrooms': bedrooms,
                                    'bathrooms': bathrooms,  # Float to preserve .5 values
                                    'parking_spots': parking_spots,
                                    'construction_size': construction_size,
                                    
                                    'scraped_at': datetime.utcnow(),
                                    'updated_at': datetime.utcnow()
                                }
                                
                                # Save Data
                                with db_session() as session:
                                    if self.save_property(property_data, session, update_service):
                                        new_count += 1
                                
                                total_processed += 1
                                
                            except Exception as e:
                                logger.error(f"Error parsing card: {e}")
                                errors += 1
                        
                        if stop_pagination:
                            break
                                
                    except Exception as exc:
                        logger.error(f"Error fetching page {page}: {exc}")
                        errors += 1

        finally:
            # Update Log
            with db_session() as session:
                log_entry = session.query(ScrapingLog).get(log_id)
                if log_entry:
                    log_entry.completed_at = datetime.utcnow()
                    log_entry.status = 'completed'
                    log_entry.properties_found = total_processed
                    log_entry.properties_new = new_count
                    log_entry.errors_count = errors
                    if update_service:
                        log_entry.properties_updated = update_service.stats.get("updated", 0)
            
            logger.info(f"🏁 Finished! Processed: {total_processed} | New: {new_count} | Errors: {errors}")
            if update_service:
                update_service.print_summary()

    def save_property(self, data: dict, session, update_service=None):
        """Save property handling deduplication"""
        source_id = data.get('source_id')
        
        existing = session.query(Property).filter_by(
            source_site=self.SOURCE_NAME, 
            source_id=source_id
        ).first()

        if existing:
            # Update mode logic if used
            if update_service:
                action = update_service._update_property(session, existing, data)
                update_service.stats[action] += 1
            return False # Not new
            
        else:
            # Create new
            try:
                prop = Property(**data)
                prop.source_site = self.SOURCE_NAME
                session.add(prop)
                # db_session() context manager handles commit
                return True
            except Exception as e:
                logger.error(f"Error saving property: {e}")
                # db_session() context manager handles rollback on exception
                return False
