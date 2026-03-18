"""
Restore TuCasaRD and Grupal images by re-fetching source pages.
Uses concurrent requests to speed things up.
"""
from dotenv import load_dotenv
load_dotenv()
import json
import re
import requests
import time
import concurrent.futures
from sqlalchemy import text
from core.database import engine

def fetch_images_from_url(prop_id, source_url):
    """Fetch a source page and extract cloudfront/cloudinary image URLs."""
    try:
        resp = requests.get(source_url, timeout=15, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        if resp.status_code != 200:
            return prop_id, []
        
        html = resp.text
        img_matches = re.findall(
            r'(?:src|background-image)[=:]\s*["\']?(https?://[^"\'>\\s]+(?:cloudfront|cloudinary)[^"\'>\\s]*)',
            html, re.I
        )
        return prop_id, list(set(img_matches))[:50]
    except Exception as e:
        return prop_id, []

print("=" * 60)
print("RESTORING IMAGES FOR TUCASARD & GRUPAL")
print("=" * 60)

with engine.connect() as conn:
    # Get all tucasard/grupal properties that need images
    r = conn.execute(text(
        "SELECT id, source_url FROM properties "
        "WHERE source_site IN ('tucasard', 'inmobiliariagrupal') "
        "AND status = 'available' "
        "AND (image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null') "
        "AND source_url IS NOT NULL"
    ))
    props = r.fetchall()
    print(f"Need to restore images for {len(props)} properties")
    
    if not props:
        print("Nothing to restore!")
        exit()
    
    # Process in batches of 10 concurrent requests
    batch_size = 10
    restored = 0
    failed = 0
    
    for batch_start in range(0, len(props), batch_size):
        batch = props[batch_start:batch_start + batch_size]
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=batch_size) as executor:
            futures = {
                executor.submit(fetch_images_from_url, p[0], p[1]): p[0]
                for p in batch
            }
            
            for future in concurrent.futures.as_completed(futures):
                prop_id, images = future.result()
                
                if images:
                    img_json = json.dumps(images)
                    conn.execute(text(
                        "UPDATE properties SET image_urls = :imgs WHERE id = :id"
                    ), {"id": prop_id, "imgs": img_json})
                    restored += 1
                else:
                    failed += 1
        
        conn.commit()
        
        progress = batch_start + len(batch)
        if progress % 50 == 0 or progress == len(props):
            print(f"  Progress: {progress}/{len(props)} (restored: {restored}, failed: {failed})")
        
        time.sleep(0.5)  # Rate limit
    
    print(f"\n✅ Done! Restored: {restored}, Failed: {failed}")
    
    # Now identify agent images by frequency
    print("\nIdentifying agent photos by frequency analysis...")
    r2 = conn.execute(text(
        "SELECT image_urls FROM properties "
        "WHERE source_site IN ('tucasard', 'inmobiliariagrupal') "
        "AND image_urls IS NOT NULL AND image_urls != '[]' "
    ))
    
    from collections import Counter
    url_frequency = Counter()
    total_props = 0
    
    for row in r2:
        try:
            imgs = json.loads(row[0])
            total_props += 1
            for img in imgs:
                url_frequency[img] += 1
        except:
            pass
    
    # Agent photos appear in many listings
    agent_urls = [url for url, count in url_frequency.items() if count >= 3]
    print(f"Found {len(agent_urls)} agent/stock image URLs (appearing in 3+ listings)")
    for url in agent_urls[:5]:
        print(f"  x{url_frequency[url]}: {url[:80]}")
    
    # Remove ONLY the agent URLs from image_urls arrays
    if agent_urls:
        agent_set = set(agent_urls)
        r3 = conn.execute(text(
            "SELECT id, image_urls FROM properties "
            "WHERE source_site IN ('tucasard', 'inmobiliariagrupal') "
            "AND image_urls IS NOT NULL AND image_urls != '[]'"
        ))
        
        cleaned = 0
        for row in r3:
            try:
                imgs = json.loads(row[1])
                clean = [img for img in imgs if img not in agent_set]
                if len(clean) < len(imgs):
                    new_json = json.dumps(clean) if clean else None
                    conn.execute(text(
                        "UPDATE properties SET image_urls = :imgs WHERE id = :id"
                    ), {"id": row[0], "imgs": new_json})
                    cleaned += 1
            except:
                pass
        
        conn.commit()
        print(f"Cleaned agent photos from {cleaned} properties")
    
    print("\nFinal image status:")
    r4 = conn.execute(text(
        "SELECT source_site, "
        "  SUM(CASE WHEN image_urls IS NOT NULL AND image_urls != '[]' THEN 1 ELSE 0 END) as with_imgs, "
        "  SUM(CASE WHEN image_urls IS NULL OR image_urls = '[]' THEN 1 ELSE 0 END) as without "
        "FROM properties WHERE status = 'available' GROUP BY source_site ORDER BY with_imgs DESC"
    ))
    for row in r4:
        print(f"  {row[0]}: {row[1]} with images, {row[2]} without")
