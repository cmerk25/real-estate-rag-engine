"""Check RemaxRD property count"""
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from core.database import db_session
from core.models import Property, ListingType

with db_session() as session:
    total = session.query(Property).filter_by(source_site='remax').count()
    sales = session.query(Property).filter(
        Property.source_site == 'remax',
        Property.listing_type == ListingType.SALE
    ).count()
    rent = session.query(Property).filter(
        Property.source_site == 'remax',
        Property.listing_type == ListingType.RENT
    ).count()

    print(f"\n{'='*50}")
    print(f"RemaxRD Property Count:")
    print(f"{'='*50}")
    print(f"Total:  {total}")
    print(f"Sales:  {sales}")
    print(f"Rent:   {rent}")
    print(f"{'='*50}\n")
