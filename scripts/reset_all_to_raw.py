"""
Reset all properties to data_status='raw' for complete AI validation rescan.
This will trigger the AI Janitor to reprocess ALL properties.
"""
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

# Database connection
DB_URL = os.getenv('DATABASE_URL', 'postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db')
engine = create_engine(DB_URL)

def check_current_status():
    """Check current distribution of data_status"""
    print("\n[STATUS] Current data_status distribution:")
    print("-" * 50)

    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT
                data_status,
                COUNT(*) as count,
                ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) as percentage
            FROM properties
            GROUP BY data_status
            ORDER BY count DESC
        """))

        total = 0
        for row in result:
            status = row[0] or 'NULL'
            count = row[1]
            pct = row[2]
            total += count
            print(f"  {status:15} {count:6} ({pct:5.1f}%)")

        print("-" * 50)
        print(f"  {'TOTAL':15} {total:6}")

    return total

def check_data_quality():
    """Check how many properties are missing critical fields"""
    print("\n[QUALITY] Properties missing critical fields:")
    print("-" * 50)

    with engine.connect() as conn:
        # Missing bedrooms
        result = conn.execute(text("""
            SELECT COUNT(*) FROM properties
            WHERE status = 'available' AND (bedrooms IS NULL OR bedrooms = 0)
        """))
        missing_beds = result.scalar()

        # Missing bathrooms
        result = conn.execute(text("""
            SELECT COUNT(*) FROM properties
            WHERE status = 'available' AND (bathrooms IS NULL OR bathrooms = 0)
        """))
        missing_baths = result.scalar()

        # Missing construction_size
        result = conn.execute(text("""
            SELECT COUNT(*) FROM properties
            WHERE status = 'available' AND construction_size IS NULL
        """))
        missing_size = result.scalar()

        # Missing property_type
        result = conn.execute(text("""
            SELECT COUNT(*) FROM properties
            WHERE status = 'available' AND property_type IS NULL
        """))
        missing_type = result.scalar()

        # Missing listing_type
        result = conn.execute(text("""
            SELECT COUNT(*) FROM properties
            WHERE status = 'available' AND listing_type IS NULL
        """))
        missing_listing = result.scalar()

        print(f"  Missing bedrooms:        {missing_beds}")
        print(f"  Missing bathrooms:       {missing_baths}")
        print(f"  Missing size (m²):       {missing_size}")
        print(f"  Missing property_type:   {missing_type}")
        print(f"  Missing listing_type:    {missing_listing}")

def reset_all_to_raw():
    """Reset all available properties to data_status='raw'"""
    print("\n[WARNING] Resetting ALL properties to data_status='raw'...")

    with engine.connect() as conn:
        result = conn.execute(text("""
            UPDATE properties
            SET
                data_status = 'raw',
                cleaning_error = NULL,
                last_cleaned_at = NULL
            WHERE status = 'available'
        """))
        conn.commit()

        updated = result.rowcount
        print(f"[SUCCESS] Reset {updated} properties to 'raw' status")
        print(f"          Ready for AI Janitor processing!")

    return updated

def main():
    print("\n" + "="*60)
    print("  AI JANITOR - FULL RESCAN PREPARATION")
    print("="*60)

    # Check current status
    total = check_current_status()

    # Check data quality issues
    check_data_quality()

    # Confirm reset
    print("\n" + "="*60)
    print(f"[WARNING] This will mark ALL {total} properties as 'raw'")
    print("          The AI Janitor will then reprocess everything.")
    print("="*60)

    response = input("\nProceed with reset? (yes/no): ").strip().lower()

    if response == 'yes':
        updated = reset_all_to_raw()

        print("\n" + "="*60)
        print("[SUCCESS] RESET COMPLETE!")
        print("="*60)
        print("\nNext steps:")
        print("  1. Run: python run_janitor.py")
        print("  2. Free tier: ~840 props/hour (~5 hours for all)")
        print("  3. Monitor progress with: python check_janitor_status.py")
        print("\n")
    else:
        print("\n[CANCELLED] Reset cancelled. No changes made.")

if __name__ == "__main__":
    main()
