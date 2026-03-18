
from sqlalchemy import func
from core.database import db_session
from core.models import Property
from scrapers.sites.tucasard import TuCasaRDScraper
from scrapers.sites.remaxrd import RemaxRDScraper
from scrapers.sites.mudate import MudateScraper
from scrapers.sites.mrhome import MrHomeScraper
from scrapers.sites.plusval import PlusvalScraper

import logging
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

SCRAPERS = ['tucasard', 'remaxrd', 'mudate', 'mrhome', 'plusval']

def get_summary():
    with db_session() as session:
        print(f"{'Source':<15} | {'Count':<10} | {'Recent Properties'}")
        print("-" * 60)
        
        for source in SCRAPERS:
            count = session.query(Property).filter_by(source_site=source).count()
            recent = session.query(Property).filter_by(source_site=source).order_by(Property.scraped_at.desc()).limit(3).all()
            
            recent_str = ", ".join([p.title[:30] + "..." for p in recent]) if recent else "None"
            print(f"{source:<15} | {count:<10} | {recent_str}")

if __name__ == "__main__":
    get_summary()
