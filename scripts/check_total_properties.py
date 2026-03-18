"""Quick script to count total available properties."""
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import create_engine, text
from core.database import DATABASE_URL

engine = create_engine(DATABASE_URL)
conn = engine.connect()

# Total available properties
total = conn.execute(text("SELECT COUNT(*) FROM properties WHERE status = 'available' AND source_url IS NOT NULL AND source_url != ''")).scalar()

print(f"Total available properties with source URLs: {total:,}")

# By source
by_source = conn.execute(text("""
    SELECT source_site, COUNT(*) as count
    FROM properties
    WHERE status = 'available' AND source_url IS NOT NULL AND source_url != ''
    GROUP BY source_site
    ORDER BY count DESC
"""))

print("\nBreakdown by source:")
for row in by_source:
    print(f"  {row[0]:<25} {row[1]:>6,}")

conn.close()
