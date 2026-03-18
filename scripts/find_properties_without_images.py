"""
Find properties without images and analyze their sources
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def find_properties_without_images():
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Find properties without images
        result = conn.execute(text("""
            SELECT id, title, source_site, source_url
            FROM properties
            WHERE status = 'available'
              AND city ILIKE '%bella vista%'
              AND listing_type::text = 'RENT'
              AND (image_urls = '[]' OR image_urls IS NULL OR image_urls = '')
            ORDER BY scraped_at DESC
            LIMIT 50
        """))

        properties = result.fetchall()

        # Group by source site
        by_source = {}
        for id, title, source_site, source_url in properties:
            if source_site not in by_source:
                by_source[source_site] = []
            by_source[source_site].append({
                'id': id,
                'title': title,
                'url': source_url
            })

        print(f"Found {len(properties)} Bella Vista rentals without images\n")
        print("Breakdown by source site:")
        print("=" * 80)

        for source, props in sorted(by_source.items(), key=lambda x: len(x[1]), reverse=True):
            print(f"\n{source}: {len(props)} properties")
            print("-" * 80)
            for i, prop in enumerate(props[:5], 1):  # Show first 5
                print(f"{i}. ID {prop['id']}: {prop['title'][:50]}")
                print(f"   URL: {prop['url'][:70]}...")
            if len(props) > 5:
                print(f"   ... and {len(props) - 5} more")

        # Save URLs to file for re-scraping
        output_file = "properties_to_rescrape.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            for source, props in by_source.items():
                f.write(f"\n# {source} ({len(props)} properties)\n")
                for prop in props:
                    f.write(f"{prop['url']}\n")

        print(f"\n\n[SAVED] Property URLs saved to: {output_file}")
        print("\nNext steps:")
        print("1. Check which scraper handles each source site")
        print("2. Re-run the appropriate scraper with these URLs")

        return by_source

if __name__ == "__main__":
    find_properties_without_images()
