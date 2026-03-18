#!/usr/bin/env python3
"""Check why properties aren't being enriched"""

from sqlalchemy import create_engine, text
from core.database import DATABASE_URL

engine = create_engine(DATABASE_URL)

with engine.connect() as conn:
    print("=" * 60)
    print("UNENRICHED PROPERTIES ANALYSIS")
    print("=" * 60)

    # Total unenriched
    total_unenriched = conn.execute(text(
        "SELECT COUNT(*) FROM properties WHERE features_extracted IS NULL"
    )).scalar()
    print(f"\nTotal unenriched: {total_unenriched:,}")

    # With no description
    no_desc = conn.execute(text("""
        SELECT COUNT(*) FROM properties
        WHERE features_extracted IS NULL
        AND (description IS NULL OR description = '')
    """)).scalar()

    print(f"  - With NO description: {no_desc:,}")
    print(f"  - With description: {total_unenriched - no_desc:,}")

    # By source
    print("\n" + "=" * 60)
    print("UNENRICHED BY SOURCE")
    print("=" * 60)
    result = conn.execute(text("""
        SELECT source_site, COUNT(*) as count
        FROM properties
        WHERE features_extracted IS NULL
        GROUP BY source_site
        ORDER BY count DESC
    """))

    for row in result:
        print(f"  {row[0]:20s} {row[1]:,}")

    # Sample properties without descriptions
    print("\n" + "=" * 60)
    print("SAMPLE PROPERTIES WITHOUT DESCRIPTIONS")
    print("=" * 60)
    result = conn.execute(text("""
        SELECT id, title, source_site, description
        FROM properties
        WHERE features_extracted IS NULL
        AND (description IS NULL OR description = '')
        LIMIT 10
    """))

    for row in result:
        title = row[1][:50] if row[1] else "N/A"
        desc_status = "NULL" if row[3] is None else f"EMPTY (len={len(row[3])})"
        print(f"  ID {row[0]:6d}: {title:50s} [{row[2]:15s}] desc={desc_status}")
