"""
Grupal Repair Scraper - Uses Playwright with improved text extraction
Extracts data from page body text instead of relying on H1/selectors
"""
import asyncio
import re
import logging
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('grupal_repair.log', mode='a', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def extract_data_from_text(text: str, url: str) -> dict:
    """Extract property data from page body text"""
    data = {
        'title': None,
        'price': 0.0,
        'currency': 'USD',
        'bedrooms': 0,
        'bathrooms': 0.0,
        'parking_spots': 0,
        'construction_size': None,
        'lot_size': None,
        'sector': None,
        'city': None,
        'listing_type': None,
        'property_type': None,
    }

    lines = text.split('\n')

    # Find title - usually a line with property type keywords
    for i, line in enumerate(lines):
        line = line.strip()
        if len(line) > 20 and len(line) < 200:
            # Property title patterns
            if re.match(r'^(Alquiler|Venta|Apartamento|Casa|Villa|Penthouse|Local|Terreno|Solar)', line, re.I):
                data['title'] = line
                break

    # Fallback title from URL
    if not data['title']:
        try:
            slug = url.split('/propiedad/')[-1].rsplit('-', 1)[0]
            data['title'] = slug.replace('-', ' ').title()
        except:
            data['title'] = 'Propiedad en Grupal'

    # Price - look for US$ or RD$ patterns
    price_match = re.search(r'(US\$|RD\$)\s*([\d,]+(?:\.\d{2})?)', text)
    if price_match:
        data['currency'] = 'USD' if 'US' in price_match.group(1) else 'DOP'
        try:
            data['price'] = float(price_match.group(2).replace(',', ''))
        except:
            pass

    # Listing type
    if 'ALQUILER' in text.upper() or 'RENTA' in text.upper():
        data['listing_type'] = 'RENT'
    elif 'VENTA' in text.upper():
        data['listing_type'] = 'SALE'

    # Bedrooms - look for number before "Habitaciones"
    bed_match = re.search(r'(\d+)\s*\n?\s*Habitacion', text, re.I)
    if bed_match:
        data['bedrooms'] = int(bed_match.group(1))

    # Bathrooms - look for number before "Baños"
    bath_match = re.search(r'(\d+)\s*\n?\s*Ba[ñn]os?', text, re.I)
    if bath_match:
        data['bathrooms'] = float(bath_match.group(1))

    # Half bathrooms - add 0.5 for each
    half_bath_match = re.search(r'(\d+)\s*\n?\s*Medio\s*Ba[ñn]o', text, re.I)
    if half_bath_match:
        data['bathrooms'] += 0.5 * int(half_bath_match.group(1))

    # Parking
    park_match = re.search(r'(\d+)\s*\n?\s*Parqueo', text, re.I)
    if park_match:
        data['parking_spots'] = int(park_match.group(1))

    # Construction size
    size_match = re.search(r'(\d+(?:,\d+)?)\s*(?:Mt2|m2|mts?2?)\s*\n?\s*Construcci', text, re.I)
    if size_match:
        try:
            data['construction_size'] = float(size_match.group(1).replace(',', ''))
        except:
            pass

    # Lot size
    lot_match = re.search(r'(\d+(?:,\d+)?)\s*(?:Mt2|m2|mts?2?)\s*\n?\s*(?:Terreno|Solar)', text, re.I)
    if lot_match:
        try:
            data['lot_size'] = float(lot_match.group(1).replace(',', ''))
        except:
            pass

    # City - look for "Ciudad" label
    city_match = re.search(r'Ciudad\s*\n?\s*([^\n]+)', text, re.I)
    if city_match:
        data['city'] = city_match.group(1).strip()

    # Sector - look for "Sector" label
    sector_match = re.search(r'Sector\s*\n?\s*([^\n]+)', text, re.I)
    if sector_match:
        data['sector'] = sector_match.group(1).strip()

    # Property type
    type_match = re.search(r'Tipo de inmueble\s*\n?\s*([^\n]+)', text, re.I)
    if type_match:
        ptype = type_match.group(1).strip().lower()
        if 'apartamento' in ptype:
            data['property_type'] = 'APARTMENT'
        elif 'casa' in ptype:
            data['property_type'] = 'HOUSE'
        elif 'villa' in ptype:
            data['property_type'] = 'VILLA'
        elif 'penthouse' in ptype:
            data['property_type'] = 'PENTHOUSE'
        elif 'local' in ptype:
            data['property_type'] = 'COMMERCIAL'
        elif 'terreno' in ptype or 'solar' in ptype:
            data['property_type'] = 'LAND'

    return data


async def run_grupal_repair():
    """Run Grupal repair with Playwright and improved extraction"""
    from playwright.async_api import async_playwright
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from core.models import Property
    from core.database import DATABASE_URL
    from services.update_service import UpdateService

    logger.info("=" * 60)
    logger.info("GRUPAL REPAIR SCRAPER (Playwright + Text Extraction)")
    logger.info("=" * 60)

    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine, autoflush=False)
    session = Session()
    update_service = UpdateService('inmobiliariagrupal')

    props = session.query(Property).filter(Property.source_site == 'inmobiliariagrupal').all()
    logger.info(f"Grupal: {len(props)} properties to process")

    updated = 0
    errors = 0
    skipped = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        page = await context.new_page()

        for i, prop in enumerate(props, 1):
            url = prop.source_url

            try:
                await page.goto(url, timeout=30000, wait_until='domcontentloaded')
                await page.wait_for_timeout(2000)  # Wait for React

                # Scroll to trigger lazy loading
                await page.evaluate('window.scrollTo(0, 500)')
                await page.wait_for_timeout(1000)

                # Get body text
                body = await page.query_selector('body')
                if not body:
                    errors += 1
                    continue

                text = await body.inner_text()

                if len(text) < 500:
                    logger.warning(f"[{i}/{len(props)}] Empty page: {url}")
                    errors += 1
                    continue

                # Check for 404 or removed
                if '404' in text or 'no encontrada' in text.lower() or 'no existe' in text.lower():
                    logger.info(f"[{i}/{len(props)}] Page removed (404): {url}")
                    skipped += 1
                    continue

                # Extract data from text
                data = extract_data_from_text(text, url)

                # Extract images
                images = await page.evaluate('''() => {
                    const images = [];
                    document.querySelectorAll('img').forEach(img => {
                        const src = img.src || img.getAttribute('data-src');
                        if (src && (src.includes('cloudfront') || src.includes('cloudinary') || src.includes('grupal'))
                            && !src.includes('logo') && !src.includes('icon') && !src.includes('avatar')
                            && !src.includes('whatsapp') && !src.includes('facebook')) {
                            images.push(src);
                        }
                    });
                    // Also check background images
                    document.querySelectorAll('div').forEach(div => {
                        const bg = window.getComputedStyle(div).backgroundImage;
                        if (bg && bg !== 'none') {
                            const match = bg.match(/url\\([\"']?([^\"']+)[\"']?\\)/);
                            if (match && (match[1].includes('cloudfront') || match[1].includes('cloudinary') || match[1].includes('grupal'))) {
                                images.push(match[1]);
                            }
                        }
                    });
                    return [...new Set(images)].slice(0, 30);
                }''')

                if images:
                    data['image_urls'] = images

                if data.get('title'):
                    data['source_url'] = url
                    _, action = update_service.save_or_update(
                        session=session,
                        source_url=url,
                        data=data
                    )
                    updated += 1

                    if updated % 25 == 0:
                        session.commit()
                        logger.info(f"[{i}/{len(props)}] Progress: {updated} updated, {errors} errors, {skipped} skipped")
                else:
                    errors += 1

                await asyncio.sleep(1.5)  # Rate limit

            except Exception as e:
                logger.debug(f"Error on {url}: {e}")
                errors += 1

        await browser.close()

    session.commit()
    session.close()

    logger.info("=" * 60)
    logger.info(f"GRUPAL REPAIR COMPLETE")
    logger.info(f"Updated: {updated}")
    logger.info(f"Errors: {errors}")
    logger.info(f"Skipped (404): {skipped}")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_grupal_repair())
