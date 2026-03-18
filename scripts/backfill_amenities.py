#!/usr/bin/env python3
"""
Backfill amenities for all existing properties.

Reads description from every property in the DB and applies
extract_amenities_from_text() to populate the amenities TEXT column.

No scraping needed — pure DB read/write, very fast.
Run alongside the live scrapers:
    python backfill_amenities.py
"""

import json
import sys
from datetime import datetime

import psycopg2

# Import the extractor (no ORM needed for raw psycopg2 speed)
from scrapers.amenity_extractor import extract_amenities_from_text

# ── DB connection ────────────────────────────────────────────────────────────
DB = dict(host='127.0.0.1', port=5432, dbname='real_estate_db',
          user='scraper_user', password='12345')

BATCH_SIZE = 500   # rows per UPDATE batch


def run():
    start = datetime.now()
    print("=" * 60)
    print(f"  AMENITY BACKFILL  —  {start.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    conn = psycopg2.connect(**DB)
    conn.autocommit = False
    cur = conn.cursor()

    # Count scope
    cur.execute("""
        SELECT COUNT(*)
        FROM properties
        WHERE description IS NOT NULL
          AND LENGTH(description) > 20
    """)
    total = cur.fetchone()[0]
    print(f"  Properties with description: {total:,}")

    cur.execute("""
        SELECT COUNT(*)
        FROM properties
        WHERE amenities IS NOT NULL
          AND amenities != '[]'
    """)
    already_done = cur.fetchone()[0]
    print(f"  Already have amenities:      {already_done:,}")
    print(f"  To process:                  {total - already_done:,}")
    print()

    # Fetch all (id, description, existing_amenities)
    cur.execute("""
        SELECT id, description, amenities
        FROM properties
        WHERE description IS NOT NULL
          AND LENGTH(description) > 20
        ORDER BY id
    """)
    rows = cur.fetchall()

    updated = 0
    skipped = 0
    batch = []

    for prop_id, description, existing_amenities in rows:
        # Parse any existing DB amenities (could be DOM-scraped from grupal)
        existing = []
        if existing_amenities:
            try:
                existing = json.loads(existing_amenities)
                if not isinstance(existing, list):
                    existing = []
            except Exception:
                existing = []

        # Extract from description
        from_text = extract_amenities_from_text(description or '')

        # Merge: existing first (DOM-scraped are authoritative), then text
        seen = set()
        merged = []
        for item in existing + from_text:
            key = item.strip().lower()
            if key and key not in seen:
                seen.add(key)
                merged.append(item.strip())

        if not merged:
            skipped += 1
            continue

        new_json = json.dumps(merged, ensure_ascii=False)

        # Skip if unchanged
        if new_json == existing_amenities:
            skipped += 1
            continue

        batch.append((new_json, prop_id))

        if len(batch) >= BATCH_SIZE:
            _flush(cur, conn, batch)
            updated += len(batch)
            print(f"  [{datetime.now().strftime('%H:%M:%S')}] "
                  f"Updated {updated:,} / {total:,}  "
                  f"({updated / total * 100:.1f}%)")
            batch = []

    # Flush remainder
    if batch:
        _flush(cur, conn, batch)
        updated += len(batch)

    cur.close()
    conn.close()

    elapsed = (datetime.now() - start).total_seconds()
    print()
    print("=" * 60)
    print(f"  DONE in {elapsed:.1f}s")
    print(f"  Updated: {updated:,}  |  No amenities found: {skipped:,}")
    print("=" * 60)


def _flush(cur, conn, batch):
    """Batch-update amenities for a list of (json, id) tuples."""
    args = ",".join(
        cur.mogrify("(%s::text, %s::int)", row).decode()
        for row in batch
    )
    cur.execute(f"""
        UPDATE properties AS p
        SET amenities = v.amenities
        FROM (VALUES {args}) AS v(amenities, id)
        WHERE p.id = v.id
    """)
    conn.commit()


if __name__ == "__main__":
    run()
