"""
Base Crawler - Abstract base class for all Crawl4AI scrapers.
Centralizes common logic: browser management, deduplication, progress tracking.
"""

import asyncio
import re
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any, List, Type
from pydantic import BaseModel

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
from crawl4ai.extraction_strategy import LLMExtractionStrategy, JsonCssExtractionStrategy

from core.database import db_session
from core.models import Property, Agent, ScrapingLog, ListingType, PropertyType
from services.update_service import UpdateService
from utils.progress_tracker import ProgressTracker
from utils.image_filter import filter_image_urls
from scrapers.extraction_schemas import PropertyExtraction


class BaseCrawler(ABC):
    """
    Abstract base class for Crawl4AI scrapers.
    
    Subclasses must implement:
    - SOURCE_NAME: str
    - BASE_URL: str  
    - get_listing_urls()
    - extract_property()
    """
    
    SOURCE_NAME: str = ""
    BASE_URL: str = ""
    
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.crawler: Optional[AsyncWebCrawler] = None
        
    async def start_crawler(self):
        """Initialize Crawl4AI crawler."""
        browser_config = BrowserConfig(
            headless=self.headless,
            viewport_width=1920,
            viewport_height=1080,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        self.crawler = AsyncWebCrawler(config=browser_config)
        await self.crawler.start()
        print(f"🌐 Crawl4AI started (headless={self.headless})")
        
    async def close_crawler(self):
        """Close crawler safely."""
        try:
            if self.crawler:
                await self.crawler.close()
            print("🔒 Crawler closed")
        except Exception as e:
            print(f"⚠️ Error closing crawler: {e}")
    
    # ============================================
    # Parsing Utilities (shared across scrapers)
    # ============================================
    
    def parse_price(self, price_str: str) -> tuple[Optional[float], str]:
        """Parse price string to (amount, currency)."""
        if not price_str:
            return None, "USD"
        
        text = price_str.upper()
        currency = "DOP" if ("RD$" in text or "RD" in text or "DOP" in text) else "USD"
        
        # Extract numbers
        numbers = re.findall(r'[\d,]+\.?\d*', text.replace(',', ''))
        if numbers:
            try:
                price = max([float(n.replace(',', '')) for n in numbers])
                return price, currency
            except:
                pass
        return None, currency
    
    def parse_listing_type(self, text: str) -> ListingType:
        """Parse listing type from text."""
        if not text:
            return ListingType.SALE
        text = text.lower()
        if 'alquiler' in text or 'rent' in text or 'renta' in text:
            return ListingType.RENT
        return ListingType.SALE
    
    def parse_property_type(self, text: str) -> PropertyType:
        """Parse property type from text."""
        if not text:
            return PropertyType.OTHER
        text = text.lower()
        if 'apartamento' in text or 'apartment' in text:
            return PropertyType.APARTMENT
        elif 'casa' in text or 'house' in text:
            return PropertyType.HOUSE
        elif 'villa' in text:
            return PropertyType.VILLA
        elif 'penthouse' in text:
            return PropertyType.PENTHOUSE
        elif 'terreno' in text or 'solar' in text or 'land' in text:
            return PropertyType.LAND
        elif 'local' in text or 'comercial' in text or 'office' in text or 'oficina' in text:
            return PropertyType.COMMERCIAL
        return PropertyType.OTHER
    
    # ============================================
    # Abstract Methods (must be implemented)
    # ============================================
    
    @abstractmethod
    async def get_listing_urls(
        self, 
        listing_type: str = "sale", 
        max_pages: int = 5,
        start_page: int = 1
    ) -> List[str]:
        """
        Get property listing URLs from search/listing pages.
        
        Args:
            listing_type: 'sale' or 'rent'
            max_pages: Maximum pages to crawl
            start_page: Page to start from (for resume)
            
        Returns:
            List of property detail page URLs
        """
        pass
    
    @abstractmethod
    async def extract_property(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Extract property data from a detail page.
        
        Args:
            url: Property detail page URL
            
        Returns:
            Dictionary with property data or None if extraction fails
        """
        pass
    
    # ============================================
    # Database Operations
    # ============================================
    
    def save_property(
        self, 
        data: Dict[str, Any], 
        session, 
        update_service: Optional[UpdateService] = None
    ) -> Optional[Property]:
        """Save or update property to database using UpdateService."""
        if not data.get('title'):
            return None
        
        # Handle price
        price = data.get('price')
        currency = data.get('currency', 'USD')
        if isinstance(price, str):
            price, currency = self.parse_price(price)
        
        # Build property data dict
        property_data = {
            'title': str(data.get('title', ''))[:500],
            'description': data.get('description'),
            'price': price,
            'price_currency': currency,
            'listing_type': self.parse_listing_type(data.get('listing_type', '')),
            'property_type': self.parse_property_type(data.get('property_type') or data.get('title', '')),
            'bedrooms': data.get('bedrooms'),
            'bathrooms': data.get('bathrooms'),
            'parking_spots': data.get('parking_spots'),
            'construction_size': data.get('size_m2'),
            'sector': data.get('sector'),
            'city': data.get('city'),
            'image_urls': filter_image_urls(data.get('image_urls', []))
        }
        
        # Build agent data dict
        agent_data = None
        if data.get('agent_name') or data.get('agent_phone'):
            agent_data = {
                'name': data.get('agent_name', f'{self.SOURCE_NAME.title()} Agent'),
                'phone': data.get('agent_phone'),
                'email': data.get('agent_email')
            }
        
        # Use UpdateService for deduplication + change tracking
        if update_service:
            prop, action = update_service.save_or_update(
                session=session,
                source_url=data['source_url'],
                data=property_data,
                agent_data=agent_data
            )
            return prop
        
        # Legacy fallback: simple insert with dupe check
        existing = session.query(Property).filter_by(source_url=data['source_url']).first()
        if existing:
            print(f"   ⏭️ Already exists")
            return existing
        
        prop = Property(
            source_site=self.SOURCE_NAME,
            source_url=data['source_url'],
            scraped_at=datetime.utcnow(),
            **property_data
        )
        
        if agent_data:
            agent = session.query(Agent).filter_by(
                phone=agent_data.get('phone'),
                source_site=self.SOURCE_NAME
            ).first()
            if not agent:
                agent = Agent(**agent_data, source_site=self.SOURCE_NAME)
                session.add(agent)
                session.flush()
            prop.agent_id = agent.id
        
        session.add(prop)
        print(f"   [OK] SAVED")
        return prop
    
    # ============================================
    # Main Run Method
    # ============================================
    
    async def run(
        self, 
        max_pages: int = 5, 
        listing_type: str = "all",
        fresh_start: bool = False,
        update_mode: bool = False
    ):
        """
        Run the scraper with resume capability.
        
        Args:
            max_pages: Maximum pages to scrape
            listing_type: 'sale', 'rent', or 'all'
            fresh_start: If True, ignore saved progress
            update_mode: If True, use UpdateService for change tracking
        """
        # Initialize progress tracker
        progress = ProgressTracker(self.SOURCE_NAME, listing_type)
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None
        
        # Check for resume
        start_page = 1
        initial_count = 0
        if not fresh_start:
            start_page, last_url, initial_count = progress.get_resume_point()
            if start_page > 1:
                print(f"\n🔄 Resuming from page {start_page} ({initial_count} already scraped)")
        
        # Determine types to scrape
        types_to_scrape = ['sale', 'rent'] if listing_type == 'all' else [listing_type]
        
        print(f"\n{'='*60}")
        print(f"[START] {self.SOURCE_NAME.upper()} Scraper (Crawl4AI) {'[UPDATE MODE]' if update_mode else ''}")
        print(f"{'='*60}\n")
        
        # Create log
        with db_session() as session:
            log = ScrapingLog(source_site=self.SOURCE_NAME, status='running')
            session.add(log)
            session.flush()
            log_id = log.id
        
        saved = initial_count
        errors = 0
        current_page = start_page
        
        try:
            await self.start_crawler()
            
            for ltype in types_to_scrape:
                print(f"\n📂 Scraping {ltype.upper()} listings...")
                urls = await self.get_listing_urls(ltype, max_pages, start_page)
                print(f"\n📋 Found {len(urls)} properties to process\n")
                
                for i, url in enumerate(urls, 1):
                    print(f"\n[{i}/{len(urls)}]", end=" ")
                    try:
                        data = await self.extract_property(url)
                        if data and data.get('title'):
                            data['source_url'] = url
                            with db_session() as session:
                                if self.save_property(data, session, update_service):
                                    saved += 1
                                    progress.save_progress(current_page, url, saved)
                        await asyncio.sleep(2)  # Rate limiting
                    except Exception as e:
                        print(f"   [ERROR] {e}")
                        errors += 1
                        if update_service:
                            update_service.stats["errors"] += 1
                    
                    # Update page estimate
                    if i % 20 == 0:
                        current_page += 1
            
            # Mark complete
            progress.mark_complete(saved)
            
            # Update log
            with db_session() as session:
                log = session.query(ScrapingLog).get(log_id)
                if log:
                    log.completed_at = datetime.utcnow()
                    log.status = 'completed'
                    log.properties_found = saved
                    log.properties_new = saved - initial_count
                    log.errors_count = errors
                    if update_service:
                        log.properties_updated = update_service.stats.get("updated", 0)
            
            # Print summary
            if update_service:
                update_service.print_summary()
            else:
                print(f"\n{'='*60}")
                print(f"[OK] DONE! Saved: {saved} | Errors: {errors}")
                print(f"{'='*60}\n")
                
        except KeyboardInterrupt:
            print(f"\n⚠️ Interrupted! Progress saved at page {current_page}")
            progress.save_progress(current_page, url if 'url' in dir() else None, saved)
        finally:
            await self.close_crawler()
