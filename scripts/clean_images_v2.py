"""
Image URL Cleaner v2 - Aggressive second pass.
Catches: cloudfront static paths, flag images, agent photos in tucasard,
base64-encoded junk URLs, and suspiciously small images.
"""
import json
import re
import logging
from core.database import db_session
from core.models import Property

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)

# Cloudfront static paths (grupal site chrome, flags, company logos)
GRUPAL_STATIC = re.compile(r'cloudfront\.net/static/(properties|companies|agents)', re.IGNORECASE)

# Flag images (country flags used in grupal)
FLAGS = re.compile(r'/(en|es|fr|de|it|pt|ru|zh|ar|ja|ko)\.(png|jpg|jpeg|gif|webp)$', re.IGNORECASE)

# TuCasaRD agent/user photos
TUCASA_AGENT = re.compile(r'tucasard\.com.*/(?:users?|agents?|brokers?|fotos?_agente|perfil)/', re.IGNORECASE)

# Generic agent/user patterns missed in v1
AGENT_PATTERNS = re.compile(r"""
    /users?/\d+/           |   # user profile paths
    /agents?/\d+/          |   # agent profile paths  
    /broker/               |   # broker photos
    /foto.?agente          |   # Spanish agent photo path
    /companies/            |   # Company logos
    /company-logo          |   # Company logo
    /office[_-]?logo       |   # Office logos
    /team/                 |   # Team photos
    /staff/                    # Staff photos
""", re.IGNORECASE | re.VERBOSE)

# Suspiciously small dimension indicators in URL
TINY_IMAGES = re.compile(r'[/_-](1x1|2x2|10x10|16x16|32x32|48x48|50x50|64x64|72x72|96x96)\b', re.IGNORECASE)

# Base64-heavy URLs that are usually encoded garbage (>200 chars of base64)
def is_base64_junk(url: str) -> bool:
    # If URL path segment has >150 chars of continuous base64-like chars, it's suspicious
    # but only if it doesn't look like a real image CDN path
    parts = url.split('/')
    for part in parts:
        if len(part) > 200 and re.match(r'^[A-Za-z0-9+/=_-]+$', part):
            return True
    return False


def clean_v2():
    with db_session() as session:
        props = session.query(Property).filter(Property.image_urls.isnot(None)).all()
        logger.info(f"Scanning {len(props)} properties...")

        stats = {"modified": 0, "removed": 0, "reasons": {}}

        for prop in props:
            try:
                urls = json.loads(prop.image_urls) if isinstance(prop.image_urls, str) else prop.image_urls
            except:
                continue
            if not urls or not isinstance(urls, list):
                continue

            clean = []
            changed = False
            for u in urls:
                reason = None
                if GRUPAL_STATIC.search(u):
                    reason = "grupal_static"
                elif FLAGS.search(u):
                    reason = "flag_image"
                elif TUCASA_AGENT.search(u):
                    reason = "tucasa_agent"
                elif AGENT_PATTERNS.search(u):
                    reason = "agent_path"
                elif TINY_IMAGES.search(u):
                    reason = "tiny_image"
                elif is_base64_junk(u):
                    reason = "base64_junk"

                if reason:
                    stats["removed"] += 1
                    stats["reasons"][reason] = stats["reasons"].get(reason, 0) + 1
                    changed = True
                else:
                    clean.append(u)

            if changed:
                stats["modified"] += 1
                prop.image_urls = json.dumps(clean) if clean else None
                # Fix main_image_url if bad
                if prop.main_image_url:
                    if (GRUPAL_STATIC.search(prop.main_image_url) or 
                        FLAGS.search(prop.main_image_url) or
                        TUCASA_AGENT.search(prop.main_image_url) or
                        AGENT_PATTERNS.search(prop.main_image_url)):
                        prop.main_image_url = clean[0] if clean else None

        # Also mark dead-title properties as unavailable
        dead = session.query(Property).filter(
            Property.title.ilike('%no existe%') | 
            Property.title.ilike('%no está disponible%') |
            Property.title.ilike('%no disponible%') |
            Property.title.ilike('%página no encontrada%') |
            Property.title.ilike('%error 404%')
        ).all()
        for p in dead:
            p.status = 'removed'
        
        session.commit()
        
        logger.info(f"Properties modified: {stats['modified']}")
        logger.info(f"URLs removed: {stats['removed']}")
        logger.info(f"Dead listings marked removed: {len(dead)}")
        for reason, count in sorted(stats["reasons"].items(), key=lambda x: -x[1]):
            logger.info(f"  {reason}: {count}")


if __name__ == "__main__":
    clean_v2()
