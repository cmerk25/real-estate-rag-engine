"""
Plusval Scraper v2 - Crawl4AI Implementation
Replaces the static requests-based plusval.py
"""

import asyncio
import re
from datetime import datetime
from typing import Optional, Dict, Any, List

from crawl4ai import CrawlerRunConfig

from scrapers.base_crawler import BaseCrawler
from core.models import ListingType, PropertyType


class PlusvalCrawler(BaseCrawler):
    """Crawl4AI scraper for plusval.com.do"""
    
    SOURCE_NAME = "plusval"
    BASE_URL = "https://plusval.com.do"
    
    async def get_listing_urls(
        self, 
        listing_type: str = "sale", 
        max_pages: int = 5,
        start_page: int = 1
    ) -> List[str]:
        """Get property listing URLs from search pages."""
        urls = []
        
        # Plusval uses action=1 for sale, action=2 for rent
        action = "1" if listing_type == "sale" else "2"
        
        for page_num in range(start_page, max_pages + 1):
            page_url = f"{self.BASE_URL}/buscar?action={action}&coin=2&source=home&page={page_num}"
            print(f"📄 Fetching page {page_num}: {page_url}")
            
            try:
                config = CrawlerRunConfig(
                    wait_until="domcontentloaded",
                    page_timeout=30000,
                    delay_before_return_html=2.0,
                )
                
                result = await self.crawler.arun(url=page_url, config=config)
                
                if result.success and result.html:
                    # Extract property URLs using regex
                    page_urls = re.findall(
                        r'href=["\']?(/propiedad/[^"\'>\s]+)["\']?',
                        result.html
                    )
                    # Make absolute and deduplicate
                    page_urls = list(set([f"{self.BASE_URL}{u}" for u in page_urls]))
                    
                    # Filter out non-property links
                    page_urls = [u for u in page_urls if re.search(r'/propiedad/\d+', u)]
                    
                    new_urls = [u for u in page_urls if u not in urls]
                    urls.extend(new_urls)
                    print(f"   Found {len(new_urls)} listings (Total: {len(urls)})")
                    
                    if not new_urls:
                        print("   No new listings, stopping pagination")
                        break
                else:
                    print(f"   Failed to load page")
                    break
                    
                await asyncio.sleep(1)  # Polite delay
                
            except Exception as e:
                print(f"   ⚠️ Error: {e}")
                break
        
        return list(set(urls))
    
    async def extract_property(self, url: str) -> Optional[Dict[str, Any]]:
        """Extract property data from a detail page."""
        try:
            print(f"🏠 Scraping: {url}")
            
            config = CrawlerRunConfig(
                wait_until="domcontentloaded",
                page_timeout=30000,
                delay_before_return_html=2.0,
            )
            
            result = await self.crawler.arun(url=url, config=config)
            
            if not result.success:
                print(f"   [ERROR] Failed to load page")
                return None
            
            data = {}
            html = result.html or ""
            text = result.markdown or html
            
            # Extract from OG tags first (most reliable)
            og_title = re.search(r'<meta[^>]*property="og:title"[^>]*content="([^"]+)"', html)
            data['title'] = og_title.group(1) if og_title else "Propiedad en Plusval"
            
            og_desc = re.search(r'<meta[^>]*property="og:description"[^>]*content="([^"]+)"', html)
            data['description'] = og_desc.group(1) if og_desc else None
            
            # Extract all property images from Flickity carousel
            images = []

            # Method 1: Extract from img src in property carousel
            img_srcs = re.findall(r'<img[^>]+src="(https://cdn\.plusval\.com\.do/properties/[^"]+)"', html)
            images.extend(img_srcs)

            # Method 2: Extract from data-flickity-lazyload (lazy-loaded images)
            lazy_imgs = re.findall(r'data-flickity-lazyload="(https://cdn\.plusval\.com\.do/properties/[^"]+)"', html)
            images.extend(lazy_imgs)

            # Method 3: Fallback to og:image if no carousel images found
            if not images:
                og_image = re.search(r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"', html)
                if og_image:
                    images.append(og_image.group(1))

            # Remove duplicates and limit to 30 images
            data['image_urls'] = list(dict.fromkeys(images))[:30]
            
            # Price - look for price patterns
            price_match = re.search(r'(US\$|RD\$)\s*([\d,]+)', text)
            if price_match:
                currency = "USD" if "US" in price_match.group(1) else "DOP"
                price_str = price_match.group(2).replace(',', '')
                data['price'] = float(price_str) if price_str else None
                data['currency'] = currency
            
            # Listing type from URL or content
            data['listing_type'] = 'rent' if 'alquiler' in url.lower() or 'alquiler' in text.lower() else 'sale'
            
            # Features using icon patterns
            bed_match = re.search(r'fa-bed[^>]*>[^<]*</i>\s*(\d+)', html)
            if bed_match:
                data['bedrooms'] = int(bed_match.group(1))
            
            bath_match = re.search(r'fa-bath[^>]*>[^<]*</i>\s*([\d.]+)', html)  # Support decimal values
            if bath_match:
                data['bathrooms'] = float(bath_match.group(1))  # Float to preserve .5 values
            
            park_match = re.search(r'fa-car[^>]*>[^<]*</i>\s*(\d+)', html)
            if park_match:
                data['parking_spots'] = int(park_match.group(1))
            
            size_match = re.search(r'fa-ruler[^>]*>[^<]*</i>\s*([\d,.]+)', html)
            if size_match:
                try:
                    data['size_m2'] = float(size_match.group(1).replace(',', ''))
                except (ValueError, TypeError):
                    pass
            
            # Source ID from URL
            id_match = re.search(r'/propiedad/.*?-(\d+)$', url)
            if not id_match:
                id_match = re.search(r'/propiedad/(\d+)', url)
            data['source_id'] = id_match.group(1) if id_match else None
            
            print(f"   ✓ Title: {data.get('title', 'N/A')[:50]}...")
            return data
            
        except Exception as e:
            print(f"   [ERROR] Error: {e}")
            return None


async def main():
    """Test the scraper."""
    scraper = PlusvalCrawler(headless=True)
    await scraper.run(max_pages=1, listing_type="sale", fresh_start=True)


if __name__ == "__main__":
    asyncio.run(main())
