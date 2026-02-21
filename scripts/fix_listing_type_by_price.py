"""
Fix listing_type mislabeling based on price ranges.

Logic:
- Properties labeled SALE with price < $5,000 are likely monthly rentals -> RENT
- Properties labeled RENT with price > $50,000 are likely sales -> SALE

Usage:
    python scripts/fix_listing_type_by_price.py          # Dry run
    python scripts/fix_listing_type_by_price.py --apply  # Apply fixes
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.database import engine


# Price thresholds (conservative to avoid false positives)
RENTAL_MIN_PRICE = 100       # Exclude $0-99 which are likely data errors
RENTAL_MAX_PRICE = 5000      # Monthly rent is typically $100-$5,000
SALE_MIN_PRICE = 50000       # Sales are typically $50,000+
SALE_MAX_PRICE = 50000000    # Exclude extreme outliers (>$50M likely errors)


def main():
    parser = argparse.ArgumentParser(description="Fix listing_type by price ranges")
    parser.add_argument("--apply", action="store_true", help="Apply fixes (default is dry run)")
    parser.add_argument("--show-examples", action="store_true", help="Show example properties")
    args = parser.parse_args()

    dry_run = not args.apply

    print("=" * 60)
    print("Listing Type Fix - By Price Range")
    print("=" * 60)
    print(f"Mode: {'DRY RUN (no changes)' if dry_run else 'APPLYING FIXES'}")
    print(f"\nThresholds:")
    print(f"  SALE with price ${RENTAL_MIN_PRICE:,}-${RENTAL_MAX_PRICE:,} -> RENT (likely monthly rent)")
    print(f"  RENT with price ${SALE_MIN_PRICE:,}-${SALE_MAX_PRICE:,} -> SALE (likely sale price)")
    print()

    with engine.connect() as conn:
        # Current counts
        total_sale = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'SALE'")).scalar()
        total_rent = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'RENT'")).scalar()

        print(f"Current state:")
        print(f"  SALE listings: {total_sale:,}")
        print(f"  RENT listings: {total_rent:,}")
        print()

        # Count mislabeled
        sale_to_rent = conn.execute(text(f"""
            SELECT COUNT(*) FROM properties
            WHERE listing_type = 'SALE'
            AND price >= {RENTAL_MIN_PRICE} AND price <= {RENTAL_MAX_PRICE}
        """)).scalar()

        rent_to_sale = conn.execute(text(f"""
            SELECT COUNT(*) FROM properties
            WHERE listing_type = 'RENT'
            AND price >= {SALE_MIN_PRICE} AND price <= {SALE_MAX_PRICE}
        """)).scalar()

        print(f"Mislabeled properties found:")
        print(f"  SALE with price < ${RENTAL_MAX_PRICE:,}: {sale_to_rent} (will become RENT)")
        print(f"  RENT with price > ${SALE_MIN_PRICE:,}: {rent_to_sale} (will become SALE)")
        print()

        # Show examples
        if args.show_examples:
            print("Examples of SALE -> RENT (rental-range prices):")
            print("-" * 60)
            samples = conn.execute(text(f"""
                SELECT id, title, price, city FROM properties
                WHERE listing_type = 'SALE'
                AND price >= {RENTAL_MIN_PRICE} AND price <= {RENTAL_MAX_PRICE}
                ORDER BY price LIMIT 5
            """)).fetchall()
            for s in samples:
                title = (s[1][:40] if s[1] else 'N/A').encode('ascii', 'replace').decode('ascii')
                print(f"  ID {s[0]}: ${s[2]:,.0f} - {title}...")
            print()

            print("Examples of RENT -> SALE (sale-range prices):")
            print("-" * 60)
            samples = conn.execute(text(f"""
                SELECT id, title, price, city FROM properties
                WHERE listing_type = 'RENT'
                AND price >= {SALE_MIN_PRICE} AND price <= {SALE_MAX_PRICE}
                ORDER BY price DESC LIMIT 5
            """)).fetchall()
            for s in samples:
                title = (s[1][:40] if s[1] else 'N/A').encode('ascii', 'replace').decode('ascii')
                print(f"  ID {s[0]}: ${s[2]:,.0f} - {title}...")
            print()

        # Apply fixes
        if not dry_run:
            print("Applying fixes...")

            # Fix SALE -> RENT
            result1 = conn.execute(text(f"""
                UPDATE properties SET listing_type = 'RENT'
                WHERE listing_type = 'SALE'
                AND price >= {RENTAL_MIN_PRICE} AND price <= {RENTAL_MAX_PRICE}
            """))
            conn.commit()
            fixed_to_rent = result1.rowcount

            # Fix RENT -> SALE
            result2 = conn.execute(text(f"""
                UPDATE properties SET listing_type = 'SALE'
                WHERE listing_type = 'RENT'
                AND price >= {SALE_MIN_PRICE} AND price <= {SALE_MAX_PRICE}
            """))
            conn.commit()
            fixed_to_sale = result2.rowcount

            print(f"  Fixed SALE -> RENT: {fixed_to_rent}")
            print(f"  Fixed RENT -> SALE: {fixed_to_sale}")
            print()

            # Verify
            new_sale = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'SALE'")).scalar()
            new_rent = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'RENT'")).scalar()

            print(f"New state:")
            print(f"  SALE listings: {new_sale:,} (was {total_sale:,})")
            print(f"  RENT listings: {new_rent:,} (was {total_rent:,})")
        else:
            print("Run with --apply to fix these issues:")
            print("  python scripts/fix_listing_type_by_price.py --apply")

    print("\nDone!")


if __name__ == "__main__":
    main()
