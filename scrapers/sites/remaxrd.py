"""
REMAX RD Property Scraper
Real estate listings from remaxrd.com via their public API
No browser required - uses direct API calls
"""

import asyncio
import json
import httpx
import re
from datetime import datetime
from typing import Optional, Dict, Any, List

from core.database import db_session
from core.models import (
    Property, Agent, ScrapingLog,
    ListingType, PropertyType
)
from utils.progress_tracker import ProgressTracker
from services.update_service import UpdateService


class RemaxRDScraper:
    """Scraper for remaxrd.com real estate listings via API"""
    
    API_BASE = "https://api.remaxrd.com/v2"
    WEB_BASE = "https://www.remaxrd.com"
    SOURCE_NAME = "remaxrd"
    
    def __init__(self):
        self.client = None
    
    async def start_client(self):
        """Start the HTTP client"""
        self.client = httpx.AsyncClient(
            timeout=60.0,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json',
            }
        )
        print(f"[HTTP] Client started")
    
    async def close_client(self):
        """Close the HTTP client"""
        if self.client:
            await self.client.aclose()
        print("[HTTP] Client closed")
    
    def determine_property_type(self, text: str) -> PropertyType:
        """Determine property type from text"""
        text = (text or '').lower()
        if 'apartamento' in text:
            return PropertyType.APARTMENT
        elif 'casa' in text or 'villa' in text:
            return PropertyType.HOUSE
        elif 'terreno' in text or 'solar' in text:
            return PropertyType.LAND
        elif 'local' in text or 'comercial' in text or 'oficina' in text or 'nave' in text:
            return PropertyType.COMMERCIAL
        elif 'penthouse' in text:
            return PropertyType.PENTHOUSE
        return PropertyType.OTHER
    
    async def get_listing_page(self, page: int = 1, business: str = "sale") -> Dict[str, Any]:
        """Fetch a page of listings from the API
        
        Args:
            page: Page number (1-indexed)
            business: 'sale' or 'rent'
        """
        url = f"{self.API_BASE}/realestates"
        params = {
            'page': page,
            'business': business
        }
        
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def get_property_detail(self, property_id: int) -> Optional[Dict[str, Any]]:
        """Fetch detailed property info from the API"""
        url = f"{self.API_BASE}/realestates/{property_id}"
        
        try:
            response = await self.client.get(url)
            response.raise_for_status()
            return response.json().get('data')
        except Exception as e:
            print(f"   ⚠️ Error fetching detail for {property_id}: {e}")
            return None

    async def scrape_property(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape a single property by URL (resolves ID first)"""
        # Try to extract ID from URL (assuming valid remax URL)
        # However, Remax URLs don't always have ID in a simple way if slug is used.
        # But for this project, we assume we might have ID.
        pass
        # Actually, let's try to pass source_id if possible, but the signature is (url).
        # We can try to use text search or just return None if we can't parse.
        return None
    
    def build_property_url(self, realstate_type: str, slug: str) -> str:
        """Build the web URL for a property"""
        # Convert realstate_type to URL path
        type_map = {
            'apartamento': 'apartamento',
            'casa': 'casa',
            'terreno': 'terreno',
            'local comercial': 'local-comercial',
            'proyecto de apartamento': 'proyecto-de-apartamento',
            'nave industrial': 'nave-industrial',
            'villa': 'villa',
            'penthouse': 'penthouse'
        }
        type_slug = type_map.get((realstate_type or '').lower(), 'propiedad')
        return f"{self.WEB_BASE}/propiedad/{type_slug}/{slug}"
    
    def save_property(self, data: Dict[str, Any], detail: Dict[str, Any], session, update_service: UpdateService = None) -> Optional[Property]:
        """Save or update property to database using UpdateService"""
        # Build URL
        url = self.build_property_url(data.get('realstate_type'), data.get('slug'))
        
        # Get title from detail or build from type
        title = data.get('realstate_type', 'Propiedad')
        if detail and detail.get('info') and len(detail['info']) > 0:
            title = detail['info'][0].get('title', title)
        
        # Get description from detail
        description = None
        if detail and detail.get('info') and len(detail['info']) > 0:
            description = detail['info'][0].get('sanitized_description')
        
        # Helper to get field from detail or data
        def get_field(key):
            # Prioritize detail, but fallback to data if detail value is None
            if detail and detail.get(key) is not None: return detail[key]
            return data.get(key)
            
        # Price and currency
        price = float(data['price']) if data.get('price') else None
        currency = data.get('currency', {}).get('iso', 'USD')
        
        # Determine listing type
        business = (data.get('business_type') or '').lower()
        if 'alquiler' in business or 'rent' in business:
            listing_type = ListingType.RENT
        else:
            listing_type = ListingType.SALE
            
        # Get images from detail
        images = []
        if detail and detail.get('pictures'):
            images = [p['pictures'] for p in detail['pictures'] if p.get('pictures')]
        elif data.get('main_picture', {}).get('big'):
            images = [data['main_picture']['big']]

        # Helper for regex extraction
        def extract_from_text(text, patterns):
            if not text: return None
            for pattern in patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    try:
                        return float(match.group(1))
                    except (ValueError, TypeError):
                        pass
            return None

        # Get initial values
        beds = get_field('bedrooms')
        baths = get_field('bathrooms')
        
        # Regex Fallback if missing
        if not beds or not baths:
            desc_text = f"{title} {description or ''}"
            
            if not beds:
                beds = extract_from_text(desc_text, [
                    r'(\d+)\s*hab', r'(\d+)\s*dorm', r'(\d+)\s*bed',
                    r'(\d+)\s*reca', r'(\d+)\s*cam'
                ])
                
            if not baths:
                baths = extract_from_text(desc_text, [
                    r'(\d+(?:\.\d+)?)\s*ba', r'(\d+(?:\.\d+)?)\s*bath',
                    r'(\d+(?:\.\d+)?)\s*wc'
                ])

        # Prepare property data
        # Use get_field() to prioritize detail object where beds/baths live
        sqm_const = get_field('sqm_construction')
        sqm_land = get_field('sqm_land')
        
        property_data = {
            'title': title[:500],
            'description': description,
            'price': price,
            'price_currency': currency,
            'bedrooms': beds,
            'bathrooms': baths,
            'construction_size': float(sqm_const) if sqm_const else None,
            'lot_size': float(sqm_land) if sqm_land else None,
            'parking_spots': get_field('parking_spots'),
            'sector': get_field('sector'),
            'city': get_field('city'),
            'listing_type': listing_type,
            'property_type': self.determine_property_type(data.get('realstate_type', '')),
            'source_id': str(data.get('id')),
            'image_urls': images
        }
        
        # Prepare agent data
        agent_data = None
        if detail and detail.get('agent_list') and len(detail['agent_list']) > 0:
            agent_info = detail['agent_list'][0]
            if agent_info.get('name'):
                agent_data = {
                    'name': agent_info.get('name'),
                    'phone': agent_info.get('mobile') or agent_info.get('phone'),
                    'email': agent_info.get('email')
                }
        
        # Use UpdateService if provided
        if update_service:
            prop, action = update_service.save_or_update(
                session=session,
                source_url=url,
                data=property_data,
                agent_data=agent_data
            )
            return prop
        
        # Legacy behavior for backward compatibility
        existing = session.query(Property).filter_by(source_url=url).first()
        if existing:
            return None
        
        # Create property  
        prop = Property(
            source_site=self.SOURCE_NAME,
            source_url=url,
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
        # db_session() context manager handles commit
        print(f"   [OK] SAVED: {title[:50]}...")
        return prop
    
    async def run(self, max_pages: int = 300, listing_type: str = "all", fresh_start: bool = False, update_mode: bool = False):
        """Run the scraper
        
        Args:
            max_pages: Maximum pages to scrape per listing type
            listing_type: 'sale', 'rent', or 'all'
            fresh_start: If True, ignore saved progress
            update_mode: If True, use UpdateService to track changes
        """
        # Initialize progress tracker
        tracker = ProgressTracker(self.SOURCE_NAME, listing_type)
        
        # Initialize UpdateService if in update mode
        update_service = UpdateService(self.SOURCE_NAME) if update_mode else None
        
        if fresh_start:
            tracker.reset()
            print("[REFRESH] Starting fresh (ignoring saved progress)")
        
        # Get resume point
        start_page, last_url, prev_count = tracker.get_resume_point()
        
        # Create scraping log
        with db_session() as session:
            current_count = session.query(Property).filter_by(
                source_site=self.SOURCE_NAME
            ).count()
            
            log = ScrapingLog(
                source_site=self.SOURCE_NAME,
                started_at=datetime.now(),
                status='running'
            )
            session.add(log)
            session.flush()  # Get log_id without explicit commit
            log_id = log.id
        
        await self.start_client()
        
        saved_count = 0
        error_count = 0
        
        print(f"\n{'='*60}")
        print(f"[START] RemaxRD Scraper {'[UPDATE MODE]' if update_mode else ''}")
        print(f"{'='*60}")
        
        try:
            # Determine which phases to run
            phases = []
            if listing_type in ['sale', 'all']:
                phases.append('sale')
            if listing_type in ['rent', 'all']:
                phases.append('rent')
            
            for phase in phases:
                print(f"\n[PHASE] {phase.upper()} LISTINGS")
                print(f"{'-'*40}")
                
                page = 1
                total_pages = None
                
                while page <= max_pages:
                    print(f"\n[PAGE] Fetching page {page}...")
                    
                    try:
                        result = await self.get_listing_page(page=page, business=phase)
                        
                        # Get pagination info
                        meta = result.get('meta', {})
                        total_pages = meta.get('last_page', 1)
                        listings = result.get('data', [])
                        
                        if not listings:
                            print(f"   No more listings found.")
                            break
                        
                        print(f"   Found {len(listings)} listings (Page {page}/{min(total_pages, max_pages)})")
                        
                        # Fetch all detail pages for this batch concurrently (10 at a time)
                        semaphore = asyncio.Semaphore(10)

                        async def fetch_and_save(listing):
                            nonlocal saved_count, error_count
                            property_id = listing.get('id')
                            try:
                                async with semaphore:
                                    detail = await self.get_property_detail(property_id)
                                    await asyncio.sleep(0.1)
                                with db_session() as session:
                                    prop = self.save_property(listing, detail, session, update_service)
                                    if prop:
                                        saved_count += 1
                            except Exception as e:
                                print(f"   [ERROR] Error on property {property_id}: {e}")
                                error_count += 1

                        await asyncio.gather(*[fetch_and_save(l) for l in listings])
                        
                        # Save progress
                        tracker.save_progress(
                            current_page=page,
                            properties_scraped=saved_count,
                            extra_data={'phase': phase}
                        )
                        
                        # Check if we've reached the last page
                        if page >= total_pages:
                            print(f"   Reached last page ({total_pages})")
                            break
                        
                        page += 1
                        
                        # Small delay between pages
                        await asyncio.sleep(1)
                        
                    except Exception as e:
                        print(f"   [ERROR] Error on page {page}: {e}")
                        error_count += 1
                        page += 1
                        continue
            
            # Final count
            with db_session() as session:
                final_count = session.query(Property).filter_by(
                    source_site=self.SOURCE_NAME
                ).count()
                
                agent_count = session.query(Agent).filter_by(
                    source_site=self.SOURCE_NAME
                ).count()
                
                print(f"\n{'='*60}")
                print(f"[OK] SCRAPE COMPLETE!")
                print(f"   Started with: {current_count}")
                print(f"   Ended with: {final_count}")
                print(f"   New properties: {final_count - current_count}")
                print(f"   Agents: {agent_count}")
                print(f"   Saved: {saved_count} | Errors: {error_count}")
                print(f"{'='*60}")
                
                # Update log
                log = session.query(ScrapingLog).get(log_id)
                if log:
                    log.completed_at = datetime.now()
                    log.properties_found = final_count - current_count
                    log.properties_saved = saved_count
                    log.status = 'completed'
                    # db_session() context manager handles commit
            
            # Mark complete
            tracker.mark_complete(saved_count)
            
        except KeyboardInterrupt:
            print("\n\n⚠️ Scraping interrupted! Progress saved.")
            tracker.save_progress(current_page=page, properties_scraped=saved_count)
        
        finally:
            await self.close_client()


# Main entry point
async def main():
    scraper = RemaxRDScraper()
    await scraper.run(max_pages=300, listing_type="all")


if __name__ == "__main__":
    asyncio.run(main())
