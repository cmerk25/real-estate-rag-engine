"""
Remove duplicate properties from database
Keeps the most recently scraped version of each property
"""
import sys
import psycopg2
from dotenv import load_dotenv
import os

sys.stdout.reconfigure(encoding='utf-8')

load_dotenv()

conn = psycopg2.connect(
    dbname='real_estate_db',
    user=os.getenv('DB_USER', 'postgres'),
    password=os.getenv('DB_PASSWORD'),
    host=os.getenv('DB_HOST', 'localhost'),
    port=os.getenv('DB_PORT', '5432')
)

cursor = conn.cursor()

print("="*80)
print("REMOVING DUPLICATE PROPERTIES")
print("="*80)

# Find duplicates based on title, price, city, and source_site
# Keep the most recent one
cursor.execute("""
    WITH duplicates AS (
        SELECT
            id,
            title,
            price,
            city,
            source_site,
            scraped_at,
            ROW_NUMBER() OVER (
                PARTITION BY title, price, city, source_site
                ORDER BY scraped_at DESC
            ) as rn
        FROM properties
        WHERE status = 'available'
    )
    SELECT COUNT(*)
    FROM duplicates
    WHERE rn > 1
""")

duplicate_count = cursor.fetchone()[0]
print(f"\nFound {duplicate_count:,} duplicate properties")

if duplicate_count > 0:
    response = input(f"\nDo you want to remove these {duplicate_count:,} duplicates? (yes/no): ")

    if response.lower() in ['yes', 'y']:
        # Mark duplicates as removed
        cursor.execute("""
            WITH duplicates AS (
                SELECT
                    id,
                    title,
                    price,
                    city,
                    source_site,
                    scraped_at,
                    ROW_NUMBER() OVER (
                        PARTITION BY title, price, city, source_site
                        ORDER BY scraped_at DESC
                    ) as rn
                FROM properties
                WHERE status = 'available'
            )
            UPDATE properties
            SET status = 'removed', removed_at = NOW()
            WHERE id IN (
                SELECT id FROM duplicates WHERE rn > 1
            )
        """)

        conn.commit()
        print(f"\n✓ Removed {duplicate_count:,} duplicate properties")

        # Show stats
        cursor.execute("""
            SELECT source_site, COUNT(*) as count
            FROM properties
            WHERE status = 'available'
            GROUP BY source_site
            ORDER BY count DESC
        """)

        print("\nUpdated property counts:")
        total = 0
        for row in cursor.fetchall():
            print(f"  {row[0]}: {row[1]:,} properties")
            total += row[1]
        print(f"  TOTAL: {total:,} properties")

    else:
        print("Cancelled - no changes made")
else:
    print("No duplicates found!")

cursor.close()
conn.close()

print("\n" + "="*80)
