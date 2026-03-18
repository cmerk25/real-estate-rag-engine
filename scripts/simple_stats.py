
import os
import sys
# Suppress all logging
import logging
logging.disable(logging.CRITICAL)

from sqlalchemy import create_engine, text
from core.database import DATABASE_URL

def main():
    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            # Total Plusval
            result = conn.execute(text("SELECT count(*) FROM properties WHERE source_site='plusval'"))
            total = result.scalar()
            
            # Sale
            result = conn.execute(text("SELECT count(*) FROM properties WHERE source_site='plusval' AND listing_type='SALE'"))
            sale = result.scalar()
            
            # Rent
            result = conn.execute(text("SELECT count(*) FROM properties WHERE source_site='plusval' AND listing_type='RENT'"))
            rent = result.scalar()
            
            print(f"TOTAL: {total}")
            print(f"SALE: {sale}")
            print(f"RENT: {rent}")
            
    except Exception as e:
        print(e)

if __name__ == "__main__":
    main()
