"""
AI Data Validator - Validates and corrects core property fields using Gemini.

Focuses on the essential fields:
- bedrooms, bathrooms, construction_size, lot_size, parking_spots
- description (cleaned/standardized)  
- features_json (standardized array)
- price, price_currency
- listing_type (sale/rent)
- property_type

Uses Gemini Flash to cross-reference title + description against stored fields
and correct any mismatches or fill in missing data.
"""

import os
import json
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List

import google.generativeai as genai
from sqlalchemy import text
from core.database import db_session, engine
from utils.image_filter import filter_image_urls

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Configure Gemini
API_KEY = os.getenv("GEMINI_API_KEY")
if API_KEY:
    genai.configure(api_key=API_KEY)

# ============================================================
# Validation Prompt
# ============================================================

VALIDATION_PROMPT = """Eres un experto en bienes raíces de República Dominicana. Analiza este listing y extrae/corrige los datos estructurados.

<listing>
Título: {title}
Descripción: {description}
Precio almacenado: {price} {currency}
Tipo almacenado: listing_type={listing_type}, property_type={property_type}
Datos almacenados: habitaciones={bedrooms}, baños={bathrooms}, m²={construction_size}, terreno={lot_size}, parqueos={parking_spots}
Características almacenadas: {features}
</listing>

INSTRUCCIONES:
1. Extrae los valores correctos del título y descripción
2. Si un campo está almacenado pero es incorrecto según la descripción, corrígelo
3. Si un campo está vacío/null pero la información está en la descripción, llénalo
4. Si no hay suficiente información para un campo, pon null
5. Limpia la descripción: quita HTML, emojis, texto repetido, información del agente
6. Extrae las características como array de strings cortos y útiles

Responde SOLO con JSON válido (sin markdown):

{{
  "bedrooms": number o null,
  "bathrooms": number o null,
  "construction_size": number o null (en m²),
  "lot_size": number o null (en m²),
  "parking_spots": number o null,
  "price": number o null,
  "price_currency": "USD" o "DOP",
  "listing_type": "sale" o "rent",
  "property_type": "apartamento" | "casa" | "villa" | "penthouse" | "terreno" | "comercial" | "oficina" | "otro",
  "description_clean": string (descripción limpia, máximo 500 caracteres, español),
  "features": ["feature1", "feature2", ...] (máximo 15 features relevantes),
  "data_quality": "good" | "partial" | "poor" (calidad general de los datos)
}}"""


def validate_property_with_ai(property_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Send a property to Gemini for validation and correction.
    Returns corrected data dict or None on failure.
    """
    if not API_KEY:
        logger.warning("GEMINI_API_KEY not configured")
        return None

    try:
        prompt = VALIDATION_PROMPT.format(
            title=property_data.get('title', 'N/A'),
            description=(property_data.get('description') or 'N/A')[:2000],
            price=property_data.get('price', 'N/A'),
            currency=property_data.get('price_currency', 'N/A'),
            listing_type=property_data.get('listing_type', 'N/A'),
            property_type=property_data.get('property_type', 'N/A'),
            bedrooms=property_data.get('bedrooms', 'null'),
            bathrooms=property_data.get('bathrooms', 'null'),
            construction_size=property_data.get('construction_size', 'null'),
            lot_size=property_data.get('lot_size', 'null'),
            parking_spots=property_data.get('parking_spots', 'null'),
            features=property_data.get('features_json', 'null'),
        )

        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0,
                "max_output_tokens": 600,
            }
        )

        response_text = response.text.strip()

        # Strip markdown wrappers
        if '```json' in response_text:
            response_text = response_text.split('```json')[1].split('```')[0].strip()
        elif '```' in response_text:
            response_text = response_text.split('```')[1].split('```')[0].strip()

        return json.loads(response_text)

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error for property {property_data.get('id')}: {e}")
        return None
    except Exception as e:
        logger.error(f"AI validation error for property {property_data.get('id')}: {e}")
        return None


def apply_corrections(prop_id: int, corrections: Dict[str, Any], conn) -> bool:
    """Apply AI-validated corrections to a property in the database."""
    try:
        # Build SET clauses and params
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

        # Listing type (PostgreSQL enum - UPPERCASE values)
        lt = corrections.get('listing_type')
        lt_map = {'sale': 'SALE', 'rent': 'RENT'}
        if lt and lt.lower() in lt_map:
            set_parts.append("listing_type = CAST(:listing_type AS listingtype)")
            params['listing_type'] = lt_map[lt.lower()]

        # Property type (PostgreSQL enum - UPPERCASE values)
        pt = corrections.get('property_type')
        pt_map = {
            'apartamento': 'APARTMENT', 'apartment': 'APARTMENT',
            'casa': 'HOUSE', 'house': 'HOUSE',
            'villa': 'VILLA',
            'penthouse': 'PENTHOUSE',
            'terreno': 'LAND', 'land': 'LAND',
            'comercial': 'COMMERCIAL', 'commercial': 'COMMERCIAL',
            'oficina': 'OFFICE', 'office': 'OFFICE',
            'otro': 'OTHER', 'other': 'OTHER',
        }
        if pt and pt.lower() in pt_map:
            set_parts.append("property_type = CAST(:property_type AS propertytype)")
            params['property_type'] = pt_map[pt.lower()]

        # Clean description
        desc = corrections.get('description_clean')
        if desc and len(desc) > 20:
            set_parts.append("description = :description")
            params['description'] = desc

        # Features
        features = corrections.get('features')
        if features and isinstance(features, list) and len(features) > 0:
            set_parts.append("features_json = :features_json")
            params['features_json'] = json.dumps(features, ensure_ascii=False)

        # Store full AI response
        set_parts.append("ai_enrichment_json = :ai_json")
        params['ai_json'] = json.dumps(corrections, ensure_ascii=False)

        # Pipeline status
        set_parts.append("data_status = :data_status")
        params['data_status'] = 'ready'
        set_parts.append("last_cleaned_at = :now")
        params['now'] = datetime.utcnow()
        set_parts.append("cleaning_error = NULL")

        sql = f"UPDATE properties SET {', '.join(set_parts)} WHERE id = :id"
        conn.execute(text(sql), params)

        return True

    except Exception as e:
        logger.error(f"Error applying corrections to {prop_id}: {e}")
        try:
            conn.execute(
                text("UPDATE properties SET data_status = :status, cleaning_error = :err WHERE id = :id"),
                {"id": prop_id, "status": "error", "err": str(e)[:500]}
            )
        except:
            pass
        return False


def run_validator(
    limit: int = 100,
    force: bool = False,
    rpm_limit: int = 14,
    source_filter: str = None
) -> Dict[str, Any]:
    """
    Run the AI validator on pending properties.
    
    Args:
        limit: Max properties to process
        force: Re-validate even if already processed
        rpm_limit: Requests per minute (14 = safe for free tier)
        source_filter: Only process properties from this source
    """
    start_time = time.time()
    delay_between_requests = 60.0 / rpm_limit

    logger.info("=" * 60)
    logger.info("🤖 AI DATA VALIDATOR")
    logger.info("=" * 60)
    logger.info(f"   Rate limit: {rpm_limit} RPM ({delay_between_requests:.1f}s between requests)")
    logger.info(f"   Max properties: {limit}")

    # Build query
    where_parts = ["status = 'available'"]
    if not force:
        where_parts.append("data_status = 'raw'")
    if source_filter:
        where_parts.append(f"source_site = '{source_filter}'")

    where_clause = " AND ".join(where_parts)

    sql = f"""
        SELECT id, title, description, price, price_currency,
               listing_type::text, property_type::text,
               bedrooms, bathrooms, construction_size, lot_size, parking_spots,
               features_json, source_site
        FROM properties
        WHERE {where_clause}
        ORDER BY scraped_at DESC
        LIMIT {limit}
    """

    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
            properties = [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        logger.error(f"Error fetching properties: {e}")
        return {"success": False, "error": str(e)}

    if not properties:
        logger.info("✅ No pending properties to validate")
        return {"success": True, "processed": 0, "corrected": 0}

    total = len(properties)
    logger.info(f"📋 Found {total} properties to validate")

    # Estimate time
    est_minutes = (total * delay_between_requests) / 60
    logger.info(f"⏱️  Estimated time: {est_minutes:.1f} minutes")

    stats = {"processed": 0, "corrected": 0, "errors": 0, "skipped": 0}

    with engine.connect() as conn:
        for i, prop in enumerate(properties, 1):
            try:
                # Mark as cleaning
                conn.execute(
                    text("UPDATE properties SET data_status = :status WHERE id = :id"),
                    {"id": prop['id'], "status": "cleaning"}
                )
                conn.commit()

                # Validate with AI
                corrections = validate_property_with_ai(prop)

                if corrections:
                    success = apply_corrections(prop['id'], corrections, conn)
                    conn.commit()

                    if success:
                        stats["corrected"] += 1
                        quality = corrections.get('data_quality', '?')
                        logger.info(
                            f"   [{i}/{total}] ✅ {prop['title'][:50]}... "
                            f"(quality={quality})"
                        )
                    else:
                        stats["errors"] += 1
                else:
                    # AI returned nothing — mark as error
                    conn.execute(
                        text("UPDATE properties SET data_status = :status, cleaning_error = :err WHERE id = :id"),
                        {"id": prop['id'], "status": "error", "err": "AI returned null"}
                    )
                    conn.commit()
                    stats["errors"] += 1
                    logger.warning(f"   [{i}/{total}] ⚠️ AI returned null for {prop['id']}")

                stats["processed"] += 1

                # Progress update every 25 properties
                if i % 25 == 0:
                    elapsed = time.time() - start_time
                    rate = i / (elapsed / 60) if elapsed > 0 else 0
                    remaining = (total - i) / rate if rate > 0 else 0
                    logger.info(f"\n   📊 Progress: {i}/{total} ({i*100//total}%) | "
                               f"{rate:.0f}/min | ~{remaining:.0f} min remaining\n")

                # Rate limiting
                if i < total:
                    time.sleep(delay_between_requests)

            except Exception as e:
                logger.error(f"   [{i}/{total}] ❌ Error processing {prop['id']}: {e}")
                stats["errors"] += 1
                try:
                    conn.execute(
                        text("UPDATE properties SET data_status = :status, cleaning_error = :err WHERE id = :id"),
                        {"id": prop['id'], "status": "error", "err": str(e)[:500]}
                    )
                    conn.commit()
                except:
                    pass

    # Final report
    total_time = time.time() - start_time

    logger.info("\n" + "=" * 60)
    logger.info("📊 VALIDATION COMPLETE")
    logger.info("=" * 60)
    logger.info(f"   Processed: {stats['processed']}")
    logger.info(f"   Corrected: {stats['corrected']}")
    logger.info(f"   Errors: {stats['errors']}")
    logger.info(f"   Duration: {total_time/60:.1f} minutes")
    if stats['processed'] > 0:
        logger.info(f"   Speed: {stats['processed']/(total_time/60):.1f} properties/min")
    logger.info("=" * 60)

    return {
        "success": True,
        **stats,
        "duration_minutes": round(total_time / 60, 2)
    }


if __name__ == "__main__":
    import argparse
    from dotenv import load_dotenv
    load_dotenv()

    # Re-configure after loading .env
    API_KEY = os.getenv("GEMINI_API_KEY")
    if API_KEY:
        genai.configure(api_key=API_KEY)

    parser = argparse.ArgumentParser(description="AI Data Validator - Validate and correct property data using Gemini")
    parser.add_argument("--limit", type=int, default=100, help="Max properties to process (default: 100)")
    parser.add_argument("--rpm", type=int, default=14, help="Requests per minute (default: 14 for free tier)")
    parser.add_argument("--force", action="store_true", help="Re-validate already processed properties")
    parser.add_argument("--source", type=str, help="Only validate properties from this source site")

    args = parser.parse_args()

    result = run_validator(
        limit=args.limit,
        force=args.force,
        rpm_limit=args.rpm,
        source_filter=args.source
    )

    if result["success"]:
        print(f"\n✅ Done! {result['corrected']}/{result['processed']} properties corrected.")
    else:
        print(f"\n❌ Failed: {result.get('error', 'Unknown error')}")
