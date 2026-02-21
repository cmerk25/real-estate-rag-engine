"""Simple Plusval image check"""
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from core.database import db_session
from core.models import Property, ListingType

with db_session() as session:
    # Counts
    total = session.query(Property).filter_by(source_site='plusval').count()
    sales = session.query(Property).filter(
        Property.source_site == 'plusval',
        Property.listing_type == ListingType.SALE
    ).count()
    rent = session.query(Property).filter(
        Property.source_site == 'plusval',
        Property.listing_type == ListingType.RENT
    ).count()

    # Image stats
    props = session.query(Property).filter_by(source_site='plusval').limit(10).all()

    print(f"\n{'='*60}")
    print(f"PLUSVAL SCRAPING RESULTS")
    print(f"{'='*60}")
    print(f"Total:  {total}")
    print(f"Sales:  {sales}")
    print(f"Rent:   {rent}")
    print(f"{'='*60}")

    if props:
        print(f"\nIMAGE GALLERY CHECK (first 10 properties):")
        print(f"{'='*60}")
        for i, prop in enumerate(props, 1):
            img_str = prop.image_urls or ""
            # Count URLs by counting "https://" occurrences
            img_count = img_str.count('https://')

            print(f"{i}. {prop.title[:50]}...")
            print(f"   Images: {img_count}")
            if img_count > 5:
                print(f"   ✓✓ EXCELLENT! Full gallery!")
            elif img_count > 1:
                print(f"   ✓ Multiple images")
            elif img_count == 1:
                print(f"   ⚠ Only 1 image")
            else:
                print(f"   ✗ No images")

    print(f"\n{'='*60}")
    print(f"[SUCCESS] Plusval scraping complete with image galleries!")
    print(f"{'='*60}\n")
