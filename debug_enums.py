"""Check data_status breakdown by source."""
from dotenv import load_dotenv
load_dotenv()
from sqlalchemy import text
from core.database import engine

with engine.connect() as conn:
    r = conn.execute(text(
        "SELECT source_site, data_status, COUNT(1) "
        "FROM properties WHERE status='available' "
        "GROUP BY source_site, data_status "
        "ORDER BY source_site, data_status"
    ))
    for row in r:
        print(f"  {row[0]:22s} {row[1]:10s} {row[2]}")
    
    print()
    # Also check image status
    r2 = conn.execute(text(
        "SELECT source_site, "
        "  SUM(CASE WHEN image_urls IS NOT NULL AND image_urls != '[]' AND image_urls != 'null' THEN 1 ELSE 0 END) as with_imgs, "
        "  SUM(CASE WHEN image_urls IS NULL OR image_urls = '[]' OR image_urls = 'null' THEN 1 ELSE 0 END) as without "
        "FROM properties WHERE status = 'available' "
        "GROUP BY source_site ORDER BY source_site"
    ))
    print("IMAGE STATUS:")
    for row in r2:
        print(f"  {row[0]:22s} {row[1]} with images, {row[2]} without")
