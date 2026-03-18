from sqlalchemy import create_engine, text
from core.database import DATABASE_URL
engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
    whereClause = "status = 'available' AND listing_type::text = 'RENT' AND property_type::text = 'APARTMENT' AND (sector ILIKE '%bella vista%' OR city ILIKE '%bella vista%') AND price <= 2000"
    
    query = f'''
        SELECT source_site, COUNT(*)
        FROM (
          SELECT DISTINCT ON (LOWER(COALESCE(title,'')), price, sector, source_site)
                 source_site
          FROM properties
          WHERE {whereClause}
        ) t
        GROUP BY source_site
        ORDER BY count DESC
    '''
    
    r = conn.execute(text(query)).fetchall()
    print('Breakdown of "apartamento alquiler <= 2000 bella vista":')
    for row in r:
        print(f'  {row[0]:25s} {row[1]}')
