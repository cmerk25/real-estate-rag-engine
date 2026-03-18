"""Check all source sites in database"""
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from core.database import db_session
from core.models import Property
from sqlalchemy import func

with db_session() as session:
    # Group by source_site and count
    sources = session.query(
        Property.source_site,
        func.count(Property.id).label('count')
    ).group_by(Property.source_site).all()

    print(f"\n{'='*60}")
    print(f"ALL SOURCES IN DATABASE:")
    print(f"{'='*60}")
    total = 0
    for source, count in sources:
        print(f"{source:15} {count:>6,} properties")
        total += count
    print(f"{'='*60}")
    print(f"{'TOTAL':15} {total:>6,} properties")
    print(f"{'='*60}\n")
