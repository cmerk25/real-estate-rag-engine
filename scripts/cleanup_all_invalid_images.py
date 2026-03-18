"""
Clean up ALL invalid images (flags, logos, icons, etc.) from ALL source sites
Updates the database to remove non-property images
"""
import sys
import psycopg2
from dotenv import load_dotenv
import os
import re

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv()

conn = psycopg2.connect(
    dbname='real_estate_db',
    user=os.getenv('DB_USER', 'postgres'),
    password=os.getenv('DB_PASSWORD'),
    host=os.getenv('DB_HOST', 'localhost'),
    port=os.getenv('DB_PORT', '5432')
)

cursor = conn.cursor()

print("="*80)
print("CLEANING UP INVALID IMAGES (FLAGS, LOGOS, ICONS)")
print("="*80)

def is_valid_property_image(url):
    """Check if URL is a valid property image"""
    if not url or not isinstance(url, str):
        return False

    url_lower = url.lower()

    # Filter out common non-property images
    invalid_patterns = [
        'logo', 'icon', 'avatar', 'whatsapp', 'facebook',
        'twitter', 'instagram', 'linkedin', 'marker',
        'pin', 'flag', 'banner', 'badge', 'button',
        'placeholder', 'default', 'no-image', 'noimage'
    ]

    for pattern in invalid_patterns:
        if pattern in url_lower:
            return False

    # Filter out language flags (en.png, es.png, etc.)
    if re.search(r'/(en|es|fr|de|it|pt|zh|ja|ko|ru|ar)\.png$', url, re.I):
        return False

    # Filter out very small images (typically icons/logos)
    if re.search(r'[_\-](16|24|32|48|64|icon|thumb|small)', url, re.I):
        return False

    return True


# Get all properties with image URLs
cursor.execute("""
    SELECT id, image_urls, main_image_url
    FROM properties
    WHERE status = 'available'
      AND (image_urls IS NOT NULL AND image_urls != '{}')
""")

properties = cursor.fetchall()
print(f"\nChecking {len(properties):,} properties...")

updated_count = 0
cleaned_count = 0

for prop_id, image_urls_str, main_image in properties:
    try:
        # Parse PostgreSQL array format {url1,url2}
        if not image_urls_str or image_urls_str == '{}':
            continue

        # Remove the curly braces and split
        urls = image_urls_str.strip('{}').split(',') if isinstance(image_urls_str, str) else image_urls_str

        # Clean and filter URLs
        valid_urls = []
        for url in urls:
            url = url.strip()
            if is_valid_property_image(url):
                valid_urls.append(url)

        # If we filtered out any images, update the database
        if len(valid_urls) != len(urls):
            cleaned_count += (len(urls) - len(valid_urls))

            if valid_urls:
                # Has valid images - update with cleaned list
                # Truncate if too many URLs to avoid varchar limit
                while len(valid_urls) > 0:
                    new_image_urls = '{' + ','.join(valid_urls) + '}'
                    # Check if it's within varchar(500) limit for main_image_url
                    if len(valid_urls[0]) > 500:
                        # Skip this property if even first URL is too long
                        break
                    if len(new_image_urls) < 10000:  # Safe limit for text field
                        new_main_image = valid_urls[0]

                        cursor.execute("""
                            UPDATE properties
                            SET image_urls = %s, main_image_url = %s, updated_at = NOW()
                            WHERE id = %s
                        """, (new_image_urls, new_main_image, prop_id))
                        updated_count += 1
                        break
                    else:
                        # Too many URLs, remove the last one and try again
                        valid_urls.pop()
                else:
                    # No valid URLs after truncation
                    cursor.execute("""
                        UPDATE properties
                        SET image_urls = '{}', main_image_url = NULL, updated_at = NOW()
                        WHERE id = %s
                    """, (prop_id,))
                    updated_count += 1

            else:
                # No valid images - clear images
                cursor.execute("""
                    UPDATE properties
                    SET image_urls = '{}', main_image_url = NULL, updated_at = NOW()
                    WHERE id = %s
                """, (prop_id,))
                updated_count += 1

    except Exception as e:
        print(f"Error processing property {prop_id}: {e}")
        conn.rollback()  # Rollback failed transaction
        continue

    # Commit every 100 properties
    if updated_count % 100 == 0 and updated_count > 0:
        conn.commit()
        print(f"  Processed: {updated_count:,} properties updated, {cleaned_count:,} invalid images removed")

# Final commit
conn.commit()

print(f"\n✓ COMPLETE!")
print(f"  Updated {updated_count:,} properties")
print(f"  Removed {cleaned_count:,} invalid images (flags, logos, icons)")
print("="*80)

cursor.close()
conn.close()
