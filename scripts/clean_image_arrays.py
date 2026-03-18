"""
Deep clean image_urls arrays in the database.
Remove agent photos, logos, and junk URLs from the JSON arrays.
"""
from dotenv import load_dotenv
load_dotenv()
import json
import re
from sqlalchemy import text
from core.database import engine

# Patterns that indicate junk images
JUNK_PATTERNS = [
    re.compile(r'/static/user-', re.IGNORECASE),          # TuCasaRD agent photos
    re.compile(r'd1ccnvrsih0cpb\.cloudfront\.net', re.IGNORECASE),  # Grupal CDN
    re.compile(r'inmobiliariagrupal', re.IGNORECASE),       # Grupal brand
    re.compile(r'logo|brand|favicon|icon', re.IGNORECASE),
    re.compile(r'agent|avatar|asesor|broker|staff', re.IGNORECASE),
    re.compile(r'remax-balloon|balloon.*remax', re.IGNORECASE),
    re.compile(r'/flags?/', re.IGNORECASE),
    re.compile(r'placeholder|no[_-]?image|coming[_-]?soon', re.IGNORECASE),
    re.compile(r'\.svg$', re.IGNORECASE),
    re.compile(r'^data:', re.IGNORECASE),
    re.compile(r'1x1|pixel|spacer|blank', re.IGNORECASE),
    re.compile(r'/thumb[s_]?/', re.IGNORECASE),
]

def is_junk(url):
    if not url or len(url.strip()) < 30:
        return True
    for pattern in JUNK_PATTERNS:
        if pattern.search(url):
            return True
    return False

print("=" * 60)
print("DEEP CLEANING image_urls ARRAYS")
print("=" * 60)

with engine.connect() as conn:
    # Get all properties with image_urls
    r = conn.execute(text(
        "SELECT id, image_urls FROM properties "
        "WHERE image_urls IS NOT NULL AND status = 'available'"
    ))
    rows = r.fetchall()
    print(f"Processing {len(rows)} properties...")
    
    cleaned = 0
    total_removed = 0
    
    for row in rows:
        prop_id = row[0]
        try:
            imgs = json.loads(row[1])
            if not isinstance(imgs, list):
                continue
            
            original_count = len(imgs)
            clean_imgs = [url for url in imgs if not is_junk(url)]
            removed = original_count - len(clean_imgs)
            
            if removed > 0:
                # Update the database
                new_json = json.dumps(clean_imgs) if clean_imgs else None
                conn.execute(text(
                    "UPDATE properties SET image_urls = :imgs WHERE id = :id"
                ), {"id": prop_id, "imgs": new_json})
                cleaned += 1
                total_removed += removed
                
        except (json.JSONDecodeError, Exception):
            continue
    
    conn.commit()
    
    print(f"\nCleaned: {cleaned} properties")
    print(f"Removed: {total_removed} junk URLs from image_urls arrays")
    
    # Also clean remaining main_image_url that match
    r2 = conn.execute(text(
        "UPDATE properties SET main_image_url = NULL "
        "WHERE main_image_url LIKE '%/static/user-%' "
        "OR main_image_url LIKE '%d1ccnvrsih0cpb%'"
    ))
    conn.commit()
    print(f"Additional main_image_url cleaned: {r2.rowcount}")
