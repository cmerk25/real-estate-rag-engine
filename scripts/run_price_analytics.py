"""
Price Analytics Report
Price per m2, sector rankings, and distribution statistics.

Usage:
  python run_price_analytics.py
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, '.')

from dotenv import load_dotenv
load_dotenv()

import pandas as pd
from sqlalchemy import text
from tabulate import tabulate
from core.database import engine

DOP_TO_USD = 0.017  # ~1 USD = 58 DOP


def load_data():
    """Load all properties with prices into a DataFrame."""
    sql = """
        SELECT id, source_site, price, price_currency,
               listing_type::text as listing_type,
               property_type::text as property_type,
               city, sector, province, bedrooms, bathrooms,
               construction_size, lot_size
        FROM properties
        WHERE status = 'available'
        AND price IS NOT NULL AND price > 0
    """
    with engine.connect() as conn:
        df = pd.read_sql(text(sql), conn)

    # Normalize currency to USD
    mask_dop = df['price_currency'] == 'DOP'
    df.loc[mask_dop, 'price'] = df.loc[mask_dop, 'price'] * DOP_TO_USD
    df['price_currency'] = 'USD'

    # Normalize enum values to uppercase
    df['listing_type'] = df['listing_type'].str.upper()
    df['property_type'] = df['property_type'].str.upper()

    # Auto-detect DOP prices mislabeled as USD (> reasonable thresholds)
    # Sale: anything > $50M is likely DOP; Rent: anything > $200K/mo is likely DOP
    sale_mask = (df['listing_type'] == 'SALE') & (df['price'] > 50_000_000)
    rent_mask = (df['listing_type'] == 'RENT') & (df['price'] > 200_000)
    dop_fix = sale_mask | rent_mask
    df.loc[dop_fix, 'price'] = df.loc[dop_fix, 'price'] * DOP_TO_USD

    before = len(df)
    # Filter remaining extreme outliers
    df = df[~((df['listing_type'] == 'SALE') & (df['price'] > 50_000_000))]
    df = df[~((df['listing_type'] == 'RENT') & (df['price'] > 200_000))]
    df = df[df['price'] > 10]  # Remove near-zero prices
    dropped = before - len(df)
    if dropped > 0:
        print(f"  (Filtered {dropped} extreme outlier prices)")

    return df


def price_per_m2(df):
    """Price per m2 analysis by city + sector."""
    print("\n" + "=" * 80)
    print("  PRICE PER M2 ANALYSIS")
    print("=" * 80)

    # Filter: sales only, valid construction_size
    sales = df[(df['listing_type'] == 'SALE') &
               (df['construction_size'] > 0) &
               (df['construction_size'] < 10000)].copy()
    sales['price_m2'] = sales['price'] / sales['construction_size']

    # Remove outliers
    sales = sales[(sales['price_m2'] >= 100) & (sales['price_m2'] <= 50000)]

    print(f"\n  Properties with valid price/m2: {len(sales):,} (sale only)")

    # Group by city + sector
    grouped = sales.groupby(['city', 'sector']).agg(
        avg_m2=('price_m2', 'mean'),
        median_m2=('price_m2', 'median'),
        count=('id', 'count'),
        avg_price=('price', 'mean')
    ).reset_index()

    # Min 3 properties per sector
    grouped = grouped[grouped['count'] >= 3].copy()

    # Top 10 cheapest (deals)
    cheapest = grouped.nsmallest(10, 'median_m2')
    print("\n  TOP 10 CHEAPEST SECTORS (Best Deals by $/m2, Sale)")
    print(tabulate(
        cheapest[['city', 'sector', 'median_m2', 'avg_m2', 'avg_price', 'count']].values,
        headers=['City', 'Sector', 'Median $/m2', 'Avg $/m2', 'Avg Price', 'Count'],
        tablefmt='grid', floatfmt=',.0f'
    ))

    # Top 10 most expensive
    expensive = grouped.nlargest(10, 'median_m2')
    print("\n  TOP 10 MOST EXPENSIVE SECTORS ($/m2, Sale)")
    print(tabulate(
        expensive[['city', 'sector', 'median_m2', 'avg_m2', 'avg_price', 'count']].values,
        headers=['City', 'Sector', 'Median $/m2', 'Avg $/m2', 'Avg Price', 'Count'],
        tablefmt='grid', floatfmt=',.0f'
    ))

    # Overall stats
    print(f"\n  OVERALL PRICE/M2 STATS (Sale):")
    print(f"    Median:  ${sales['price_m2'].median():,.0f}/m2")
    print(f"    Mean:    ${sales['price_m2'].mean():,.0f}/m2")
    print(f"    10th %:  ${sales['price_m2'].quantile(0.10):,.0f}/m2")
    print(f"    90th %:  ${sales['price_m2'].quantile(0.90):,.0f}/m2")


def by_property_type(df):
    """Average prices by property type and listing type."""
    print("\n" + "=" * 80)
    print("  PRICES BY PROPERTY TYPE & LISTING TYPE")
    print("=" * 80)

    pivot = df.groupby(['listing_type', 'property_type']).agg(
        count=('id', 'count'),
        avg_price=('price', 'mean'),
        median_price=('price', 'median'),
        min_price=('price', 'min'),
        max_price=('price', 'max')
    ).reset_index()

    # Only show types with >= 5 properties
    pivot = pivot[pivot['count'] >= 5]
    pivot = pivot.sort_values(['listing_type', 'median_price'], ascending=[True, False])

    print(tabulate(
        pivot.values,
        headers=['Listing', 'Property Type', 'Count', 'Avg Price', 'Median', 'Min', 'Max'],
        tablefmt='grid', floatfmt=',.0f'
    ))


def price_distribution(df):
    """Price distribution statistics."""
    print("\n" + "=" * 80)
    print("  PRICE DISTRIBUTION")
    print("=" * 80)

    for ltype in ['SALE', 'RENT']:
        subset = df[df['listing_type'] == ltype]
        if len(subset) == 0:
            continue

        stats = subset['price'].describe(percentiles=[0.10, 0.25, 0.50, 0.75, 0.90])
        print(f"\n  {ltype} ({len(subset):,} properties):")
        print(f"    Min:      ${stats['min']:>14,.0f}")
        print(f"    10th %:   ${stats['10%']:>14,.0f}")
        print(f"    25th %:   ${stats['25%']:>14,.0f}")
        print(f"    Median:   ${stats['50%']:>14,.0f}")
        print(f"    75th %:   ${stats['75%']:>14,.0f}")
        print(f"    90th %:   ${stats['90%']:>14,.0f}")
        print(f"    Max:      ${stats['max']:>14,.0f}")
        print(f"    Mean:     ${stats['mean']:>14,.0f}")


def top_cities(df):
    """Top cities by property count and average price."""
    print("\n" + "=" * 80)
    print("  TOP CITIES BY LISTING COUNT")
    print("=" * 80)

    sales = df[df['listing_type'] == 'SALE']
    city_stats = sales.groupby('city').agg(
        count=('id', 'count'),
        avg_price=('price', 'mean'),
        median_price=('price', 'median')
    ).reset_index()

    city_stats = city_stats[city_stats['count'] >= 10].nlargest(15, 'count')

    print(tabulate(
        city_stats.values,
        headers=['City', 'Listings', 'Avg Price (Sale)', 'Median Price'],
        tablefmt='grid', floatfmt=',.0f'
    ))


def main():
    print("=" * 80)
    print("  REAL ESTATE PRICE ANALYTICS")
    print("=" * 80)

    df = load_data()
    print(f"\n  Loaded {len(df):,} properties with prices")
    print(f"  Sale: {len(df[df['listing_type']=='SALE']):,}  |  Rent: {len(df[df['listing_type']=='RENT']):,}")

    price_per_m2(df)
    by_property_type(df)
    price_distribution(df)
    top_cities(df)

    print("\n" + "=" * 80)
    print("  REPORT COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
