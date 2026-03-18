from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import ScrapingLog, Property
from core.database import DATABASE_URL
from datetime import datetime, timedelta

def main():
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    print("\n" + "="*80)
    print(f"📊 SCRAPER PROGRESS REPORT (Time: {datetime.now().strftime('%H:%M:%S')})")
    print("="*80)

    # 1. Check Scraping Logs (Recent runs)
    # Assume 'recent' is last 24 hours
    cutoff = datetime.utcnow() - timedelta(hours=24)
    logs = session.query(ScrapingLog).filter(ScrapingLog.started_at >= cutoff).order_by(ScrapingLog.started_at.desc()).all()

    if logs:
        print(f"{'Source':<15} | {'Status':<10} | {'Found':<8} | {'New':<8} | {'Updated':<8} | {'Errors':<8} | {'Time (UTC)':<8}")
        print("-" * 80)
        for log in logs:
             time_str = log.started_at.strftime('%H:%M')
             print(f"{log.source_site:<15} | {log.status:<10} | {log.properties_found:<8} | {log.properties_new:<8} | {log.properties_updated:<8} | {log.errors_count:<8} | {time_str:<8}")
    else:
        print("No scraping logs found in the last 4 hours.")

    print("\n" + "="*80)
    print("📈 TOTAL PROPERTIES IN DATABASE BY SOURCE (Live Count)")
    print("="*80)
    
    # 2. Group By Count
    from sqlalchemy import func
    counts = session.query(Property.source_site, func.count(Property.id)).group_by(Property.source_site).all()
    
    total = 0
    for site, count in counts:
        print(f"{site:<20}: {count}")
        total += count
    
    print("-" * 30)
    print(f"{'TOTAL':<20}: {total}")
    
    # 3. New Properties Detected Today (based on scraped_at)
    print("\n" + "="*80)
    print("🆕 NEWLY ADDED PROPERTIES (detected in last 4 hours)")
    print("="*80)
    
    new_props = session.query(Property.source_site, func.count(Property.id))\
        .filter(Property.scraped_at >= cutoff)\
        .group_by(Property.source_site).all()
        
    if new_props:
        for site, count in new_props:
             print(f"{site:<20}: {count}")
    else:
        print("No new properties detected in the last 4 hours based on 'scraped_at' timestamp.")

    session.close()

if __name__ == "__main__":
    main()
