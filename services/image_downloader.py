"""
Image Downloader Service
Downloads property images locally with thumbnail preservation.
Works without requiring new DB columns - uses local folder existence to track.
"""
import asyncio
import httpx
import logging
import os
from pathlib import Path
from typing import Optional, List
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.database import DATABASE_URL
from core.models import Property

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Base path for images
IMAGES_BASE_PATH = Path(__file__).parent.parent / "property_images"


class ImageDownloader:
    """Async batch downloader for property images."""
    
    def __init__(self, concurrency: int = 5):
        self.concurrency = concurrency
        self.client: Optional[httpx.AsyncClient] = None
        self.stats = {"downloaded": 0, "skipped": 0, "errors": 0}
        
    async def start(self):
        """Initialize HTTP client."""
        self.client = httpx.AsyncClient(
            timeout=30.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}
        )
        logger.info("🌐 Image downloader started")
        
    async def close(self):
        """Close HTTP client."""
        if self.client:
            await self.client.aclose()
        logger.info("🔒 Image downloader closed")
        
    def get_property_folder(self, source_site: str, source_id: str) -> Path:
        """Get the folder path for a property's images."""
        folder = IMAGES_BASE_PATH / source_site / source_id
        folder.mkdir(parents=True, exist_ok=True)
        return folder
    
    def is_already_downloaded(self, source_site: str, source_id: str) -> bool:
        """Check if property images already downloaded by checking folder existence."""
        folder = IMAGES_BASE_PATH / source_site / source_id
        thumb = folder / "thumbnail.jpg"
        return thumb.exists()
        
    async def download_image(self, url: str, save_path: Path) -> bool:
        """Download a single image."""
        if save_path.exists():
            return True  # Already downloaded
            
        try:
            response = await self.client.get(url)
            if response.status_code == 200:
                save_path.write_bytes(response.content)
                return True
            else:
                logger.warning(f"HTTP {response.status_code} for {url}")
                return False
        except Exception as e:
            logger.error(f"Error downloading {url}: {e}")
            return False
            
    async def download_property_images(self, prop: Property) -> bool:
        """Download all images for a single property."""
        if not prop.source_id or not prop.image_urls:
            return False
            
        # Skip if already downloaded
        if self.is_already_downloaded(prop.source_site, prop.source_id):
            self.stats["skipped"] += 1
            return True
            
        folder = self.get_property_folder(prop.source_site, prop.source_id)
        
        # Parse image_urls (stored as JSON string or list)
        image_urls = prop.image_urls
        if isinstance(image_urls, str):
            import json
            try:
                image_urls = json.loads(image_urls)
            except:
                image_urls = []
                
        if not image_urls:
            return False
            
        # Download thumbnail (first image)
        thumbnail_url = image_urls[0] if image_urls else None
        if thumbnail_url:
            ext = self._get_extension(thumbnail_url)
            thumb_path = folder / f"thumbnail{ext}"
            await self.download_image(thumbnail_url, thumb_path)
                
        # Download gallery images
        for i, url in enumerate(image_urls):
            ext = self._get_extension(url)
            img_path = folder / f"{str(i+1).zfill(3)}{ext}"
            await self.download_image(url, img_path)
            
        self.stats["downloaded"] += 1
        return True
        
    def _get_extension(self, url: str) -> str:
        """Extract file extension from URL."""
        url_lower = url.lower()
        if '.png' in url_lower:
            return '.png'
        elif '.webp' in url_lower:
            return '.webp'
        elif '.gif' in url_lower:
            return '.gif'
        return '.jpg'  # Default
        
    async def run(self, source_site: str = None, limit: int = None):
        """Run the image download pipeline."""
        await self.start()
        
        engine = create_engine(DATABASE_URL)
        Session = sessionmaker(bind=engine, autoflush=False)
        session = Session()
        
        # Query properties with image URLs
        query = session.query(Property).filter(
            Property.image_urls.isnot(None)
        )
        
        if source_site:
            query = query.filter(Property.source_site == source_site)
            
        if limit:
            query = query.limit(limit)
            
        properties = query.all()
        total = len(properties)
        logger.info(f"📸 Found {total} properties to check for images")
        
        for i, prop in enumerate(properties):
            try:
                await self.download_property_images(prop)
                
                if (i + 1) % 25 == 0:
                    logger.info(f"Progress: {i+1}/{total} | Downloaded: {self.stats['downloaded']} | Skipped: {self.stats['skipped']}")
                    
            except Exception as e:
                self.stats["errors"] += 1
                logger.error(f"Error processing {prop.id}: {e}")
                
        await self.close()
        
        logger.info(f"✅ Complete! Downloaded: {self.stats['downloaded']} | Skipped: {self.stats['skipped']} | Errors: {self.stats['errors']}")


async def main():
    """CLI entry point."""
    import sys
    
    source = sys.argv[1] if len(sys.argv) > 1 else None
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
    
    downloader = ImageDownloader()
    await downloader.run(source_site=source, limit=limit)


if __name__ == "__main__":
    asyncio.run(main())
