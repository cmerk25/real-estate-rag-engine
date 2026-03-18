"""
Property Changes Dashboard
Shows recent price changes and removed listings
"""

import argparse
from datetime import datetime, timedelta
from tabulate import tabulate

from core.database import db_session
from core.models import Property, PriceHistory
from services.update_service import get_price_changes, get_removed_listings, get_stale_listings


def show_price_changes(days: int = 7, source: str = None, min_change: float = None):
    """Display recent price changes"""
    with db_session() as session:
        changes = get_price_changes(session, days=days, source_site=source, min_change_percent=min_change)
        
        if not changes:
            print(f"\n📊 No price changes in the last {days} days")
            return
        
        # Prepare table data
        table_data = []
        for c in changes:
            direction = "📉" if c['change_percent'] and c['change_percent'] < 0 else "📈"
            change_str = f"{direction} {abs(c['change_percent'] or 0):.1f}%"
            
            # Format prices
            old_price = f"{c['currency']} {c['old_price']:,.0f}" if c['old_price'] else "N/A"
            new_price = f"{c['currency']} {c['new_price']:,.0f}" if c['new_price'] else "N/A"
            
            table_data.append([
                c['source_site'][:10],
                c['title'][:40] + "..." if len(c['title']) > 40 else c['title'],
                old_price,
                new_price,
                change_str,
                c['sector'][:20] if c['sector'] else "N/A",
                c['changed_at'].strftime("%Y-%m-%d %H:%M")
            ])
        
        print(f"\n💰 PRICE CHANGES (Last {days} days)")
        print("=" * 80)
        
        if source:
            print(f"   Source: {source}")
        if min_change:
            print(f"   Min change: {min_change}%")
        
        print()
        print(tabulate(
            table_data,
            headers=["Source", "Property", "Old Price", "New Price", "Change", "Sector", "Date"],
            tablefmt="simple"
        ))
        print(f"\n   Total: {len(changes)} changes\n")
        
        # Summary stats
        price_drops = [c for c in changes if c['change_percent'] and c['change_percent'] < 0]
        price_increases = [c for c in changes if c['change_percent'] and c['change_percent'] > 0]
        
        if price_drops or price_increases:
            print("📈 Summary:")
            print(f"   Price drops:     {len(price_drops)}")
            print(f"   Price increases: {len(price_increases)}")
            
            if price_drops:
                avg_drop = sum(c['change_percent'] for c in price_drops) / len(price_drops)
                print(f"   Avg drop:        {abs(avg_drop):.1f}%")


def show_removed_listings(days: int = 7, source: str = None):
    """Display recently removed listings"""
    with db_session() as session:
        removed = get_removed_listings(session, days=days, source_site=source)
        
        if not removed:
            print(f"\n🗑️ No removed listings in the last {days} days")
            return
        
        table_data = []
        for r in removed:
            price_str = f"{r['currency']} {r['price']:,.0f}" if r['price'] else "N/A"
            
            table_data.append([
                r['source_site'][:10],
                r['title'][:45] + "..." if len(r['title']) > 45 else r['title'],
                price_str,
                r['sector'][:20] if r['sector'] else "N/A",
                r['removed_at'].strftime("%Y-%m-%d") if r['removed_at'] else "Unknown"
            ])
        
        print(f"\n🗑️ REMOVED LISTINGS (Last {days} days)")
        print("=" * 80)
        print()
        print(tabulate(
            table_data,
            headers=["Source", "Property", "Last Price", "Sector", "Removed"],
            tablefmt="simple"
        ))
        print(f"\n   Total: {len(removed)} removed\n")


def show_stale_listings(days: int = 7, source: str = None):
    """Display listings that haven't been checked recently"""
    with db_session() as session:
        stale = get_stale_listings(session, days=days, source_site=source)
        
        if not stale:
            print(f"\n✅ No stale listings (all checked within {days} days)")
            return
        
        print(f"\n⏰ STALE LISTINGS (Not checked in {days}+ days)")
        print("=" * 80)
        
        # Group by source
        by_source = {}
        for prop in stale:
            site = prop.source_site
            if site not in by_source:
                by_source[site] = []
            by_source[site].append(prop)
        
        for site, props in by_source.items():
            print(f"\n   {site}: {len(props)} stale")
        
        print(f"\n   Total: {len(stale)} properties need checking\n")


def show_summary():
    """Show overall database summary with change tracking info"""
    with db_session() as session:
        # Total properties
        total = session.query(Property).count()
        active = session.query(Property).filter(Property.status != 'removed').count()
        removed = session.query(Property).filter(Property.status == 'removed').count()
        
        # By source
        sources = ['tucasard', 'remaxrd', 'mudate', 'mrhome']
        
        print("\n📊 DATABASE SUMMARY")
        print("=" * 60)
        print(f"\n   Total Properties: {total}")
        print(f"   Active:          {active}")
        print(f"   Removed:         {removed}")
        
        print("\n   By Source:")
        for source in sources:
            count = session.query(Property).filter_by(source_site=source).count()
            if count > 0:
                print(f"      {source}: {count}")
        
        # Recent changes (7 days)
        changes_7d = get_price_changes(session, days=7)
        removed_7d = get_removed_listings(session, days=7)
        
        print(f"\n   Last 7 Days:")
        print(f"      Price changes: {len(changes_7d)}")
        print(f"      Removed:       {len(removed_7d)}")
        print()


def main():
    parser = argparse.ArgumentParser(description="Property Changes Dashboard")
    
    # Commands
    parser.add_argument("--prices", action="store_true", help="Show price changes")
    parser.add_argument("--removed", action="store_true", help="Show removed listings")
    parser.add_argument("--stale", action="store_true", help="Show stale listings")
    parser.add_argument("--summary", action="store_true", help="Show database summary")
    
    # Filters
    parser.add_argument("--days", type=int, default=7, help="Days to look back (default: 7)")
    parser.add_argument("--source", type=str, choices=['tucasard', 'remaxrd', 'mudate', 'mrhome'],
                        help="Filter by source")
    parser.add_argument("--min-change", type=float, help="Minimum percent change to show")
    
    args = parser.parse_args()
    
    # Default to summary if no command
    if not any([args.prices, args.removed, args.stale, args.summary]):
        args.summary = True
        args.prices = True
    
    if args.summary:
        show_summary()
    
    if args.prices:
        show_price_changes(days=args.days, source=args.source, min_change=args.min_change)
    
    if args.removed:
        show_removed_listings(days=args.days, source=args.source)
    
    if args.stale:
        show_stale_listings(days=args.days, source=args.source)


if __name__ == "__main__":
    main()
