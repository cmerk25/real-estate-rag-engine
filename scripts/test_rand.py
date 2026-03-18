from sqlalchemy import create_engine, text
from core.database import DATABASE_URL
engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    whereClause = "status = 'available' AND listing_type::text = 'RENT' AND (sector ILIKE '%bella vista%' OR city ILIKE '%bella vista%') AND price <= 2500"
    
    query = f'''
        SELECT * FROM (
          SELECT DISTINCT ON (LOWER(COALESCE(title,'')), price, sector, source_site)
                 id, title, source_site
          FROM properties
          WHERE {whereClause}
          ORDER BY LOWER(COALESCE(title,'')), price, sector, source_site, id
        ) t
        ORDER BY RANDOM()
        LIMIT 12
    '''
    
    # Run it 3 times to see randomness
    for i in range(3):
        r = conn.execute(text(query)).fetchall()
        print(f'Run {i+1} sources:')
        for row in r:
            print(f'  {row[2]}')
        print('-'*20)
