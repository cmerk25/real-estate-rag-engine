"""
Mudate Scraper v2 - Crawl4AI Implementation
Replaces the Playwright-based mudate.py
Uses robust regex extraction for full-page scanning (The "Nuclear Option")
"""

import asyncio
import re
import json
from typing import Optional, Dict, Any, List

from crawl4ai import CrawlerRunConfig

from scrapers.base_crawler import BaseCrawler

class MudateCrawler(BaseCrawler):
    """Crawl4AI scraper for mudate.net"""
    
    SOURCE_NAME = "mudate"
    BASE_URL = "https://mudate.net"
    
    async def get_listing_urls(
        self, 
        listing_type: str = "sale", 
        max_pages: int = 5,
        start_page: int = 1
    ) -> List[str]:
        """Get property listing URLs using regex on rendered HTML."""
        urls = []
        
        # Build base URL 
        # Mudate structure: /buscar?offer_type=rent vs sale
        type_qs = "rent" if listing_type == "rent" else "sale"
        
        # We'll use the search endpoint pattern from the legacy scraper
        # But we can also crawl the 'category' pages if easier
        base_url = f"{self.BASE_URL}/buscar?offer_type={type_qs}"
        
        for page_num in range(start_page, max_pages + 1):
            page_url = f"{base_url}&page={page_num}"
            print(f"📄 Fetching page {page_num}: {page_url}")
            
            try:
                config = CrawlerRunConfig(
                    wait_until="networkidle", # React hydration needs network idle
                    page_timeout=60000,
                    delay_before_return_html=3.0,
                )
                
                result = await self.crawler.arun(url=page_url, config=config)
                
                if result.success and result.html:
                    # Regex to find property links: /p/slug-id
                    # matches: href="/p/apartamento-en-venta-12345"
                    rel_urls = re.findall(
                        r'href=["\']?(/p/[^"\'>\s]+-\d+)["\']?',
                        result.html
                    )
                    
                    page_urls = [f"{self.BASE_URL}{u}" for u in rel_urls]
                    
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
        """
        Extract property data.
        Implements the 'Nuclear Option' full-text regex fallback from the start.
        """
        try:
            print(f"🏠 Scraping: {url}")
            
            config = CrawlerRunConfig(
                wait_until="networkidle",
                page_timeout=60000,
                delay_before_return_html=3.0,
            )
            
            result = await self.crawler.arun(url=url, config=config)
            
            if not result.success:
                print(f"   [ERROR] Failed to load page")
                return None
            
            data = {}
            html = result.html or ""
            # Crawl4AI cleaned text - perfect for the "Nuclear Option"
            full_text = result.cleaned_html or result.html or "" 
            
            # 1. basic Metadata from URL/HTML
            data['source_url'] = url
            
            # 2. Title - Robust Fallback Chain
            # H1
            title_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.I | re.DOTALL)
            if title_match:
                data['title'] = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
            
            # Fallback: OG:Title
            if not data.get('title'):
                og_match = re.search(r'property="og:title"\s+content="([^"]+)"', html)
                if og_match:
                    data['title'] = og_match.group(1)
            
            # Fallback: Document Title
            if not data.get('title'):
                doc_title = re.search(r'<title>(.*?)</title>', html, re.I)
                if doc_title:
                   data['title'] = doc_title.group(1).split('|')[0].strip()

            if not data.get('title'):
                 data['title'] = "Propiedad en Mudate" # Last resort
                 
            # 3. Source ID
            id_match = re.search(r'-(\d+)$', url)
            data['source_id'] = id_match.group(1) if id_match else None
            
            # 4. Listing Type (from URL/Text)
            data['listing_type'] = 'rent' if 'alquiler' in url.lower() or 'alquiler' in full_text.lower() else 'sale'
            
            # ==================================================================
            # THE NUCLEAR OPTION (Regex on Full Text)
            # This logic mimics the validated fix_mudate.py approach
            # ==================================================================
            
            # Price
            price_match = re.search(r'(?:US\$|USD|RD\$|DOP)\s*([\d,]+)', full_text)
            if price_match:
                curr_str = price_match.group(0).upper()
                data['currency'] = 'DOP' if 'RD' in curr_str or 'DOP' in curr_str else 'USD'
                data['price'] = float(price_match.group(1).replace(',', ''))
            
            # Bedrooms
            # "3 Habitaciones", "3 Hab", "3 Beds"
            bed_match = re.search(r'(\d+)\s*(?:Habitaci|Dormitori|Bed|Recamara)', full_text, re.I)
            if bed_match:
                data['bedrooms'] = int(bed_match.group(1))
            
            # Bathrooms
            # "2.5 Baños", "2 Bath"
            bath_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:Baño|Bath)', full_text, re.I)
            if bath_match:
                data['bathrooms'] = float(bath_match.group(1))
            
            # Parking
            park_match = re.search(r'(\d+)\s*(?:Parqueo|Estacionamiento)', full_text, re.I)
            if park_match:
                data['parking_spots'] = int(park_match.group(1))
            
            # Size
            # "150 m2", "150 Mt", "150 Mts"
            size_match = re.search(r'([\d,.]+)\s*(?:Mt|m2|Mts)', full_text, re.I)
            if size_match:
                data['size_m2'] = float(size_match.group(1).replace(',', ''))
                
            # Location (Sector)
            # Try to grab it from a specific container if possible, or fall back to title analysis
            # Mudate often puts it in the title: "Apartamento en Piantini"
            sector_match = re.search(r'en\s+([A-Z][a-zA-Z\s]+)(?:-|$)', data.get('title', ''), re.MULTILINE)
            if sector_match:
                possible_sector = sector_match.group(1).strip()
                # filter out generic words
                if len(possible_sector) > 3 and "Venta" not in possible_sector and "Alquiler" not in possible_sector:
                     data['sector'] = possible_sector

            # Images
            img_matches = re.findall(
                r'(?:src|href)=["\']?(https://[^"\'>\s]+\.(?:jpg|jpeg|png|webp))["\']?',
                html, re.I
            )
            data['image_urls'] = list(set([u for u in img_matches if 'mudate' in u or 'cloudinary' in u]))[:50]

            print(f"   ✓ Title: {data.get('title', 'N/A')[:50]}...")
            print(f"   ✓ Data: Price={data.get('price')} Beds={data.get('bedrooms')} Baths={data.get('bathrooms')}")
            
            return data
            
        except Exception as e:
            print(f"   [ERROR] Error: {e}")
            return None

async def main():
    """Test the scraper."""
    scraper = MudateCrawler(headless=True)
    await scraper.run(max_pages=1, listing_type="sale", fresh_start=True)

if __name__ == "__main__":
    asyncio.run(main())
