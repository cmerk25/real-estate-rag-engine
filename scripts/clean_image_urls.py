"""
Image URL Cleaner - Removes logos, WhatsApp icons, agent photos, and junk from property image_urls.
Run with: python clean_image_urls.py [--dry-run] [--source SOURCE]
"""

import json
import re
import sys
import logging
from core.database import db_session
from core.models import Property

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)

# ============================================================
# Patterns that indicate a URL is NOT a property photo
# ============================================================
BAD_URL_PATTERNS = re.compile(
    r"""
    whatsapp           |   # WhatsApp icons
    \.svg              |   # SVG icons/logos (never property photos)
    logo               |   # Site logos
    favicon            |   # Favicons
    icon               |   # Generic icons
    avatar             |   # Agent avatars
    profile            |   # Agent profile pics
    placeholder        |   # Placeholder images
    no[\-_]?image      |   # "no-image" placeholders
    transparent        |   # Transparent/blank images
    watermark          |   # Watermark overlays
    remax-balloon      |   # REMAX branding balloon
    brand              |   # Branding images
    spinner            |   # Loading spinners
    loading            |   # Loading indicators
    default[\-_]photo  |   # Default photos
    blank\.             |  # blank.gif, blank.png etc
    1x1\.              |   # 1x1 pixel tracking images
    pixel\.            |   # Tracking pixels
    spacer             |   # Spacer images
    badge              |   # Badge/seal images
    ribbon             |   # Ribbon/banner overlays
    stamp                  # Stamp overlays
    """,
    re.IGNORECASE | re.VERBOSE
)

# URLs that are too short to be real property images
MIN_URL_LENGTH = 30

# Known bad static paths (site chrome, not property photos)
BAD_STATIC_PATHS = re.compile(
    r"""
    /static/(?:icons|logos|badges|ui|assets/icons|assets/logos)  |
    /img/(?:icons|logos|ui)                                      |
    /images/(?:icons|logos|site|common)
    """,
    re.IGNORECASE | re.VERBOSE
)


def is_bad_image(url: str) -> str | None:
    """
    Returns the reason the URL is bad, or None if it's a good property image.
    """
    if not url or not url.strip():
        return "empty"
    
    url = url.strip()
    
    if len(url) < MIN_URL_LENGTH:
        return "too_short"
    
    if BAD_URL_PATTERNS.search(url):
        return f"pattern:{BAD_URL_PATTERNS.search(url).group()}"
    
    if BAD_STATIC_PATHS.search(url):
        return "static_path"
    
    return None


def clean_images(dry_run: bool = True, source_filter: str = None):
    """Clean bad image URLs from all properties."""
    
    with db_session() as session:
        query = session.query(Property).filter(Property.image_urls.isnot(None))
        if source_filter:
            query = query.filter(Property.source_site == source_filter)
        
        properties = query.all()
        logger.info(f"📸 Scanning {len(properties)} properties...")
        
        stats = {
            "properties_scanned": 0,
            "properties_modified": 0,
            "urls_removed": 0,
            "urls_kept": 0,
            "main_image_fixed": 0,
            "reasons": {},
        }
        
        for prop in properties:
            stats["properties_scanned"] += 1
            
            # Parse image_urls
            try:
                urls = json.loads(prop.image_urls) if isinstance(prop.image_urls, str) else prop.image_urls
            except (json.JSONDecodeError, TypeError):
                continue
            
            if not urls or not isinstance(urls, list):
                continue
            
            # Filter
            clean_urls = []
            removed_any = False
            
            for url in urls:
                reason = is_bad_image(url)
                if reason:
                    stats["urls_removed"] += 1
                    stats["reasons"][reason] = stats["reasons"].get(reason, 0) + 1
                    removed_any = True
                else:
                    clean_urls.append(url)
                    stats["urls_kept"] += 1
            
            if removed_any:
                stats["properties_modified"] += 1
                
                if not dry_run:
                    prop.image_urls = json.dumps(clean_urls) if clean_urls else None
                    
                    # Fix main_image_url if it was a bad image
                    if prop.main_image_url:
                        main_reason = is_bad_image(prop.main_image_url)
                        if main_reason:
                            prop.main_image_url = clean_urls[0] if clean_urls else None
                            stats["main_image_fixed"] += 1
            
            # Progress
            if stats["properties_scanned"] % 2000 == 0:
                logger.info(f"  Progress: {stats['properties_scanned']}/{len(properties)} scanned, {stats['urls_removed']} removed")
        
        if not dry_run:
            session.commit()
            logger.info("✅ Changes committed to database!")
        
        # Report
        mode = "DRY RUN" if dry_run else "APPLIED"
        logger.info(f"\n{'='*60}")
        logger.info(f"  IMAGE CLEANUP REPORT ({mode})")
        logger.info(f"{'='*60}")
        logger.info(f"  Properties scanned:  {stats['properties_scanned']}")
        logger.info(f"  Properties modified:  {stats['properties_modified']}")
        logger.info(f"  URLs removed:         {stats['urls_removed']}")
        logger.info(f"  URLs kept:            {stats['urls_kept']}")
        logger.info(f"  Main images fixed:    {stats['main_image_fixed']}")
        logger.info(f"")
        logger.info(f"  Removal reasons:")
        for reason, count in sorted(stats["reasons"].items(), key=lambda x: -x[1]):
            logger.info(f"    {reason:30s} {count:>6}")
        logger.info(f"{'='*60}")
        
        return stats


if __name__ == "__main__":
    dry_run = "--dry-run" in sys.argv
    source = None
    
    for i, arg in enumerate(sys.argv):
        if arg == "--source" and i + 1 < len(sys.argv):
            source = sys.argv[i + 1]
    
    if not dry_run and "--apply" not in sys.argv:
        print("⚠️  Run with --dry-run to preview, or --apply to execute changes.")
        print("   Usage: python clean_image_urls.py [--dry-run | --apply] [--source SOURCE]")
        sys.exit(1)
    
    clean_images(dry_run=dry_run, source_filter=source)
