"""Check if Plusval properties have images"""
from core.database import db_session
from core.models import Property
import json

with db_session() as session:
    # Get a few recent Plusval properties
    props = session.query(Property).filter_by(source_site='plusval').limit(10).all()

    if not props:
        print("No Plusval properties in database yet")
    else:
        print(f"Found {len(props)} Plusval properties\n")
        for i, prop in enumerate(props, 1):
            imgs = json.loads(prop.image_urls) if prop.image_urls else []
            print(f"{i}. {prop.title[:50]}...")
            print(f"   Source URL: {prop.source_url}")
            print(f"   Images: {len(imgs)}")
            if imgs:
                print(f"   First image: {imgs[0][:80]}...")
            print()
