"""
Inmobiliaria Grupal Scraper - Selenium Version
Uses undetected-chromedriver to bypass anti-bot protection
"""
import re
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from core.models import ListingType, PropertyType, Property
from core.database import db_session
from services.update_service import UpdateService

logger = logging.getLogger(__name__)

class GrupalSeleniumScraper:
    """Selenium-based scraper for inmobiliariagrupal.com"""
    
    SOURCE_NAME = "inmobiliariagrupal"
    BASE_URL = "https://www.inmobiliariagrupal.com"
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver = None
        self.update_service = UpdateService(self.SOURCE_NAME)
        
    def start_browser(self):
        """Start undetected Chrome browser"""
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
        """Get listing URLs for a specific type (1=Sale, 2=Rent) with crash recovery"""
        urls = []
        consecutive_failures = 0

        for page_num in range(1, max_pages + 1):
            url = f"{self.BASE_URL}/propiedades?listing_type={listing_type_id}&currency=US&page={page_num}"
            logger.info(f"Scraping page {page_num}: {url}")

            try:
                # Check browser health before each page
                if not self._is_browser_alive():
                    logger.warning("Browser died during URL collection - restarting")
                    self._restart_browser()

                self.driver.get(url)
                time.sleep(3)  # Reduced wait

                # Find all property links
                links = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="/propiedad/"]')
                new_links = []
                for link in links:
                    href = link.get_attribute('href')
                    if href and '/propiedad/' in href and href not in urls and href not in new_links:
                        new_links.append(href)

                logger.info(f"Found {len(new_links)} listings on page {page_num}")

                if not new_links:
                    logger.info("No more listings found.")
                    break

                urls.extend(new_links)
                consecutive_failures = 0  # Reset on success

            except Exception as e:
                logger.error(f"Error on page {page_num}: {e}")
                consecutive_failures += 1

                # Try to recover browser
                if not self._is_browser_alive():
                    try:
                        logger.warning("Browser crashed - attempting restart")
                        self._restart_browser()
                    except Exception:
                        logger.error("Cannot restart browser during URL collection")
                        break

                # If too many failures, stop
                if consecutive_failures >= 3:
                    logger.error("3 consecutive failures during URL collection - stopping")
                    break

        return list(set(urls))
    
    def _is_browser_alive(self) -> bool:
        """Check if the browser is still responsive"""
        try:
            _ = self.driver.title
            return True
        except Exception:
            return False

    def _restart_browser(self):
        """Close and restart the browser"""
        logger.warning("Browser crashed or unresponsive - restarting...")
        self.close_browser()
        time.sleep(3)
        self.start_browser()
        logger.info("Browser restarted successfully")

    def _get_existing_urls(self) -> set:
        """Get URLs already scraped from database for skip check"""
        with db_session() as session:
            existing = session.query(Property.source_url).filter_by(
                source_site=self.SOURCE_NAME
            ).all()
            return {row[0] for row in existing if row[0]}

    def run(self, max_pages: int = 5, listing_type_name: str = 'sale'):
        """Main execution method with auto-restart on crash and URL skip"""
        type_id = 1  # Sale
        if listing_type_name == 'rent':
            type_id = 2

        logger.info(f"Starting scrape for {listing_type_name} (ID: {type_id})")

        # Get already-scraped URLs to skip them
        existing_urls = self._get_existing_urls()
        logger.info(f"Found {len(existing_urls)} already-scraped URLs in database")

        self.start_browser()

        try:
            urls = self.get_listing_urls(type_id, max_pages)
            logger.info(f"Total unique URLs found: {len(urls)}")

            # Filter out already-scraped URLs
            new_urls = [u for u in urls if u not in existing_urls]
            skipped = len(urls) - len(new_urls)
            logger.info(f"Skipping {skipped} already-scraped | {len(new_urls)} new to scrape")

            consecutive_failures = 0
            for i, url in enumerate(new_urls, 1):
                logger.info(f"[{i}/{len(new_urls)}] Scraping: {url}")
                try:
                    # Check if browser is still alive before scraping
                    if not self._is_browser_alive():
                        self._restart_browser()

                    data = self.parse(url, listing_type_name)
                    if data:
                        self.save_property(data)
                        logger.info(f"Saved: {data.get('title', 'Unknown')[:50]}")
                        consecutive_failures = 0
                    else:
                        logger.warning(f"Failed to scrape: {url}")
                        consecutive_failures += 1

                    # Reduced delay between properties
                    time.sleep(1)
                except Exception as e:
                    logger.error(f"Error scraping {url}: {e}")
                    consecutive_failures += 1
                    # If browser crashed, restart it
                    if not self._is_browser_alive():
                        try:
                            self._restart_browser()
                        except Exception as restart_err:
                            logger.error(f"Failed to restart browser: {restart_err}")
                            break

                # If too many consecutive failures, restart browser
                if consecutive_failures >= 5:
                    logger.warning(f"5 consecutive failures - restarting browser")
                    try:
                        self._restart_browser()
                        consecutive_failures = 0
                    except Exception:
                        logger.error("Cannot restart browser - stopping")
                        break

        finally:
            self.close_browser()
            
    def parse(self, url: str, listing_type_name: str = 'sale') -> Optional[Dict[str, Any]]:
        """Scrape a single property page"""
        try:
            self.driver.get(url)
            time.sleep(3)  # Reduced wait for React hydration

            # Scroll to trigger lazy loading
            self.driver.execute_script("window.scrollTo(0, 500)")
            time.sleep(1)

            # Don't fail if h1 not found - continue anyway
            page_text = self.driver.page_source
            if len(page_text) < 1000:
                logger.warning(f"Page appears empty on {url}")
                return None
            
            # --- Extraction Logic ---
            
            # Title
            try:
                title = self.driver.find_element(By.TAG_NAME, 'h1').text.strip()
            except NoSuchElementException:
                title = ""
            
            # Fallback: extract title from URL if empty
            if not title:
                # URL like /propiedad/apartamento-en-venta-ubicado-en-piantini-8507
                try:
                    url_slug = url.split('/propiedad/')[-1].split('-')[:-1]  # Remove ID
                    title = ' '.join(url_slug).replace('-', ' ').title()
                except (IndexError, ValueError):
                    title = "Propiedad en Grupal"
            
            # Price & Currency
            price = 0.0
            currency = 'USD'
            try:
                page_text = self.driver.page_source
                price_match = re.search(r'(US\$|RD\$)\s*([\d,]+(?:\.\d{2})?)', page_text)
                if price_match:
                    currency = 'USD' if 'US$' in price_match.group(1) else 'DOP'
                    price = float(price_match.group(2).replace(',', ''))
            except Exception as e:
                logger.debug(f"Price extraction error: {e}")
            
            # Size (m²)
            size = 0.0
            try:
                size_match = re.search(r'(\d+(?:,\d+)?)\s*(?:m²|mts?2?|metros)', page_text, re.IGNORECASE)
                if size_match:
                    size = float(size_match.group(1).replace(',', ''))
            except (ValueError, TypeError):
                pass
            
            # Bedrooms
            bedrooms = 0
            try:
                bed_match = re.search(r'(\d+)\s*(?:hab|dorm|bedroom|cuarto)', page_text, re.IGNORECASE)
                if bed_match:
                    bedrooms = int(bed_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Bathrooms (stored as float to preserve .5 values)
            bathrooms = 0.0
            try:
                bath_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:ba[ñn]o|bathroom)', page_text, re.IGNORECASE)
                if bath_match:
                    bathrooms = float(bath_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Parking
            parking = 0
            try:
                park_match = re.search(r'(\d+)\s*(?:parqueo|parking|garage|estacionamiento)', page_text, re.IGNORECASE)
                if park_match:
                    parking = int(park_match.group(1))
            except (ValueError, TypeError):
                pass
            
            # Description
            description = ""
            try:
                desc_el = self.driver.find_element(By.CSS_SELECTOR, '[class*="description"], [class*="descripcion"], .property-description')
                description = desc_el.text.strip()[:2000]
            except NoSuchElementException:
                pass
            
            # Location
            city = None
            sector = None
            try:
                loc_match = re.search(r'ubicaci[oó]n[:\s]*([^,\n]+)(?:,\s*([^\n]+))?', page_text, re.IGNORECASE)
                if loc_match:
                    sector = loc_match.group(1).strip()
                    city = loc_match.group(2).strip() if loc_match.group(2) else None
            except (AttributeError, IndexError):
                pass
            
            # Images
            images = []
            try:
                img_elements = self.driver.find_elements(By.CSS_SELECTOR, 'img[src*="inmobiliariagrupal"]')
                for img in img_elements[:10]:
                    src = img.get_attribute('src')
                    if src and 'logo' not in src.lower():
                        images.append(src)
            except NoSuchElementException:
                pass
            
            # Listing type
            listing_type = ListingType.SALE if listing_type_name == 'sale' else ListingType.RENT
            
            # Construct data
            data = {
                'title': title,
                'price': price,
                'currency': currency,
                'size_m2': size,
                'bedrooms': bedrooms,
                'bathrooms': bathrooms,  # Float to preserve .5 values
                'parking_spots': parking,
                'description': description,
                'url': url,
                'source_site': self.SOURCE_NAME,
                'listing_type': listing_type,
                'property_type': PropertyType.APARTMENT,  # Default
                'city': city,
                'sector': sector,
                'images': images,
                'scraped_at': datetime.utcnow()
            }
            
            return data
            
        except Exception as e:
            logger.error(f"Parse error for {url}: {e}")
            return None
            
    def save_property(self, data: Dict[str, Any]):
        """Save using update service"""
        if not data:
            return
        with db_session() as session:
            self.update_service.save_or_update(
                session=session,
                source_url=data.get('url', ''),
                data=data
            )
            # db_session() context manager handles commit
