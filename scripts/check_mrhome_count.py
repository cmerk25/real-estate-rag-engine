"""Check MrHome property count"""
from core.database import db_session
from core.models import Property, ListingType

with db_session() as session:
    total = session.query(Property).filter_by(source_site='mrhome').count()
    sales = session.query(Property).filter(
        Property.source_site == 'mrhome',
        Property.listing_type == ListingType.SALE
    ).count()
    rent = session.query(Property).filter(
        Property.source_site == 'mrhome',
        Property.listing_type == ListingType.RENT
    ).count()

    print(f"\n{'='*50}")
    print(f"MrHome Property Count:")
    print(f"{'='*50}")
    print(f"Total:  {total}")
    print(f"Sales:  {sales}")
    print(f"Rent:   {rent}")
    print(f"{'='*50}\n")
