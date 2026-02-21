"""
TuCasaRD Scraper v2 - Crawl4AI Implementation
Replaces the Playwright-based tucasard.py
Uses regex extraction for React SPA compatibility
"""

import asyncio
import re
import json
from typing import Optional, Dict, Any, List

from crawl4ai import CrawlerRunConfig
from crawl4ai.extraction_strategy import JsonCssExtractionStrategy

from scrapers.base_crawler import BaseCrawler
from scrapers.extraction_schemas import PropertyExtraction


class TuCasaRDCrawler(BaseCrawler):
    """Crawl4AI scraper for tucasard.com"""
    
    SOURCE_NAME = "tucasard"
    BASE_URL = "https://tucasard.com"
    
    async def get_listing_urls(
        self, 
        listing_type: str = "sale", 
        max_pages: int = 5,
        start_page: int = 1
    ) -> List[str]:
        """Get property listing URLs using regex on rendered HTML (React SPA)."""
        urls = []
        
        # Build base URL for listing type
        if listing_type == "rent":
            base_url = f"{self.BASE_URL}/propiedades/alquiler"
        else:
            base_url = f"{self.BASE_URL}/propiedades/venta"
        
        for page_num in range(start_page, max_pages + 1):
            page_url = f"{base_url}?page={page_num}"
            print(f"📄 Fetching page {page_num}: {page_url}")
            
            try:
                config = CrawlerRunConfig(
                    wait_until="domcontentloaded",
                    page_timeout=60000,
                    delay_before_return_html=5.0,  # Extra time for React hydration
                )
                
                result = await self.crawler.arun(url=page_url, config=config)
                
                if result.success and result.html:
                    # Use regex to find property links in rendered HTML
                    page_urls = re.findall(
                        r'href=["\']?(https://tucasard\.com/propiedad/[^"\'>\s]+)["\']?',
                        result.html
                    )
                    # Also try relative URLs
                    rel_urls = re.findall(
                        r'href=["\']?(/propiedad/[^"\'>\s]+)["\']?',
                        result.html
                    )
                    page_urls.extend([f"{self.BASE_URL}{u}" for u in rel_urls])
                    
                    # Deduplicate
                    page_urls = list(set(page_urls))
                    new_urls = [u for u in page_urls if u not in urls]
                    urls.extend(new_urls)
                    print(f"   Found {len(new_urls)} listings (Total: {len(urls)})")
                    
                    if not new_urls:
                        print("   No new listings, stopping pagination")
                        break
                else:
                    print(f"   Failed to load page")
                    break
                    
                await asyncio.sleep(2)
                
            except Exception as e:
                print(f"   ⚠️ Error: {e}")
                break
        
        return list(set(urls))
    
    async def extract_property(self, url: str) -> Optional[Dict[str, Any]]:
        """Extract property data from a detail page using regex on HTML."""
        try:
            print(f"🏠 Scraping: {url}")
            
            config = CrawlerRunConfig(
                wait_until="domcontentloaded",
                page_timeout=60000,
                delay_before_return_html=4.0,
            )
            
            result = await self.crawler.arun(url=url, config=config)
            
            if not result.success:
                print(f"   [ERROR] Failed to load page")
                return None
            
            data = {}
            
            # Use markdown for text extraction (cleaner than raw HTML)
            text = result.markdown or result.html or ""
            html = result.html or ""
            
            # Extract contact info from HTML
            phone_match = re.search(r'href=["\']?tel:([^"\'>\s]+)', html)
            data['agent_phone'] = phone_match.group(1) if phone_match else None
            
            email_match = re.search(r'href=["\']?mailto:([^"\'>\s]+)', html)
            data['agent_email'] = email_match.group(1) if email_match else None
            
            # Extract title - look for property type keywords
            title_match = re.search(
                r'((?:Apartamento|Casa|Villa|Penthouse|Terreno|Solar|Local)[^\n]{10,150})',
                text, re.I
            )
            data['title'] = title_match.group(1).strip() if title_match else f"Propiedad en TuCasaRD"
            
            # Price
            price_match = re.search(r'(US\$|RD\$)\s*([\d,]+)', text)
            if price_match:
                currency = "USD" if "US" in price_match.group(1) else "DOP"
                price_str = price_match.group(2).replace(',', '')
                data['price'] = float(price_str) if price_str else None
                data['currency'] = currency
            
            # Listing type
            data['listing_type'] = 'rent' if 'alquiler' in text.lower() else 'sale'
            
            # Property type
            text_lower = text.lower()
            if 'apartamento' in text_lower:
                data['property_type'] = 'apartamento'
            elif 'casa' in text_lower:
                data['property_type'] = 'casa'
            elif 'villa' in text_lower:
                data['property_type'] = 'villa'
            elif 'penthouse' in text_lower:
                data['property_type'] = 'penthouse'
            elif 'terreno' in text_lower or 'solar' in text_lower:
                data['property_type'] = 'terreno'
            
            # Bedrooms
            bed_match = re.search(r'(\d+)\s*(?:Habitaci|Dormitori)', text, re.I)
            if bed_match:
                data['bedrooms'] = int(bed_match.group(1))
            
            # Bathrooms (stored as float to preserve .5 values)
            bath_match = re.search(r'([\d.]+)\s*Baño', text, re.I)
            if bath_match:
                data['bathrooms'] = float(bath_match.group(1))
            
            # Parking
            park_match = re.search(r'(\d+)\s*Parqueo', text, re.I)
            if park_match:
                data['parking_spots'] = int(park_match.group(1))
            
            # Size
            size_match = re.search(r'(\d[\d,.]*)\s*(?:m²|m2|metros)', text, re.I)
            if size_match:
                try:
                    size_str = size_match.group(1).replace(',', '')
                    data['size_m2'] = float(size_str)
                except (ValueError, TypeError):
                    pass
            
            # Location
            city_match = re.search(r'Ciudad[:\s]+([^\n]+)', text, re.I)
            if city_match:
                data['city'] = city_match.group(1).strip()
            
            sector_match = re.search(r'Sector[:\s]+([^\n]+)', text, re.I)
            if sector_match:
                data['sector'] = sector_match.group(1).strip()
            
            # Images from HTML
            image_urls = []
            img_matches = re.findall(
                r'(?:src|background-image)[=:]\s*["\']?(https?://[^"\'>\\s]+(?:cloudfront|cloudinary)[^"\'>\\s]*)',
                html, re.I
            )
            data['image_urls'] = list(set(img_matches))[:50]
            
            # Source ID from URL
            id_match = re.search(r'/propiedad/(\d+)', url)
            data['source_id'] = id_match.group(1) if id_match else None
            
            print(f"   ✓ Title: {data.get('title', 'N/A')[:50]}...")
            return data
            
        except Exception as e:
            print(f"   [ERROR] Error: {e}")
            return None


async def main():
    """Test the scraper."""
    scraper = TuCasaRDCrawler(headless=True)
    await scraper.run(max_pages=1, listing_type="sale", fresh_start=True)


if __name__ == "__main__":
    asyncio.run(main())
