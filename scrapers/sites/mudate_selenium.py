"""
Mudate.net Scraper - Selenium Version
Uses undetected-chromedriver to scrape sale and rental properties.
Based on the robust SuperCasas Selenium implementation.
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

class MudateSeleniumScraper:
    """Selenium-based scraper for mudate.net"""
    
    SOURCE_NAME = "mudate"
    BASE_URL = "https://mudate.net"
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver = None
        self.update_service = UpdateService(self.SOURCE_NAME)
        
    def start_browser(self):
        """Start Chrome browser with fallback"""
        import os
        try:
            os.system("taskkill /f /im chrome.exe >nul 2>&1")
            os.system("taskkill /f /im chromedriver.exe >nul 2>&1")
        except:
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
            
            self.driver = uc.Chrome(options=options, use_subprocess=True)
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

    def get_listing_urls(self, listing_type_id: int, max_pages: int = 5) -> List[str]:
        """
        Get listing URLs
        listing_type_id: 1=Sale, 2=Rent
        """
        urls = []
        
        for page_num in range(1, max_pages + 1):
            url = f"{self.BASE_URL}/propiedades?listing_type={listing_type_id}&page={page_num}&page_size=30"
            logger.info(f"Scraping page {page_num}: {url}")
            
            try:
                self.driver.get(url)
                time.sleep(3)  # Wait for content
                
                # Mudate specific selector for property links
                # Usually inside 'div.property-item a' or similar
                # We'll look for links that look like /p/{slug}-{id}
                
                links = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="/p/"]')
                new_links = []
                
                for link in links:
                    href = link.get_attribute('href')
                    if href and self._is_property_link(href) and href not in urls and href not in new_links:
                        new_links.append(href)
                
                logger.info(f"Found {len(new_links)} listings on page {page_num}")
                
                if not new_links:
                    logger.info("No more listings found.")
                    break
                    
                urls.extend(new_links)
                
            except Exception as e:
                logger.error(f"Error on page {page_num}: {e}")
                
        return list(set(urls))
    
    def _is_property_link(self, href: str) -> bool:
        """Check if URL is a property listing link"""
        if not href or 'mudate.net/p/' not in href:
            return False
        return True
    
    def run(self, max_pages: int = 5, listing_type_id: int = 1):
        """Main execution method"""
        type_name = "Sale" if listing_type_id == 1 else "Rent"
        logger.info(f"Starting scrape for {type_name} listings")
        
        # Create Log
        from core.database import db_session
        from core.models import ScrapingLog
        log_id = None
        with db_session() as session:
            log = ScrapingLog(source_site=self.SOURCE_NAME, status='running', started_at=datetime.utcnow())
            session.add(log)
            session.commit()
            log_id = log.id

        self.start_browser()
        
        total_found = 0
        total_saved = 0
        errors = 0
        
        try:
            urls = self.get_listing_urls(listing_type_id, max_pages)
            logger.info(f"Total unique URLs to scrape: {len(urls)}")
            total_found = len(urls)
            
            for i, url in enumerate(urls, 1):
                logger.info(f"[{i}/{len(urls)}] Scraping: {url}")
                try:
                    data = self.parse(url, listing_type_id)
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
                    session.commit()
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
                    log.properties_new = total_saved 
                    log.errors_count = errors
                    log.properties_updated = self.update_service.stats.get('updated', 0)
                    session.commit()

    def parse(self, url: str, listing_type_id: int) -> Optional[Dict[str, Any]]:
        """Scrape a single property page"""
        try:
            self.driver.get(url)
            # Wait for carousel or critical content
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "h1, .carousel-cell, .property-title"))
                )
            except TimeoutException:
                logger.warning(f"Timeout waiting for content on {url}")
            
            # Scroll slightly to trigger lazy loading if needed
            self.driver.execute_script("window.scrollBy(0, 300)")
            time.sleep(2)
            
            page_text = self.driver.page_source
            
            # --- Extraction Logic ---
            
            # Title
            title = ""
            try:
                h1 = self.driver.find_element(By.TAG_NAME, 'h1')
                title = h1.text.strip()
            except:
                pass
            if not title:
                title = self.driver.title.replace('- Mudate', '').strip()

            # Price
            price = 0.0
            currency = 'USD'
            
            # Try specific price selector
            try:
                price_el = self.driver.find_element(By.CSS_SELECTOR, 'h2.text-primary, .property-price, .price')
                txt = price_el.text
                price_match = re.search(r'([\d,]+)', txt)
                if price_match:
                    price = float(price_match.group(1).replace(',', ''))
                if 'RD' in txt or 'DOP' in txt:
                    currency = 'DOP'
            except:
                # Fallback Regex on page
                try:
                    p_match = re.search(r'(US\$|RD\$|DOP)\s*([\d,]+)', page_text)
                    if p_match:
                        currency = 'DOP' if 'RD' in p_match.group(1) or 'DOP' in p_match.group(1) else 'USD'
                        price = float(p_match.group(2).replace(',', ''))
                except:
                    pass

            # Features (Bed, Bath, Area)
            bedrooms = 0
            bathrooms = 0.0
            size = 0.0
            try:
                # Mudate uses features/icons. Often in ul li or similar.
                # Regex on full text is robust for Mudate's structure
                
                # Beds
                bed_match = re.search(r'(\d+)\s*(?:Habitaci|Dormitori|Bed)', page_text, re.IGNORECASE)
                if bed_match:
                    bedrooms = int(bed_match.group(1))
                    
                # Baths
                bath_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:Baño|Bath)', page_text, re.IGNORECASE)
                if bath_match:
                    bathrooms = float(bath_match.group(1))
                    
                # Size
                size_match = re.search(r'([\d,.]+)\s*(?:Mt|m2|Mts)', page_text, re.IGNORECASE)
                if size_match:
                    size = float(size_match.group(1).replace(',', ''))
            except:
                pass

            # Location / Sector
            sector = None
            city = None # Mudate tends to put it in title or breadcrumbs
            try:
                # Try specific location element
                loc_el = self.driver.find_element(By.CSS_SELECTOR, '.location, .property-location')
                sector = loc_el.text.strip()
            except:
                # Fallback: look for "Sector:" text
                sec_match = re.search(r'Sector:\s*([^<\n]+)', page_text)
                if sec_match:
                    sector = sec_match.group(1).strip()

            # IMAGE EXTRACTION - CAROUSEL PRIORITY
            image_urls = []
            seen_urls = set()
            
            # Selector 1: Carousel Cells (High Quality)
            try:
                carousel_imgs = self.driver.find_elements(By.CSS_SELECTOR, '.carousel-cell img')
                for img in carousel_imgs:
                    # Prefer data-flickity-lazyload, then src
                    src = img.get_attribute('data-flickity-lazyload') or img.get_attribute('src')
                    if self._is_valid_image(src):
                        if src not in seen_urls:
                            seen_urls.add(src)
                            image_urls.append(src)
            except:
                pass
                
            # Selector 2: Fallback to all images if carousel empty
            if not image_urls:
                try:
                    all_imgs = self.driver.find_elements(By.TAG_NAME, 'img')
                    for img in all_imgs:
                         src = img.get_attribute('src') or img.get_attribute('data-src')
                         if self._is_valid_image(src):
                            if src not in seen_urls:
                                seen_urls.add(src)
                                image_urls.append(src)
                except:
                    pass
            
            # Selector 3: Background images in divs (sometimes used in sliders)
            try:
                divs = self.driver.find_elements(By.TAG_NAME, 'div')
                for div in divs:
                    style = div.get_attribute('style')
                    if style and 'background-image' in style:
                        match = re.search(r'url\([\'"]?(.*?)[\'"]?\)', style)
                        if match:
                            src = match.group(1)
                            if self._is_valid_image(src):
                                if src not in seen_urls:
                                    seen_urls.add(src)
                                    image_urls.append(src)
            except:
                pass
            
            # Limit to 15
            image_urls = image_urls[:15]
            
            # Listing Type & Property Type
            listing_type = ListingType.SALE if listing_type_id == 1 else ListingType.RENT
            
            prop_type = PropertyType.APARTMENT
            t_lower = title.lower()
            if 'casa' in t_lower: prop_type = PropertyType.HOUSE
            elif 'villa' in t_lower: prop_type = PropertyType.VILLA
            elif 'solar' in t_lower or 'terreno' in t_lower: prop_type = PropertyType.LAND
            elif 'local' in t_lower: prop_type = PropertyType.COMMERCIAL

            # Source ID
            source_id = None
            try:
                # URL is like .../slug-12345
                match = re.search(r'-(\d+)$', url)
                if match:
                    source_id = match.group(1)
            except:
                pass

            data = {
                'title': title,
                'price': price,
                'price_currency': currency,
                'construction_size': size,
                'bedrooms': bedrooms,
                'bathrooms': float(bathrooms),
                'url': url,
                'source_url': url,
                'source_id': source_id,
                'source_site': self.SOURCE_NAME,
                'listing_type': listing_type,
                'property_type': prop_type,
                'sector': sector,
                'image_urls': image_urls,
                'scraped_at': datetime.utcnow()
            }
            return data

        except Exception as e:
            logger.error(f"Parse error for {url}: {e}")
            return None

    def _is_valid_image(self, src: str) -> bool:
        if not src: return False
        if src.startswith('/'): src = self.BASE_URL + src
        
        lower = src.lower()
        
        # Extensions
        if lower.endswith('.svg'): return False
        
        # Keywords to exclude
        bad_keywords = ['whatsapp', 'ic_', 'icon', 'logo', 'avatar', 'profile', 'facebook', 'twitter', 'youtube', 'instagram', 'banner']
        if any(k in lower for k in bad_keywords):
            return False
            
        # Domain check (keep it to cloudfront or mudate assets)
        if 'cloudfront.net' not in lower and 'mudate.net' not in lower:
            return False
            
        return True

    def save_property(self, data: Dict[str, Any]) -> bool:
        if not data: return False
        try:
            from core.database import db_session
            with db_session() as session:
                prop, action = self.update_service.save_or_update(
                    session=session,
                    source_url=data.get('url', ''),
                    data=data
                )
                session.commit()
                return True if prop else False
        except Exception as e:
            logger.error(f"Error saving: {e}")
            return False
