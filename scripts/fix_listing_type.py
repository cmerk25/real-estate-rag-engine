"""
Fix listing_type mislabeling in the properties table.

This script corrects properties where:
- listing_type = 'SALE' but title contains rental keywords (alquilo, renta, alquiler)
- listing_type = 'RENT' but title contains sale keywords (vendo, venta, en venta)

Usage:
    python scripts/fix_listing_type.py          # Dry run (show what would change)
    python scripts/fix_listing_type.py --apply  # Apply fixes
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from core.database import engine


# Keywords that indicate rental listings
RENTAL_KEYWORDS = [
    'alquilo',
    'alquiler',
    'se alquila',
    'renta',
    'se renta',
    'for rent',
    'en alquiler'
]

# Keywords that indicate sale listings
SALE_KEYWORDS = [
    'vendo',
    'venta',
    'en venta',
    'se vende',
    'for sale'
]


def build_keyword_condition(keywords: list, column: str = 'title') -> str:
    """Build SQL LIKE conditions for keyword matching."""
    conditions = []
    for kw in keywords:
        conditions.append(f"LOWER({column}) LIKE '%{kw}%'")
    return ' OR '.join(conditions)


def find_mislabeled_sale_as_rent(conn) -> list:
    """Find properties labeled SALE but with rental keywords in title.
    Excludes dual listings that have BOTH sale and rental keywords.
    """
    rental_condition = build_keyword_condition(RENTAL_KEYWORDS)
    sale_condition = build_keyword_condition(SALE_KEYWORDS)
    query = text(f"""
        SELECT id, title, city, listing_type
        FROM properties
        WHERE listing_type = 'SALE'
        AND ({rental_condition})
        AND NOT ({sale_condition})
        ORDER BY id
    """)
    return conn.execute(query).fetchall()


def find_mislabeled_rent_as_sale(conn) -> list:
    """Find properties labeled RENT but with sale keywords in title.
    Excludes dual listings that have BOTH sale and rental keywords.
    """
    rental_condition = build_keyword_condition(RENTAL_KEYWORDS)
    sale_condition = build_keyword_condition(SALE_KEYWORDS)
    query = text(f"""
        SELECT id, title, city, listing_type
        FROM properties
        WHERE listing_type = 'RENT'
        AND ({sale_condition})
        AND NOT ({rental_condition})
        ORDER BY id
    """)
    return conn.execute(query).fetchall()


def fix_sale_to_rent(conn, dry_run: bool = True) -> int:
    """Change SALE -> RENT for properties with rental keywords.
    Excludes dual listings that have BOTH sale and rental keywords.
    """
    rental_condition = build_keyword_condition(RENTAL_KEYWORDS)
    sale_condition = build_keyword_condition(SALE_KEYWORDS)

    if dry_run:
        # Just count
        query = text(f"""
            SELECT COUNT(*) FROM properties
            WHERE listing_type = 'SALE'
            AND ({rental_condition})
            AND NOT ({sale_condition})
        """)
        return conn.execute(query).scalar()
    else:
        # Apply fix
        query = text(f"""
            UPDATE properties
            SET listing_type = 'RENT'
            WHERE listing_type = 'SALE'
            AND ({rental_condition})
            AND NOT ({sale_condition})
        """)
        result = conn.execute(query)
        conn.commit()
        return result.rowcount


def fix_rent_to_sale(conn, dry_run: bool = True) -> int:
    """Change RENT -> SALE for properties with sale keywords.
    Excludes dual listings that have BOTH sale and rental keywords.
    """
    rental_condition = build_keyword_condition(RENTAL_KEYWORDS)
    sale_condition = build_keyword_condition(SALE_KEYWORDS)

    if dry_run:
        # Just count
        query = text(f"""
            SELECT COUNT(*) FROM properties
            WHERE listing_type = 'RENT'
            AND ({sale_condition})
            AND NOT ({rental_condition})
        """)
        return conn.execute(query).scalar()
    else:
        # Apply fix
        query = text(f"""
            UPDATE properties
            SET listing_type = 'SALE'
            WHERE listing_type = 'RENT'
            AND ({sale_condition})
            AND NOT ({rental_condition})
        """)
        result = conn.execute(query)
        conn.commit()
        return result.rowcount


def main():
    parser = argparse.ArgumentParser(description="Fix listing_type mislabeling")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply fixes (default is dry run)"
    )
    parser.add_argument(
        "--show-examples",
        action="store_true",
        help="Show example mislabeled properties"
    )
    args = parser.parse_args()

    dry_run = not args.apply

    print("=" * 60)
    print("Listing Type Mislabeling Fix")
    print("=" * 60)
    print(f"Mode: {'DRY RUN (no changes)' if dry_run else 'APPLYING FIXES'}")
    print()

    with engine.connect() as conn:
        # Get current counts
        total_sale = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'SALE'")).scalar()
        total_rent = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'RENT'")).scalar()

        print(f"Current state:")
        print(f"  SALE listings: {total_sale:,}")
        print(f"  RENT listings: {total_rent:,}")
        print()

        # Find mislabeled
        sale_to_rent_count = fix_sale_to_rent(conn, dry_run=True)
        rent_to_sale_count = fix_rent_to_sale(conn, dry_run=True)

        print(f"Mislabeled properties found:")
        print(f"  SALE with rental keywords: {sale_to_rent_count} (will become RENT)")
        print(f"  RENT with sale keywords: {rent_to_sale_count} (will become SALE)")
        print()

        # Show examples
        if args.show_examples:
            print("Examples of SALE -> RENT fixes:")
            print("-" * 60)
            examples = find_mislabeled_sale_as_rent(conn)[:5]
            for row in examples:
                title = row[1][:50] if row[1] else "N/A"
                # Remove non-ASCII chars for Windows console
                title = title.encode('ascii', 'replace').decode('ascii')
                print(f"  ID {row[0]}: {title}...")
            print()

            print("Examples of RENT -> SALE fixes:")
            print("-" * 60)
            examples = find_mislabeled_rent_as_sale(conn)[:5]
            for row in examples:
                title = row[1][:50] if row[1] else "N/A"
                title = title.encode('ascii', 'replace').decode('ascii')
                print(f"  ID {row[0]}: {title}...")
            print()

        # Apply fixes
        if not dry_run:
            print("Applying fixes...")
            fixed_sale_to_rent = fix_sale_to_rent(conn, dry_run=False)
            fixed_rent_to_sale = fix_rent_to_sale(conn, dry_run=False)

            print(f"  Fixed SALE -> RENT: {fixed_sale_to_rent}")
            print(f"  Fixed RENT -> SALE: {fixed_rent_to_sale}")
            print()

            # Verify new counts
            new_sale = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'SALE'")).scalar()
            new_rent = conn.execute(text("SELECT COUNT(*) FROM properties WHERE listing_type = 'RENT'")).scalar()

            print(f"New state:")
            print(f"  SALE listings: {new_sale:,} (was {total_sale:,})")
            print(f"  RENT listings: {new_rent:,} (was {total_rent:,})")
        else:
            print("Run with --apply to fix these issues:")
            print("  python scripts/fix_listing_type.py --apply")

    print()
    print("Done!")


if __name__ == "__main__":
    main()
