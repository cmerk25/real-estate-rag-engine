"""
Image Downloader - Standalone Script
Downloads property images locally with thumbnail preservation.
"""
import asyncio
import httpx
import json
import logging
import sys
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.database import DATABASE_URL
from core.models import Property

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Base path for images
IMAGES_BASE_PATH = Path(__file__).parent / "property_images"


async def download_images(source_site: str = None, limit: int = 100):
    """Download images for properties."""
    
    # HTTP client
    client = httpx.AsyncClient(
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}
    )
    
    # Database
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    
    # Query
    query = session.query(Property).filter(Property.image_urls.isnot(None))
    if source_site:
        query = query.filter(Property.source_site == source_site)
    if limit:
        query = query.limit(limit)
        
    properties = query.all()
    logger.info(f"📸 Found {len(properties)} properties to download")
    
    stats = {"downloaded": 0, "skipped": 0, "errors": 0}
    
    for i, prop in enumerate(properties):
        try:
            if not prop.source_id:
                continue
                
            # Create folder
            folder = IMAGES_BASE_PATH / prop.source_site / prop.source_id
            thumb_path = folder / "thumbnail.jpg"
            
            # Skip if already downloaded
            if thumb_path.exists():
                stats["skipped"] += 1
                continue
                
            folder.mkdir(parents=True, exist_ok=True)
            
            # Parse image URLs
            urls = prop.image_urls
            if isinstance(urls, str):
                try:
                    urls = json.loads(urls)
                except:
                    urls = []
                    
            if not urls:
                continue
                
            # Download thumbnail (first image)
            thumb_url = urls[0]
            ext = ".jpg"
            if ".png" in thumb_url.lower(): ext = ".png"
            elif ".webp" in thumb_url.lower(): ext = ".webp"
            
            try:
                resp = await client.get(thumb_url)
                if resp.status_code == 200:
                    (folder / f"thumbnail{ext}").write_bytes(resp.content)
            except Exception as e:
                logger.warning(f"Failed thumb {prop.source_id}: {e}")
                
            # Download gallery
            for j, url in enumerate(urls):
                ext = ".jpg"
                if ".png" in url.lower(): ext = ".png"
                elif ".webp" in url.lower(): ext = ".webp"
                
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        (folder / f"{str(j+1).zfill(3)}{ext}").write_bytes(resp.content)
                except:
                    pass
                    
            stats["downloaded"] += 1
            
            if (i + 1) % 10 == 0:
                logger.info(f"Progress: {i+1}/{len(properties)} | Downloaded: {stats['downloaded']} | Skipped: {stats['skipped']}")
                
        except Exception as e:
            stats["errors"] += 1
            logger.error(f"Error {prop.id}: {e}")
            
    await client.aclose()
    logger.info(f"✅ Done! Downloaded: {stats['downloaded']} | Skipped: {stats['skipped']} | Errors: {stats['errors']}")


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else None
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(download_images(source, limit))
