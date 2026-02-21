"""
Data Quality Report
Comprehensive field completeness + AI pipeline verification across all 7 sources.

Usage:
  python run_data_quality_report.py
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, '.')

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from tabulate import tabulate
from core.database import engine


def section_field_completeness(conn):
    """Per-source field completeness as percentage table."""
    print("\n" + "=" * 100)
    print("  SECTION 1: FIELD COMPLETENESS BY SOURCE (%)")
    print("=" * 100)

    result = conn.execute(text("""
        SELECT source_site,
               COUNT(1) as total,
               SUM(CASE WHEN price IS NOT NULL AND price > 0 THEN 1 ELSE 0 END) as price,
               SUM(CASE WHEN image_urls IS NOT NULL AND image_urls != '[]'
                    AND image_urls != 'null' AND LENGTH(image_urls) > 5 THEN 1 ELSE 0 END) as images,
               SUM(CASE WHEN bedrooms IS NOT NULL AND bedrooms > 0 THEN 1 ELSE 0 END) as beds,
               SUM(CASE WHEN bathrooms IS NOT NULL AND bathrooms > 0 THEN 1 ELSE 0 END) as baths,
               SUM(CASE WHEN description IS NOT NULL AND description != '' THEN 1 ELSE 0 END) as descr,
               SUM(CASE WHEN construction_size IS NOT NULL AND construction_size > 0 THEN 1 ELSE 0 END) as con_size,
               SUM(CASE WHEN lot_size IS NOT NULL AND lot_size > 0 THEN 1 ELSE 0 END) as lot,
               SUM(CASE WHEN city IS NOT NULL AND city != '' THEN 1 ELSE 0 END) as city,
               SUM(CASE WHEN sector IS NOT NULL AND sector != '' THEN 1 ELSE 0 END) as sector,
               SUM(CASE WHEN property_type IS NOT NULL THEN 1 ELSE 0 END) as ptype,
               SUM(CASE WHEN listing_type IS NOT NULL THEN 1 ELSE 0 END) as ltype
        FROM properties
        WHERE status = 'available'
        GROUP BY source_site
        ORDER BY total DESC
    """))

    rows = result.fetchall()
    table_data = []
    source_scores = {}

    for r in rows:
        src, total = r[0], r[1]
        fields = {
            'Price': r[2], 'Images': r[3], 'Beds': r[4], 'Baths': r[5],
            'Desc': r[6], 'Size': r[7], 'Lot': r[8], 'City': r[9],
            'Sector': r[10], 'Type': r[11], 'List': r[12]
        }
        pcts = {k: round(v / total * 100, 1) if total > 0 else 0 for k, v in fields.items()}
        avg_pct = sum(pcts.values()) / len(pcts)
        source_scores[src] = avg_pct

        table_data.append([
            src, f"{total:,}",
            f"{pcts['Price']}%", f"{pcts['Images']}%", f"{pcts['Beds']}%",
            f"{pcts['Baths']}%", f"{pcts['Desc']}%", f"{pcts['Size']}%",
            f"{pcts['Lot']}%", f"{pcts['City']}%", f"{pcts['Sector']}%",
            f"{pcts['Type']}%", f"{pcts['List']}%", f"{avg_pct:.0f}%"
        ])

    headers = ['Source', 'Total', 'Price', 'Images', 'Beds', 'Baths',
               'Desc', 'Size', 'Lot', 'City', 'Sector', 'Type', 'List', 'AVG']
    print(tabulate(table_data, headers=headers, tablefmt='grid'))

    # Rank sources
    print("\n  SOURCE RANKING (by avg completeness):")
    for i, (src, score) in enumerate(sorted(source_scores.items(), key=lambda x: -x[1]), 1):
        bar = "#" * int(score / 2)
        print(f"    {i}. {src:<22} {score:.0f}%  {bar}")

    return source_scores


def section_ai_pipeline(conn):
    """AI pipeline verification: Groq validation + Gemini enrichment."""
    print("\n" + "=" * 100)
    print("  SECTION 2: AI PIPELINE STATUS")
    print("=" * 100)

    result = conn.execute(text("""
        SELECT source_site,
               COUNT(1) as total,
               SUM(CASE WHEN data_status = 'raw' THEN 1 ELSE 0 END) as raw,
               SUM(CASE WHEN data_status = 'ready' THEN 1 ELSE 0 END) as ready,
               SUM(CASE WHEN data_status = 'error' THEN 1 ELSE 0 END) as error,
               SUM(CASE WHEN ai_enrichment_json IS NOT NULL THEN 1 ELSE 0 END) as groq_done,
               SUM(CASE WHEN features_extracted IS NOT NULL THEN 1 ELSE 0 END) as gemini_done
        FROM properties
        GROUP BY source_site
        ORDER BY total DESC
    """))

    rows = result.fetchall()
    table_data = []
    totals = {'total': 0, 'raw': 0, 'ready': 0, 'error': 0, 'groq': 0, 'gemini': 0}

    for r in rows:
        src, total, raw, ready, error, groq, gemini = r
        totals['total'] += total
        totals['raw'] += raw
        totals['ready'] += ready
        totals['error'] += error
        totals['groq'] += groq
        totals['gemini'] += gemini

        groq_pct = round(groq / total * 100, 1) if total > 0 else 0
        gemini_pct = round(gemini / total * 100, 1) if total > 0 else 0

        table_data.append([
            src, f"{total:,}", raw, ready, error,
            f"{groq:,} ({groq_pct}%)", f"{gemini:,} ({gemini_pct}%)"
        ])

    # Totals row
    t = totals
    groq_pct = round(t['groq'] / t['total'] * 100, 1) if t['total'] > 0 else 0
    gemini_pct = round(t['gemini'] / t['total'] * 100, 1) if t['total'] > 0 else 0
    table_data.append([
        'TOTAL', f"{t['total']:,}", t['raw'], t['ready'], t['error'],
        f"{t['groq']:,} ({groq_pct}%)", f"{t['gemini']:,} ({gemini_pct}%)"
    ])

    headers = ['Source', 'Total', 'Raw', 'Ready', 'Error', 'Groq Validated', 'Gemini Enriched']
    print(tabulate(table_data, headers=headers, tablefmt='grid'))


def section_missing_data(conn):
    """What fields are missing most across all properties."""
    print("\n" + "=" * 100)
    print("  SECTION 3: MISSING DATA BREAKDOWN")
    print("=" * 100)

    total_r = conn.execute(text("SELECT COUNT(1) FROM properties WHERE status = 'available'"))
    total = total_r.scalar()

    fields = [
        ("Price",             "price IS NULL OR price <= 0"),
        ("Images",            "image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' OR LENGTH(image_urls) <= 5"),
        ("Bedrooms",          "bedrooms IS NULL OR bedrooms <= 0"),
        ("Bathrooms",         "bathrooms IS NULL OR bathrooms <= 0"),
        ("Description",       "description IS NULL OR description = ''"),
        ("Construction Size", "construction_size IS NULL OR construction_size <= 0"),
        ("Lot Size",          "lot_size IS NULL OR lot_size <= 0"),
        ("City",              "city IS NULL OR city = ''"),
        ("Sector",            "sector IS NULL OR sector = ''"),
    ]

    print(f"\n  Total available properties: {total:,}\n")

    for name, condition in fields:
        r = conn.execute(text(
            f"SELECT COUNT(1) FROM properties WHERE status = 'available' AND ({condition})"
        ))
        count = r.scalar()
        pct = count / total * 100 if total > 0 else 0
        bar = "#" * int(pct / 2) + "." * (50 - int(pct / 2))
        status = "OK" if pct < 20 else "WARN" if pct < 50 else "BAD"
        print(f"  [{status:>4}] {name:<20} {count:>6,} missing ({pct:>5.1f}%)  {bar}")


def main():
    print("=" * 100)
    print("  REAL ESTATE DATA QUALITY REPORT")
    print("=" * 100)

    with engine.connect() as conn:
        section_field_completeness(conn)
        section_ai_pipeline(conn)
        section_missing_data(conn)

    print("\n" + "=" * 100)
    print("  REPORT COMPLETE")
    print("=" * 100)


if __name__ == "__main__":
    main()
