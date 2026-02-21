"""Check Plusval scraping results"""
from core.database import db_session
from core.models import Property, ListingType
import json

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
            try:
                imgs = json.loads(prop.image_urls) if prop.image_urls else []
            except:
                # Fallback if not valid JSON
                imgs = eval(prop.image_urls) if prop.image_urls else []

            print(f"{i}. {prop.title[:40]}...")
            print(f"   Images: {len(imgs)}")
            if len(imgs) > 1:
                print(f"   ✓ Multiple images! ({len(imgs)} total)")
            elif len(imgs) == 1:
                print(f"   ⚠ Only 1 image")
            else:
                print(f"   ✗ No images")

    print(f"\n{'='*60}")
