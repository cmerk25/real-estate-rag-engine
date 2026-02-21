"""
Add performance indexes to the properties table.
"""
from sqlalchemy import create_engine, text
from core.database import DATABASE_URL

def add_indexes():
    engine = create_engine(DATABASE_URL)
    
    indexes = [
        # Primary query patterns
        ("idx_properties_source_site", "CREATE INDEX IF NOT EXISTS idx_properties_source_site ON properties(source_site)"),
        ("idx_properties_source_id", "CREATE INDEX IF NOT EXISTS idx_properties_source_id ON properties(source_id)"),
        ("idx_properties_source_url", "CREATE INDEX IF NOT EXISTS idx_properties_source_url ON properties(source_url)"),
        
        # Combined index for common query pattern
        ("idx_properties_site_images", "CREATE INDEX IF NOT EXISTS idx_properties_site_images ON properties(source_site, image_urls) WHERE image_urls IS NOT NULL"),
        
        # Listing type and price for search queries
        ("idx_properties_listing_type", "CREATE INDEX IF NOT EXISTS idx_properties_listing_type ON properties(listing_type)"),
        ("idx_properties_price", "CREATE INDEX IF NOT EXISTS idx_properties_price ON properties(price)"),
        
        # Location indexes
        ("idx_properties_city", "CREATE INDEX IF NOT EXISTS idx_properties_city ON properties(city)"),
        ("idx_properties_sector", "CREATE INDEX IF NOT EXISTS idx_properties_sector ON properties(sector)"),
    ]
    
    with engine.connect() as conn:
        for name, sql in indexes:
            try:
                conn.execute(text(sql))
                print(f"✅ {name}")
            except Exception as e:
                print(f"⚠️ {name}: {e}")
        conn.commit()
        
    print("\n✅ Index creation complete!")

if __name__ == "__main__":
    add_indexes()
