"""
Check Bella Vista rental properties to see which have images
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def check_bella_vista():
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Get Bella Vista rentals (matching the search query)
        result = conn.execute(text("""
            SELECT id, title, main_image_url,
                   CASE
                       WHEN image_urls IS NULL OR image_urls = '' THEN 'NO IMAGES'
                       WHEN image_urls LIKE '{%}' THEN 'HAS IMAGES (array)'
                       ELSE 'HAS IMAGES (other)'
                   END as image_status,
                   LEFT(image_urls, 100) as img_preview
            FROM properties
            WHERE status = 'available'
              AND city ILIKE '%bella vista%'
              AND listing_type::text = 'RENT'
            ORDER BY scraped_at DESC
            LIMIT 20
        """))

        properties = result.fetchall()

        print("First 20 Bella Vista rentals (newest first):")
        print("=" * 100)

        no_images = 0
        has_images = 0

        for id, title, main_img, img_status, img_preview in properties:
            status_icon = "[OK]" if img_status.startswith("HAS") else "[X]"
            print(f"{status_icon} ID {id}: {title[:50]}")
            print(f"    main_image_url: {'YES' if main_img else 'NO'}")
            print(f"    image_urls: {img_status}")
            if img_preview:
                print(f"    preview: {img_preview}")
            print()

            if img_status == 'NO IMAGES':
                no_images += 1
            else:
                has_images += 1

        print("=" * 100)
        print(f"Properties WITH images: {has_images}")
        print(f"Properties WITHOUT images: {no_images}")

if __name__ == "__main__":
    check_bella_vista()
