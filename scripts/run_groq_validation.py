"""
Groq AI Batch Validator — Fast validation of all properties using Groq API.

Uses llama-3.1-8b-instant for speed + low cost (~$1.90 for 24k properties).
Groq supports 1000 RPM — processes all properties in ~25 minutes.

Usage:
  python run_groq_validation.py                    # All raw properties
  python run_groq_validation.py --limit 100        # Test with 100
  python run_groq_validation.py --source plusval    # Only one source
  python run_groq_validation.py --force             # Re-validate all
  python run_groq_validation.py --rpm 500           # Custom rate limit
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

import os
import json
import time
import logging
import argparse
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from core.database import engine
from services.janitor.groq_validator import validate_property_with_groq, estimate_groq_cost
from utils.image_filter import filter_image_urls

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL = "llama-3.1-8b-instant"


def apply_groq_corrections(prop_id: int, corrections: dict, conn) -> bool:
    """Apply Groq-validated corrections to a property."""
    try:
        set_parts = []
        params = {"id": prop_id}

        # Core numeric fields
        for field in ['bedrooms', 'bathrooms', 'construction_size', 'lot_size', 'parking_spots', 'price']:
            val = corrections.get(field)
            if val is not None:
                set_parts.append(f"{field} = :{field}")
                params[field] = val

        # Currency
        if corrections.get('price_currency'):
            set_parts.append("price_currency = :currency")
            params['currency'] = corrections['price_currency']

        # Listing type
        lt = corrections.get('listing_type')
        lt_map = {'sale': 'SALE', 'rent': 'RENT', 'SALE': 'SALE', 'RENT': 'RENT'}
        if lt and lt in lt_map:
            set_parts.append("listing_type = CAST(:listing_type AS listingtype)")
            params['listing_type'] = lt_map[lt]

        # Property type
        pt = corrections.get('property_type')
        pt_map = {
            'apartamento': 'APARTMENT', 'apartment': 'APARTMENT', 'APARTMENT': 'APARTMENT',
            'casa': 'HOUSE', 'house': 'HOUSE', 'HOUSE': 'HOUSE',
            'villa': 'VILLA', 'VILLA': 'VILLA',
            'penthouse': 'PENTHOUSE', 'PENTHOUSE': 'PENTHOUSE',
            'townhouse': 'HOUSE', 'TOWNHOUSE': 'HOUSE',
            'studio': 'APARTMENT', 'STUDIO': 'APARTMENT',
            'terreno': 'LAND', 'land': 'LAND', 'LAND': 'LAND',
            'comercial': 'COMMERCIAL', 'commercial': 'COMMERCIAL', 'COMMERCIAL': 'COMMERCIAL',
            'oficina': 'OFFICE', 'office': 'OFFICE', 'OFFICE': 'OFFICE',
            'otro': 'OTHER', 'other': 'OTHER', 'OTHER': 'OTHER',
        }
        if pt and pt.lower() in pt_map:
            set_parts.append("property_type = CAST(:property_type AS propertytype)")
            params['property_type'] = pt_map.get(pt, pt_map.get(pt.lower(), 'OTHER'))

        # Clean description
        desc = corrections.get('description')
        if desc and len(desc) > 20:
            set_parts.append("description = :description")
            params['description'] = desc[:2000]

        # Features
        features = corrections.get('features')
        if features and isinstance(features, list) and len(features) > 0:
            set_parts.append("features_json = :features_json")
            params['features_json'] = json.dumps(features, ensure_ascii=False)

        # City/Sector from AI
        if corrections.get('city'):
            set_parts.append("city = :city")
            params['city'] = corrections['city']
        if corrections.get('sector'):
            set_parts.append("sector = :sector")
            params['sector'] = corrections['sector']

        # Store AI response
        set_parts.append("ai_enrichment_json = :ai_json")
        params['ai_json'] = json.dumps(corrections, ensure_ascii=False)

        # Pipeline status
        set_parts.append("data_status = :data_status")
        params['data_status'] = 'ready'
        set_parts.append("last_cleaned_at = :now")
        params['now'] = datetime.utcnow()
        set_parts.append("cleaning_error = NULL")

        if not set_parts:
            return False

        sql = f"UPDATE properties SET {', '.join(set_parts)} WHERE id = :id"
        conn.execute(text(sql), params)
        return True

    except Exception as e:
        logger.error(f"Error applying corrections to {prop_id}: {e}")
        try:
            conn.rollback()  # Rollback invalid transaction first
            conn.execute(
                text("UPDATE properties SET data_status = :status, cleaning_error = :err WHERE id = :id"),
                {"id": prop_id, "status": "error", "err": str(e)[:500]}
            )
            conn.commit()
        except:
            try:
                conn.rollback()
            except:
                pass
        return False


def run_groq_validation(
    limit: int = None,
    force: bool = False,
    rpm_limit: int = 1000,
    source_filter: str = None
):
    """Run Groq batch validation on all properties."""
    if not GROQ_API_KEY:
        print("[ERROR] GROQ_API_KEY not found in .env")
        return

    start_time = time.time()
    delay = 60.0 / rpm_limit

    # Build query
    where_parts = ["status = 'available'"]
    if not force:
        where_parts.append("data_status = 'raw'")
    if source_filter:
        where_parts.append(f"source_site = '{source_filter}'")

    where_clause = " AND ".join(where_parts)
    limit_clause = f"LIMIT {limit}" if limit else ""

    sql = f"""
        SELECT id, title, description, price, price_currency,
               listing_type::text, property_type::text,
               bedrooms, bathrooms, construction_size, lot_size, parking_spots,
               features_json, source_site, image_urls
        FROM properties
        WHERE {where_clause}
        ORDER BY scraped_at DESC
        {limit_clause}
    """

    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
            properties = [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        print(f"[ERROR] Failed to fetch properties: {e}")
        return

    total = len(properties)
    if total == 0:
        print("[OK] No pending properties to validate!")
        return

    # Cost estimate
    cost = estimate_groq_cost(total, MODEL)

    print("=" * 65)
    print(f"  GROQ AI VALIDATION - {MODEL}")
    print("=" * 65)
    print(f"  Properties to process: {total:,}")
    print(f"  Rate limit: {rpm_limit} RPM ({delay:.3f}s between requests)")
    print(f"  Estimated cost: ${cost['total_cost_usd']:.2f}")
    print(f"  Estimated time: {(total * delay) / 60:.1f} minutes")
    if source_filter:
        print(f"  Source filter: {source_filter}")
    print("=" * 65 + "\n")

    stats = {"processed": 0, "corrected": 0, "errors": 0, "tokens_used": 0}

    with engine.connect() as conn:
        for i, prop in enumerate(properties, 1):
            try:
                # Mark as cleaning
                conn.execute(
                    text("UPDATE properties SET data_status = :s WHERE id = :id"),
                    {"id": prop['id'], "s": "cleaning"}
                )
                conn.commit()

                # Call Groq validator
                validated = validate_property_with_groq(
                    property_data=prop,
                    api_key=GROQ_API_KEY,
                    model=MODEL
                )

                if validated:
                    # Apply image filtering if images exist
                    if prop.get('image_urls'):
                        try:
                            img_str = prop['image_urls']
                            if isinstance(img_str, str) and img_str.startswith('['):
                                urls_list = json.loads(img_str)
                                filtered = filter_image_urls(urls_list)
                                if filtered:
                                    conn.execute(
                                        text("UPDATE properties SET image_urls = :imgs WHERE id = :id"),
                                        {"id": prop['id'], "imgs": json.dumps(filtered)}
                                    )
                        except:
                            pass

                    success = apply_groq_corrections(prop['id'], validated, conn)
                    conn.commit()

                    if success:
                        stats["corrected"] += 1
                        quality = validated.get('data_quality', '?')
                        if i <= 5 or i % 100 == 0:
                            logger.info(f"[{i}/{total}] OK: {prop['title'][:45]}... (quality={quality})")
                    else:
                        stats["errors"] += 1
                else:
                    conn.execute(
                        text("UPDATE properties SET data_status = :s, cleaning_error = :e WHERE id = :id"),
                        {"id": prop['id'], "s": "error", "e": "Groq returned null"}
                    )
                    conn.commit()
                    stats["errors"] += 1
                    if i <= 10:
                        logger.warning(f"[{i}/{total}] FAIL: {prop['title'][:45]}...")

                stats["processed"] += 1

                # Track tokens
                if validated and validated.get('ai_enrichment_json'):
                    try:
                        meta = json.loads(validated['ai_enrichment_json'])
                        stats["tokens_used"] += meta.get('total_tokens', 0)
                    except:
                        pass

                # Progress update every 250
                if i % 250 == 0:
                    elapsed = time.time() - start_time
                    rate = i / (elapsed / 60) if elapsed > 0 else 0
                    remaining = (total - i) / rate if rate > 0 else 0
                    pct = i * 100 // total
                    print(f"\n  PROGRESS: {i:,}/{total:,} ({pct}%) | "
                          f"{rate:.0f}/min | ~{remaining:.0f} min left | "
                          f"OK: {stats['corrected']:,} | ERR: {stats['errors']}\n")

                # Rate limiting
                if i < total:
                    time.sleep(delay)

            except Exception as e:
                logger.error(f"[{i}/{total}] Exception: {e}")
                stats["errors"] += 1
                try:
                    conn.rollback()  # CRITICAL: rollback invalid transaction before retrying
                    conn.execute(
                        text("UPDATE properties SET data_status = :s, cleaning_error = :e WHERE id = :id"),
                        {"id": prop['id'], "s": "error", "e": str(e)[:500]}
                    )
                    conn.commit()
                except:
                    try:
                        conn.rollback()
                    except:
                        pass

    # Final report
    total_time = time.time() - start_time
    print("\n" + "=" * 65)
    print("  GROQ VALIDATION COMPLETE")
    print("=" * 65)
    print(f"  Processed:  {stats['processed']:,}")
    print(f"  Corrected:  {stats['corrected']:,}")
    print(f"  Errors:     {stats['errors']}")
    print(f"  Tokens:     {stats['tokens_used']:,}")
    print(f"  Duration:   {total_time/60:.1f} minutes")
    if stats['processed'] > 0:
        print(f"  Speed:      {stats['processed']/(total_time/60):.0f} properties/min")
        actual_cost = (stats['tokens_used'] / 1_000_000) * 0.08  # rough estimate
        print(f"  Est. cost:  ${actual_cost:.2f}")
    print("=" * 65)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Groq AI Batch Validator")
    parser.add_argument("--limit", type=int, help="Max properties to process")
    parser.add_argument("--rpm", type=int, default=1000, help="Requests per minute (default: 1000)")
    parser.add_argument("--force", action="store_true", help="Re-validate already processed properties")
    parser.add_argument("--source", type=str, help="Only validate from this source site")
    parser.add_argument("--model", type=str, default=MODEL, help="Groq model to use")

    args = parser.parse_args()
    MODEL = args.model

    run_groq_validation(
        limit=args.limit,
        force=args.force,
        rpm_limit=args.rpm,
        source_filter=args.source
    )
