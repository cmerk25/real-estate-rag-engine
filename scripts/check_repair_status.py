"""
Check current repair progress and statistics.
Shows how many properties have been repaired and what's remaining.
"""
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from core.database import engine
from datetime import datetime

print("=" * 70)
print("SMART REPAIR STATUS")
print("=" * 70)
print()

with engine.connect() as conn:
    # Overall counts
    total_q = conn.execute(text("SELECT COUNT(1) FROM properties WHERE status = 'available'"))
    total = total_q.scalar()

    # Complete properties (have all critical fields)
    complete_q = conn.execute(text(
        "SELECT COUNT(1) FROM properties WHERE status = 'available' "
        "AND image_urls IS NOT NULL AND image_urls != '[]' AND image_urls != 'null' AND LENGTH(image_urls) > 5 "
        "AND price IS NOT NULL AND price > 0 "
        "AND bedrooms IS NOT NULL AND bedrooms > 0 "
        "AND bathrooms IS NOT NULL AND bathrooms > 0 "
        "AND (city IS NOT NULL AND city != '' OR sector IS NOT NULL AND sector != '')"
    ))
    complete = complete_q.scalar()

    incomplete = total - complete
    complete_pct = (complete / total * 100) if total > 0 else 0
    incomplete_pct = (incomplete / total * 100) if total > 0 else 0

    print(f"Total Properties:     {total:>6}")
    print(f"Complete:             {complete:>6} ({complete_pct:>5.1f}%)")
    print(f"Still Need Repair:    {incomplete:>6} ({incomplete_pct:>5.1f}%)")
    print()

    # Progress bar
    bar_width = 50
    complete_bars = int((complete / total) * bar_width) if total > 0 else 0
    incomplete_bars = bar_width - complete_bars
    progress_bar = "#" * complete_bars + "." * incomplete_bars
    print(f"Progress: [{progress_bar}] {complete_pct:.1f}%")
    print()

    # Breakdown by what's missing
    print("MISSING DATA BREAKDOWN:")
    print("-" * 50)

    fields = [
        ("Images", "image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5"),
        ("Price", "price IS NULL OR price <= 0"),
        ("Bedrooms", "bedrooms IS NULL OR bedrooms <= 0"),
        ("Bathrooms", "bathrooms IS NULL OR bathrooms <= 0"),
        ("City", "city IS NULL OR city = ''"),
        ("Sector", "sector IS NULL OR sector = ''"),
    ]

    for name, condition in fields:
        r = conn.execute(text(
            f"SELECT COUNT(1) FROM properties WHERE status = 'available' AND ({condition})"
        ))
        count = r.scalar()
        pct = (count / total * 100) if total > 0 else 0
        bar = "#" * int(pct / 2) + "." * (50 - int(pct / 2))
        print(f"  {name:<15} {count:>6} ({pct:>5.1f}%) {bar}")

    print()

    # Incomplete by source
    print("INCOMPLETE BY SOURCE:")
    print("-" * 50)

    source_q = conn.execute(text(
        "SELECT source_site, COUNT(1) FROM properties WHERE status = 'available' "
        "AND ("
        "  image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5 "
        "  OR price IS NULL OR price <= 0 "
        "  OR bedrooms IS NULL OR bedrooms <= 0 "
        "  OR bathrooms IS NULL OR bathrooms <= 0 "
        "  OR (city IS NULL OR city = '') AND (sector IS NULL OR sector = '')"
        ") "
        "GROUP BY source_site ORDER BY COUNT(1) DESC"
    ))

    for row in source_q:
        src, count = row
        pct = (count / incomplete * 100) if incomplete > 0 else 0
        print(f"  {src:<22} {count:>6} ({pct:>5.1f}%)")

    print()
    print("Run 'python audit_completeness.py' for detailed breakdown")
    print("=" * 70)
