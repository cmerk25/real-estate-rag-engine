"""
Full completeness audit of all properties.
Checks: images, price, bedrooms, bathrooms, property_type, listing_type, location, title.
"""
from dotenv import load_dotenv
load_dotenv()
import json
from sqlalchemy import text
from core.database import engine

with engine.connect() as conn:
    print("=" * 70)
    print("PROPERTY COMPLETENESS AUDIT")
    print("=" * 70)
    
    # Overall counts
    r = conn.execute(text("SELECT COUNT(1) FROM properties WHERE status = 'available'"))
    total = r.scalar()
    print(f"\nTotal available properties: {total}")
    
    # Completeness by source
    print(f"\n{'Source':<22} {'Total':>6} {'Images':>7} {'Price':>6} {'Beds':>5} {'Baths':>6} {'Type':>5} {'List':>5} {'City':>5} {'Sector':>7} {'COMPLETE':>9}")
    print("-" * 95)
    
    sources = conn.execute(text(
        "SELECT source_site, COUNT(1) as total, "
        "  SUM(CASE WHEN image_urls IS NOT NULL AND image_urls != '[]' AND image_urls != 'null' AND LENGTH(image_urls) > 5 THEN 1 ELSE 0 END) as has_imgs, "
        "  SUM(CASE WHEN price IS NOT NULL AND price > 0 THEN 1 ELSE 0 END) as has_price, "
        "  SUM(CASE WHEN bedrooms IS NOT NULL AND bedrooms > 0 THEN 1 ELSE 0 END) as has_beds, "
        "  SUM(CASE WHEN bathrooms IS NOT NULL AND bathrooms > 0 THEN 1 ELSE 0 END) as has_baths, "
        "  SUM(CASE WHEN property_type IS NOT NULL THEN 1 ELSE 0 END) as has_ptype, "
        "  SUM(CASE WHEN listing_type IS NOT NULL THEN 1 ELSE 0 END) as has_ltype, "
        "  SUM(CASE WHEN city IS NOT NULL AND city != '' THEN 1 ELSE 0 END) as has_city, "
        "  SUM(CASE WHEN sector IS NOT NULL AND sector != '' THEN 1 ELSE 0 END) as has_sector "
        "FROM properties WHERE status = 'available' "
        "GROUP BY source_site ORDER BY total DESC"
    ))
    
    grand_total = 0
    grand_complete = 0
    
    for s in sources:
        src, tot, imgs, price, beds, baths, ptype, ltype, city, sector = s
        # "Complete" = has images + price + beds + baths + location
        complete_q = conn.execute(text(
            "SELECT COUNT(1) FROM properties WHERE status = 'available' "
            "AND source_site = :src "
            "AND image_urls IS NOT NULL AND image_urls != '[]' AND image_urls != 'null' AND LENGTH(image_urls) > 5 "
            "AND price IS NOT NULL AND price > 0 "
            "AND bedrooms IS NOT NULL AND bedrooms > 0 "
            "AND bathrooms IS NOT NULL AND bathrooms > 0 "
            "AND (city IS NOT NULL AND city != '' OR sector IS NOT NULL AND sector != '')"
        ), {"src": src})
        complete = complete_q.scalar()
        grand_total += tot
        grand_complete += complete
        
        print(f"{src:<22} {tot:>6} {imgs:>7} {price:>6} {beds:>5} {baths:>6} {ptype:>5} {ltype:>5} {city:>5} {sector:>7} {complete:>9}")
    
    print("-" * 95)
    
    # Need repair = total - complete
    need_repair = grand_total - grand_complete
    print(f"\n{'COMPLETE':>22}: {grand_complete:>6} ({grand_complete/grand_total*100:.1f}%)")
    print(f"{'NEED REPAIR':>22}: {need_repair:>6} ({need_repair/grand_total*100:.1f}%)")
    
    # Break down what's missing
    print(f"\n\nMISSING DATA BREAKDOWN:")
    print("-" * 50)
    
    fields = [
        ("Images", "image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5"),
        ("Price", "price IS NULL OR price <= 0"),
        ("Bedrooms", "bedrooms IS NULL OR bedrooms <= 0"),
        ("Bathrooms", "bathrooms IS NULL OR bathrooms <= 0"),
        ("City", "city IS NULL OR city = ''"),
        ("Sector", "sector IS NULL OR sector = ''"),
        ("Title", "title IS NULL OR title = ''"),
        ("Source URL", "source_url IS NULL OR source_url = ''"),
    ]
    
    for name, condition in fields:
        r = conn.execute(text(
            f"SELECT COUNT(1) FROM properties WHERE status = 'available' AND ({condition})"
        ))
        count = r.scalar()
        pct = count / grand_total * 100
        bar = "#" * int(pct / 2) + "." * (50 - int(pct / 2))
        print(f"  {name:<15} {count:>6} ({pct:>5.1f}%) {bar}")
    
    # Properties without source_url (can't repair these)
    r = conn.execute(text(
        "SELECT COUNT(1) FROM properties WHERE status = 'available' "
        "AND (source_url IS NULL OR source_url = '')"
    ))
    no_url = r.scalar()
    print(f"\n[!] Properties WITHOUT source_url (cannot repair): {no_url}")
    
    # Repairable = need repair AND have source_url
    r = conn.execute(text(
        "SELECT source_site, COUNT(1) FROM properties WHERE status = 'available' "
        "AND source_url IS NOT NULL AND source_url != '' "
        "AND ("
        "  image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5 "
        "  OR price IS NULL OR price <= 0 "
        "  OR bedrooms IS NULL OR bedrooms <= 0 "
        "  OR bathrooms IS NULL OR bathrooms <= 0 "
        "  OR (city IS NULL OR city = '') AND (sector IS NULL OR sector = '')"
        ") "
        "GROUP BY source_site ORDER BY COUNT(1) DESC"
    ))
    print(f"\nREPAIRABLE BY SOURCE (have source_url, missing data):")
    repairable_total = 0
    for row in r:
        print(f"  {row[0]:<22} {row[1]:>6}")
        repairable_total += row[1]
    print(f"  {'TOTAL':<22} {repairable_total:>6}")
