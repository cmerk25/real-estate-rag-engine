"""
Check how many properties have images
"""
import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlalchemy import create_engine, text

# Database connection
DATABASE_URL = "postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db"

def check_images():
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Check total properties
        result = conn.execute(text("SELECT COUNT(*) FROM properties WHERE status = 'available'"))
        total = result.fetchone()[0]

        # Check properties with main_image_url
        result = conn.execute(text("SELECT COUNT(*) FROM properties WHERE status = 'available' AND main_image_url IS NOT NULL AND main_image_url != ''"))
        with_main_image = result.fetchone()[0]

        # Check properties with image_urls
        result = conn.execute(text("SELECT COUNT(*) FROM properties WHERE status = 'available' AND image_urls IS NOT NULL AND image_urls != ''"))
        with_image_urls = result.fetchone()[0]

        # Sample a property to see what image_urls looks like
        result = conn.execute(text("SELECT id, title, main_image_url, image_urls FROM properties WHERE status = 'available' LIMIT 5"))
        samples = result.fetchall()

        print(f"Total available properties: {total}")
        print(f"Properties with main_image_url: {with_main_image} ({with_main_image/total*100:.1f}%)")
        print(f"Properties with image_urls: {with_image_urls} ({with_image_urls/total*100:.1f}%)")
        print("\nSample properties:")
        print("-" * 80)
        for id, title, main_img, img_urls in samples:
            print(f"ID: {id}")
            print(f"Title: {title[:60]}")
            print(f"main_image_url: {main_img[:80] if main_img else 'NULL'}")
            print(f"image_urls: {img_urls[:80] if img_urls else 'NULL'}")
            print("-" * 80)

if __name__ == "__main__":
    check_images()
