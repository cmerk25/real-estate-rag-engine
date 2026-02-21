"""
Image URL Filter Utility
Shared filter for all scrapers to reject junk images at collection time.
Prevents logos, flags, agent photos, icons, base64 junk, etc. from being stored.
"""
import re
from typing import List, Optional


# ============================================================
# Combined patterns from clean_image_urls.py (v1) + clean_images_v2.py
# ============================================================

# Pattern-based rejection (filename/path keywords)
BAD_KEYWORDS = re.compile(
    r"""
    whatsapp           |   # WhatsApp icons
    \.svg              |   # SVG graphics (never property photos)
    logo               |   # Site logos
    favicon            |   # Favicons
    icon               |   # Generic icons
    avatar             |   # Agent avatars
    profile            |   # Profile pics
    placeholder        |   # Placeholder images
    no[\-_]?image      |   # "no-image" placeholders
    transparent        |   # Transparent/blank images
    watermark          |   # Watermark overlays
    remax-balloon      |   # REMAX branding
    brand              |   # Branding images
    spinner            |   # Loading spinners
    loading            |   # Loading indicators
    default[\-_]photo  |   # Default photos
    blank\.            |   # blank.gif, blank.png
    1x1\.              |   # 1x1 tracking pixels
    pixel\.            |   # Tracking pixels
    spacer             |   # Spacer images
    badge              |   # Badge/seal images
    ribbon             |   # Ribbon overlays
    stamp                  # Stamp overlays
    """,
    re.IGNORECASE | re.VERBOSE
)

# Cloudfront static paths (grupal site chrome, flags, company logos)
STATIC_PATHS = re.compile(
    r"""
    cloudfront\.net/static/(?:properties|companies|agents)  |
    /static/(?:icons|logos|badges|ui|assets/icons|assets/logos)  |
    /img/(?:icons|logos|ui)  |
    /images/(?:icons|logos|site|common)
    """,
    re.IGNORECASE | re.VERBOSE
)

# Flag images (country flags)
FLAGS = re.compile(
    r'/(?:en|es|fr|de|it|pt|ru|zh|ar|ja|ko)\.(png|jpg|jpeg|gif|webp)$',
    re.IGNORECASE
)

# Agent/user profile paths
AGENT_PATHS = re.compile(
    r"""
    /users?/\d+/       |   # User profile paths
    /agents?/\d+/      |   # Agent profile paths
    /broker/           |   # Broker photos
    /foto.?agente      |   # Spanish agent photo
    /companies/        |   # Company logos
    /company-logo      |   # Company logos
    /office[_-]?logo   |   # Office logos
    /team/             |   # Team photos
    /staff/                # Staff photos
    """,
    re.IGNORECASE | re.VERBOSE
)

# Tiny image dimension indicators in URL
TINY_IMAGES = re.compile(
    r'[/_-](1x1|2x2|10x10|16x16|32x32|48x48|50x50|64x64|72x72|96x96)\b',
    re.IGNORECASE
)

# Minimum URL length for a real property image
MIN_URL_LENGTH = 30


def _is_base64_junk(url: str) -> bool:
    """Detect URLs with excessively long base64-encoded path segments (usually garbage)."""
    for part in url.split('/'):
        if len(part) > 200 and re.match(r'^[A-Za-z0-9+/=_-]+$', part):
            return True
    return False


def is_valid_property_image(url: str) -> bool:
    """
    Returns True if the URL is likely a real property image.
    Returns False if it matches any junk pattern.
    """
    if not url or not url.strip():
        return False

    url = url.strip()

    if len(url) < MIN_URL_LENGTH:
        return False

    if BAD_KEYWORDS.search(url):
        return False

    if STATIC_PATHS.search(url):
        return False

    if FLAGS.search(url):
        return False

    if AGENT_PATHS.search(url):
        return False

    if TINY_IMAGES.search(url):
        return False

    if _is_base64_junk(url):
        return False

    return True


def filter_image_urls(urls: Optional[List[str]]) -> List[str]:
    """
    Filter a list of image URLs, keeping only valid property images.
    
    Usage in scrapers:
        from utils.image_filter import filter_image_urls
        data['image_urls'] = filter_image_urls(raw_urls)
    """
    if not urls:
        return []
    return [url for url in urls if is_valid_property_image(url)]
