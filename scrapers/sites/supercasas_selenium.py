"""
SuperCasas.com Scraper - Selenium Version
Uses undetected-chromedriver to scrape sale and rental properties
"""
import re
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from urllib.parse import urljoin

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from core.models import ListingType, PropertyType
from services.update_service import UpdateService

logger = logging.getLogger(__name__)

class SuperCasasSeleniumScraper:
    """Selenium-based scraper for supercasas.com"""
    
    SOURCE_NAME = "supercasas"
    BASE_URL = "https://www.supercasas.com"
    
    # PriceType values from website dropdown
    PRICE_TYPES = {
        'sale': 400,      # Venta
        'rent': 401,      # Alquiler
    }
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver = None
        self.update_service = UpdateService(self.SOURCE_NAME)
        
    def start_browser(self):
        """Start Chrome browser with fallback"""
        import os
        
        # Kill stray chrome processes first
        try:
            os.system("taskkill /f /im chrome.exe >nul 2>&1")
            os.system("taskkill /f /im chromedriver.exe >nul 2>&1")
        except Exception:
            pass

        try:
            # Try undetected-chromedriver first
            options = uc.ChromeOptions()
            if self.headless:
                options.add_argument('--headless=new')
            options.add_argument('--window-size=1920,1080')
            options.add_argument('--lang=es-ES')
            options.add_argument('--disable-gpu')
            options.add_argument('--no-sandbox')
            
            self.driver = uc.Chrome(options=options, use_subprocess=True, version_main=144)
            self.driver.implicitly_wait(10)
            logger.info("Browser started (Selenium undetected-chromedriver)")
            
        except Exception as e:
            logger.warning(f"Undetected-chromedriver failed: {e}. Trying standard Selenium...")
            try:
                from selenium import webdriver
                from selenium.webdriver.chrome.service import Service
                from webdriver_manager.chrome import ChromeDriverManager
                
                options = webdriver.ChromeOptions()
                if self.headless:
                    options.add_argument('--headless=new')
                options.add_argument('--window-size=1920,1080')
                options.add_argument('--disable-gpu')
                options.add_argument('--no-sandbox')
                options.add_argument('--disable-dev-shm-usage')
                
                self.driver = webdriver.Chrome(
                    service=Service(ChromeDriverManager().install()),
                    options=options
                )
                self.driver.implicitly_wait(10)
                logger.info("Browser started (Standard Selenium)")
            except Exception as e2:
                logger.error(f"Failed to start browser: {e2}")
                raise e2

    def close_browser(self):
        """Close browser"""
        if self.driver:
            try:
                self.driver.quit()
            except OSError:
                pass  # Ignore Windows handle errors
            except Exception:
                pass
            finally:
                self.driver = None
            logger.info("Browser closed")

    def __del__(self):
        """Ensure cleanup on deletion"""
        try:
            self.close_browser()
        except Exception:
            pass

    def get_listing_urls(self, listing_type_name: str, max_pages: int = 5) -> List[str]:
        """Get listing URLs for sale or rent"""
        urls = []
        price_type = self.PRICE_TYPES.get(listing_type_name, 400)
        
        for page_num in range(max_pages):
            # PagingPageSkip=0 is page 1, PagingPageSkip=1 is page 2, etc.
            url = f"{self.BASE_URL}/buscar?PriceType={price_type}&PagingPageSkip={page_num}"
            logger.info(f"Scraping page {page_num + 1}: {url}")
            
            try:
                self.driver.get(url)
                time.sleep(3)  # Wait for page to load
                
                # Find all property links - they link to detail pages
                # Looking for links that contain property IDs (numeric path segments)
                links = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="/"][href$="/"]')
                new_links = []
                
                for link in links:
                    href = link.get_attribute('href')
                    if href and self._is_property_link(href) and href not in urls and href not in new_links:
                        new_links.append(href)
                
                logger.info(f"Found {len(new_links)} listings on page {page_num + 1}")
                
                if not new_links:
                    logger.info("No more listings found.")
                    break
                    
                urls.extend(new_links)
                
            except Exception as e:
                logger.error(f"Error on page {page_num + 1}: {e}")
                
        return list(set(urls))
    
    def _is_property_link(self, href: str) -> bool:
        """Check if URL is a property listing link"""
        if not href or 'supercasas.com' not in href:
            return False
        # Property URLs end with a numeric ID like /1234567/
        if re.search(r'/\d+/$', href):
            # Exclude known non-property patterns
            exclude_patterns = ['/buscar', '/vender', '/contacto', '/informacion', '/Directorio']
            for pattern in exclude_patterns:
                if pattern in href:
                    return False
            return True
        return False
    
    def run(self, max_pages: int = 5, listing_type_name: str = 'sale'):
        """Main execution method"""
        logger.info(f"Starting scrape for {listing_type_name} listings")
        
        # Create Log
        from core.database import db_session
        from core.models import ScrapingLog
        log_id = None
        with db_session() as session:
            log = ScrapingLog(source_site=self.SOURCE_NAME, status='running', started_at=datetime.utcnow())
            session.add(log)
            session.flush()  # Get ID without committing; db_session() handles commit
            log_id = log.id

        self.start_browser()
        
        total_found = 0
        total_saved = 0
        errors = 0
        
        try:
            urls = self.get_listing_urls(listing_type_name, max_pages)
            logger.info(f"Total unique URLs to scrape: {len(urls)}")
            total_found = len(urls)
            
            for i, url in enumerate(urls, 1):
                logger.info(f"[{i}/{len(urls)}] Scraping: {url}")
                try:
                    data = self.parse(url, listing_type_name)
                    if data:
                        if self.save_property(data):
                             total_saved += 1
                        logger.info(f"Saved: {data.get('title', 'Unknown')[:50]}")
                    else:
                        logger.warning(f"Failed to scrape: {url}")
                        errors += 1
                except Exception as e:
                    logger.error(f"Error scraping {url}: {e}")
                    errors += 1
                    
        except Exception as e:
            logger.error(f"Fatal run error: {e}")
            with db_session() as session:
                log = session.query(ScrapingLog).get(log_id)
                if log:
                    log.error_message = str(e)
                    log.status = 'failed'
                    # db_session() context manager handles commit
            raise e
            
        finally:
            self.close_browser()
            # Update Log
            with db_session() as session:
                log = session.query(ScrapingLog).get(log_id)
                if log and log.status == 'running':
                    log.completed_at = datetime.utcnow()
                    log.status = 'completed'
                    log.properties_found = total_found
                    log.properties_new = total_saved  # Approx, save_property handles update logic
                    log.errors_count = errors
                    log.properties_updated = self.update_service.stats.get('updated', 0)
                    # db_session() context manager handles commit

    def parse(self, url: str, listing_type_name: str = 'sale') -> Optional[Dict[str, Any]]:
        """Scrape a single property page"""
        try:
            self.driver.get(url)
            time.sleep(2)  # Wait for content
            
            # Wait for page to load
            try:
                WebDriverWait(self.driver, 15).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "h1, .property-header, [class*='title']"))
                )
            except TimeoutException:
                logger.warning(f"Timeout waiting for content on {url}")
                return None
            
            page_text = self.driver.page_source
            
            # --- Extraction Logic ---
            
            # Title from h1 or page header
            title = ""
            try:
                h1_elements = self.driver.find_elements(By.TAG_NAME, 'h1')
                for h1 in h1_elements:
                    text = h1.text.strip()
                    if text and len(text) > 5:
                        title = text
                        break
            except (NoSuchElementException, AttributeError):
                pass
            
            # Fallback: extract from URL
            if not title:
                try:
                    url_parts = url.rstrip('/').split('/')
                    slug = url_parts[-2] if len(url_parts) > 2 else url_parts[-1]
                    title = slug.replace('-', ' ').title()
                except (IndexError, ValueError):
                    title = "Propiedad en SuperCasas"
            
            # Price & Currency
            price = 0.0
            currency = 'USD'
            try:
                # Look for price patterns like "US$1,500,000" or "RD$5,000,000"
                price_match = re.search(r'(US\$|RD\$)\s*([\d,]+(?:\.\d{2})?)', page_text)
                if price_match:
                    currency = 'USD' if 'US$' in price_match.group(1) else 'DOP'
                    price = float(price_match.group(2).replace(',', ''))
            except Exception as e:
                logger.debug(f"Price extraction error: {e}")
            
            # Size (m² or Mt2)
            size = 0.0
            try:
                # SuperCasas uses "Construcción: X Mt2"
                size_match = re.search(r'Construcci[oó]n[:\s]*(\d+(?:,\d+)?)\s*(?:Mt2|m²|mts?)', page_text, re.IGNORECASE)
                if size_match:
                    size = float(size_match.group(1).replace(',', ''))
                else:
                    # Generic pattern
                    size_match = re.search(r'(\d+(?:,\d+)?)\s*(?:m²|Mt2|mts?2?)', page_text)
                    if size_match:
                        size = float(size_match.group(1).replace(',', ''))
            except (ValueError, TypeError):
                pass
            
            # Land size
            land_size = 0.0
            try:
                land_match = re.search(r'Terreno[:\s]*(\d+(?:,\d+)?)\s*(?:Mt2|m²|mts?)', page_text, re.IGNORECASE)
                if land_match:
                    land_size = float(land_match.group(1).replace(',', ''))
            except (ValueError, TypeError):
                pass
            
            # Bedrooms
            bedrooms = 0
            try:
                # Look for bedroom icons/labels
                bed_match = re.search(r'(\d+)\s*(?:hab|Hab|habitaci|dormitorio|bedroom|cuarto)', page_text, re.IGNORECASE)
                if bed_match:
                    bedrooms = int(bed_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Bathrooms (stored as float to preserve .5 values)
            bathrooms = 0.0
            try:
                bath_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:ba[ñn]o|Bath)', page_text, re.IGNORECASE)
                if bath_match:
                    bathrooms = float(bath_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Parking
            parking = 0
            try:
                park_match = re.search(r'(\d+)\s*(?:parqueo|parking|Parqueo|estacionamiento)', page_text, re.IGNORECASE)
                if park_match:
                    parking = int(park_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Description from "Observaciones" section
            description = ""
            try:
                # Try to find description section
                desc_match = re.search(r'Observaciones[:\s]*</?\w+[^>]*>([^<]+)', page_text, re.IGNORECASE)
                if desc_match:
                    description = desc_match.group(1).strip()[:2000]
                else:
                    # Alternative: look for description element
                    desc_el = self.driver.find_elements(By.CSS_SELECTOR, '[class*="description"], [class*="observ"]')
                    for el in desc_el:
                        text = el.text.strip()
                        if text and len(text) > 50:
                            description = text[:2000]
                            break
            except (NoSuchElementException, AttributeError):
                pass
            
            # Location (City and Sector)
            city = None
            sector = None
            try:
                # SuperCasas shows "Localización: Sector, City"
                loc_match = re.search(r'Localizaci[oó]n[:\s]*([^,<]+)(?:,\s*([^<\n]+))?', page_text, re.IGNORECASE)
                if loc_match:
                    sector = loc_match.group(1).strip()
                    city = loc_match.group(2).strip() if loc_match.group(2) else None
            except (AttributeError, IndexError):
                pass
            
            # Property type from title
            property_type = PropertyType.APARTMENT  # Default
            title_lower = title.lower()
            if 'casa' in title_lower:
                property_type = PropertyType.HOUSE
            elif 'villa' in title_lower:
                property_type = PropertyType.VILLA
            elif 'solar' in title_lower or 'terreno' in title_lower:
                property_type = PropertyType.LAND
            elif 'penthouse' in title_lower:
                property_type = PropertyType.PENTHOUSE
            elif 'oficina' in title_lower:
                property_type = PropertyType.OFFICE
            elif 'local' in title_lower or 'comercial' in title_lower:
                property_type = PropertyType.COMMERCIAL
            
            # Images - improved extraction targeting AdsPhotos CDN
            image_urls = []
            try:
                seen_urls = set()

                # Method 1: Direct selector for Supercasas property images (AdsPhotos CDN)
                img_elements = self.driver.find_elements(By.CSS_SELECTOR, 'img[src*="supercasas"]')
                for img in img_elements:
                    src = img.get_attribute('src') or img.get_attribute('data-src')
                    if src and src not in seen_urls:
                        # Only include AdsPhotos (actual property images)
                        if 'AdsPhotos' in src:
                            seen_urls.add(src)
                            image_urls.append(src)

                # Method 2: Regex search for higher resolution images in page source
                if len(image_urls) < 5:
                    page_source = self.driver.page_source
                    # Look for AdsPhotos with various resolutions
                    patterns = [
                        r'https://img\.supercasas\.com/AdsPhotos/1024x768/\d+/\d+\.(?:jpg|jpeg|png|webp)',
                        r'https://img\.supercasas\.com/AdsPhotos/500x500/\d+/\d+\.(?:jpg|jpeg|png|webp)',
                        r'https://img\.supercasas\.com/AdsPhotos/\d+x\d+/\d+/\d+\.(?:jpg|jpeg|png|webp)',
                    ]
                    for pattern in patterns:
                        matches = re.findall(pattern, page_source, re.IGNORECASE)
                        for match in matches:
                            if match not in seen_urls:
                                seen_urls.add(match)
                                image_urls.append(match)

                # Limit to first 20 images
                image_urls = list(dict.fromkeys(image_urls))[:20]
                logger.debug(f"Found {len(image_urls)} images for {url}")
                
            except Exception as e:
                logger.debug(f"Image extraction error: {e}")
            
            # Listing type
            listing_type = ListingType.SALE if listing_type_name == 'sale' else ListingType.RENT
            
            # Extract source_id from URL (numeric ID)
            source_id = None
            try:
                id_match = re.search(r'/(\d+)/?$', url)
                if id_match:
                    source_id = id_match.group(1)
            except (AttributeError, IndexError):
                pass
            
            # Construct data - using correct field names for UpdateService
            data = {
                'title': title,
                'price': price,
                'price_currency': currency,  # Fixed: was 'currency'
                'construction_size': size,   # Fixed: was 'size_m2'
                'lot_size': land_size,       # Fixed: was 'land_size_m2'
                'bedrooms': bedrooms,
                'bathrooms': bathrooms,  # Float to preserve .5 values
                'parking_spots': parking,
                'description': description,
                'url': url,
                'source_url': url,           # Added for update service
                'source_id': source_id,      # Added for image organization
                'source_site': self.SOURCE_NAME,
                'listing_type': listing_type,
                'property_type': property_type,
                'city': city,
                'sector': sector,
                'image_urls': image_urls,    # Fixed: was 'images'
                'scraped_at': datetime.utcnow()
            }
            
            return data
            
        except Exception as e:
            logger.error(f"Parse error for {url}: {e}")
            return None
            
    def save_property(self, data: Dict[str, Any]) -> bool:
        """Save using update service. Returns True if saved/updated."""
        if not data:
            return False
        from core.database import db_session
        try:
            with db_session() as session:
                prop, action = self.update_service.save_or_update(
                    session=session,
                    source_url=data.get('url', ''),
                    data=data
                )
                # db_session() context manager handles commit
                return True if prop else False
        except Exception as e:
            logger.error(f"Error saving property: {e}")
            return False
