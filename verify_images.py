from core.database import db_session
from core.models import Property
import json

with db_session() as s:
    props = s.query(Property).filter(Property.image_urls.isnot(None)).all()
    total_urls = 0
    empty_props = 0
    for p in props:
        try:
            urls = json.loads(p.image_urls)
            total_urls += len(urls)
            if len(urls) == 0:
                empty_props += 1
        except:
            pass
    
    no_images = s.query(Property).filter(Property.image_urls.is_(None)).count()
    
    print(f"Properties with image_urls: {len(props)}")
    print(f"Properties with NULL image_urls: {no_images}")
    print(f"Properties with empty arrays: {empty_props}")
    print(f"Total URLs remaining: {total_urls}")
    print(f"Avg URLs per property: {total_urls/max(len(props),1):.1f}")
    
    # Spot check for remaining bad URLs
    bad_count = 0
    for p in props:
        try:
            urls = json.loads(p.image_urls)
            for u in urls:
                ul = u.lower()
                if any(x in ul for x in ['whatsapp', '.svg', 'logo', 'icon', 'avatar', 'placeholder']):
                    bad_count += 1
        except:
            pass
    print(f"Remaining potentially bad URLs: {bad_count}")
