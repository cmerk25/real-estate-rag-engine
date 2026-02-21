"""
Property Metadata Enrichment Service

Uses LLM (Gemini Flash) to extract structured features from property descriptions.
This transforms unstructured text into queryable booleans and enums.

Features Extracted:
- has_pool: bool - Pool or swimming area
- is_investment_ready: bool - Good for rental/Airbnb ("alta rentabilidad", "airbnb friendly")
- view_type: str - ocean, city, mountain, garden, none
- security_level: str - gated, doorman, cameras, basic, none
- noise_level: str - quiet, moderate, busy
- lifestyle_tags: list - family, luxury, minimalist, modern, traditional, etc.
- parking_type: str - covered, uncovered, street, none
- amenities_extracted: list - gym, pool, elevator, terrace, etc.

Cost Analysis (Gemini 1.5 Flash):
- ~$0.075 per 1M input tokens, ~$0.30 per 1M output tokens
- Average property: ~500 tokens input, ~100 tokens output
- Cost per property: ~$0.00007 (~0.007 cents)
- 50k properties: ~$3.50 total
"""

import os
import json
import time
from typing import Dict, Any, Optional, List
import google.generativeai as genai
from sqlalchemy import text
from core.database import engine

# Configure Gemini
API_KEY = os.getenv("GEMINI_API_KEY")
if API_KEY:
    genai.configure(api_key=API_KEY)


# ============================================
# LLM Extraction Prompt
# ============================================

EXTRACTION_PROMPT = """Analyze this Dominican Republic real estate listing and extract structured features.

<listing>
Title: {title}
Description: {description}
Property Type: {property_type}
Location: {sector}, {city}
Bedrooms: {bedrooms}
Bathrooms: {bathrooms}
Price: {price} {currency}
</listing>

Extract the following features from the description. Be conservative - only mark true if explicitly mentioned or strongly implied.

Return ONLY valid JSON (no markdown, no explanation):

{{
  "has_pool": boolean,
  "is_investment_ready": boolean (look for: "alta rentabilidad", "airbnb", "rental income", "investment"),
  "view_type": "ocean" | "city" | "mountain" | "garden" | "none" (look for: "vista", "view"),
  "security_level": "gated" | "doorman" | "cameras" | "basic" | "none" (look for: "seguridad", "vigilancia", "portero", "gated"),
  "noise_level": "quiet" | "moderate" | "busy" (look for: "tranquilo", "quiet", "peaceful" vs "céntrico", "busy"),
  "lifestyle_tags": array of "family" | "luxury" | "minimalist" | "modern" | "traditional" | "beach" | "urban" | "suburban" (max 3),
  "parking_type": "covered" | "uncovered" | "street" | "none" (look for: "parqueo", "parking", "garaje"),
  "amenities_extracted": array of strings (gym, elevator, terrace, balcony, garden, etc.),
  "condition": "new" | "excellent" | "good" | "needs_renovation" | "unknown"
}}"""


def extract_features_with_llm(property_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Extract structured features from a property using LLM.

    Args:
        property_data: Dict with title, description, property_type, sector, city, etc.

    Returns:
        Dict of extracted features or None if extraction fails
    """
    if not API_KEY:
        print("Warning: GEMINI_API_KEY not configured")
        return None

    try:
        # Prepare prompt
        prompt = EXTRACTION_PROMPT.format(
            title=property_data.get('title', 'N/A'),
            description=property_data.get('description', 'N/A')[:1000],  # Truncate long descriptions
            property_type=property_data.get('property_type', 'N/A'),
            sector=property_data.get('sector', 'N/A'),
            city=property_data.get('city', 'N/A'),
            bedrooms=property_data.get('bedrooms', 'N/A'),
            bathrooms=property_data.get('bathrooms', 'N/A'),
            price=property_data.get('price', 'N/A'),
            currency=property_data.get('price_currency', 'USD')
        )

        # Call LLM (using gemini-2.0-flash - same as text_to_sql.py)
        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0,  # Deterministic
                "max_output_tokens": 300,
            }
        )

        response_text = response.text.strip()

        # Extract JSON (handle markdown code blocks)
        if '```json' in response_text:
            response_text = response_text.split('```json')[1].split('```')[0].strip()
        elif '```' in response_text:
            response_text = response_text.split('```')[1].split('```')[0].strip()

        # Parse JSON
        features = json.loads(response_text)

        # Validate structure
        required_keys = [
            'has_pool', 'is_investment_ready', 'view_type',
            'security_level', 'noise_level', 'lifestyle_tags',
            'parking_type', 'amenities_extracted', 'condition'
        ]

        for key in required_keys:
            if key not in features:
                print(f"Warning: Missing key {key} in LLM response")
                features[key] = None if key not in ['lifestyle_tags', 'amenities_extracted'] else []

        return features

    except json.JSONDecodeError as e:
        print(f"JSON parse error: {e}")
        print(f"Response was: {response_text[:200]}")
        return None
    except Exception as e:
        print(f"LLM extraction error: {e}")
        return None


def enrich_property(property_id: int) -> bool:
    """
    Enrich a single property with extracted features.

    Args:
        property_id: ID of property to enrich

    Returns:
        True if successful, False otherwise
    """
    try:
        # Fetch property data
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT id, title, description, property_type, sector, city,
                       bedrooms, bathrooms, price, price_currency
                FROM properties
                WHERE id = :id
            """), {"id": property_id})

            row = result.fetchone()
            if not row:
                print(f"Property {property_id} not found")
                return False

            columns = list(result.keys())
            property_data = dict(zip(columns, row))

        # Extract features
        features = extract_features_with_llm(property_data)
        if not features:
            return False

        # Store in database
        with engine.connect() as conn:
            # Use CAST to avoid :: operator issues with pg8000
            conn.execute(text("""
                UPDATE properties
                SET features_extracted = CAST(:features AS jsonb)
                WHERE id = :id
            """), {"id": property_id, "features": json.dumps(features)})
            conn.commit()

        return True

    except Exception as e:
        print(f"Error enriching property {property_id}: {e}")
        return False


def enrich_properties_batch(
    limit: Optional[int] = None,
    force: bool = False,
    batch_size: int = 10
) -> Dict[str, Any]:
    """
    Enrich multiple properties in batches.

    Args:
        limit: Max properties to process
        force: Re-enrich properties that already have features
        batch_size: Number of properties per batch (for rate limiting)

    Returns:
        Statistics dict
    """
    start_time = time.time()

    print("=" * 60)
    print("[ENRICHMENT] Property Metadata Enrichment - Starting")
    print("=" * 60)

    # Fetch properties to enrich
    if force:
        where_clause = "WHERE 1=1"
        print(f"\n[FORCE] Force mode: Re-enriching ALL properties")
    else:
        where_clause = "WHERE features_extracted IS NULL"
        print(f"\n[INCREMENTAL] Incremental mode: Enriching properties without features")

    limit_clause = f"LIMIT {limit}" if limit else ""

    sql = f"""
        SELECT id, title, description, property_type, sector, city,
               bedrooms, bathrooms, price, price_currency
        FROM properties
        {where_clause}
        AND status = 'available'
        AND description IS NOT NULL
        AND description != ''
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
        print(f"[ERROR] Error fetching properties: {e}")
        return {"success": False, "error": str(e)}

    if not properties:
        print("[OK] All properties already enriched!")
        return {
            "success": True,
            "total_processed": 0,
            "total_enriched": 0,
            "duration_seconds": 0
        }

    print(f"   Found {len(properties)} properties to enrich")

    # Process in batches with rate limiting
    total_enriched = 0
    total_errors = 0

    for batch_start in range(0, len(properties), batch_size):
        batch_end = min(batch_start + batch_size, len(properties))
        batch = properties[batch_start:batch_end]

        print(f"\n[BATCH] Processing batch {batch_start // batch_size + 1} "
              f"(properties {batch_start + 1}-{batch_end} of {len(properties)})")

        for i, prop in enumerate(batch):
            print(f"   [{batch_start + i + 1}/{len(properties)}] Enriching property {prop['id']}...")

            # Extract features
            features = extract_features_with_llm(prop)

            if features:
                # Store in database
                try:
                    with engine.connect() as conn:
                        # Use CAST to avoid :: operator issues with pg8000
                        conn.execute(text("""
                            UPDATE properties
                            SET features_extracted = CAST(:features AS jsonb)
                            WHERE id = :id
                        """), {"id": prop['id'], "features": json.dumps(features)})
                        conn.commit()

                    total_enriched += 1
                    print(f"      [OK] Extracted: pool={features.get('has_pool')}, "
                          f"investment={features.get('is_investment_ready')}, "
                          f"view={features.get('view_type')}")
                except Exception as e:
                    print(f"      [ERROR] Database error: {e}")
                    total_errors += 1
            else:
                print(f"      [ERROR] Extraction failed")
                total_errors += 1

            # Rate limiting (Gemini has 15 RPM limit on free tier)
            time.sleep(0.5)  # 2 requests per second = 120 RPM (well under limit)

    # Final report
    total_time = time.time() - start_time

    print("\n" + "=" * 60)
    print("[OK] Enrichment Complete!")
    print("=" * 60)
    print(f"Total processed: {len(properties)}")
    print(f"Successfully enriched: {total_enriched}")
    print(f"Errors: {total_errors}")
    print(f"Duration: {total_time:.2f}s")
    print(f"Average speed: {total_enriched/(total_time/60):.1f} properties/min")
    print("=" * 60)

    return {
        "success": True,
        "total_processed": len(properties),
        "total_enriched": total_enriched,
        "total_errors": total_errors,
        "duration_seconds": round(total_time, 2),
        "properties_per_minute": round(total_enriched / (total_time / 60), 2) if total_time > 0 else 0
    }


def verify_enrichment(sample_size: int = 10):
    """Verify that enrichment is working correctly."""
    print("\n[VERIFY] Verifying enrichment...")

    try:
        with engine.connect() as conn:
            # Count total enriched
            result = conn.execute(text("""
                SELECT COUNT(*) as total,
                       COUNT(features_extracted) as with_features
                FROM properties
                WHERE status = 'available'
            """))
            row = result.fetchone()
            total = row[0]
            with_features = row[1]

            print(f"   Properties with features: {with_features}/{total} "
                  f"({100*with_features/total:.1f}%)")

            # Sample some enriched properties
            result = conn.execute(text(f"""
                SELECT id, title, features_extracted
                FROM properties
                WHERE features_extracted IS NOT NULL
                LIMIT {sample_size}
            """))

            print(f"\n   Sample enriched properties:")
            for row in result:
                title_preview = row[1][:40] if row[1] else "N/A"
                features = row[2] if row[2] else {}
                print(f"     - Property {row[0]}: {title_preview}...")
                print(f"       Features: pool={features.get('has_pool')}, "
                      f"investment={features.get('is_investment_ready')}, "
                      f"view={features.get('view_type')}")

    except Exception as e:
        print(f"   [ERROR] Verification error: {e}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract structured metadata from property descriptions")
    parser.add_argument("--limit", type=int, help="Maximum number of properties to process")
    parser.add_argument("--force", action="store_true", help="Re-enrich all properties")
    parser.add_argument("--batch-size", type=int, default=10, help="Batch size (default: 10)")
    parser.add_argument("--verify", action="store_true", help="Only verify existing enrichment")
    parser.add_argument("--property-id", type=int, help="Enrich a single property by ID")

    args = parser.parse_args()

    if args.verify:
        verify_enrichment(sample_size=20)
    elif args.property_id:
        print(f"Enriching property {args.property_id}...")
        success = enrich_property(args.property_id)
        if success:
            print("[OK] Property enriched successfully")
        else:
            print("[ERROR] Enrichment failed")
    else:
        result = enrich_properties_batch(
            limit=args.limit,
            force=args.force,
            batch_size=args.batch_size
        )

        if result["success"] and result["total_enriched"] > 0:
            verify_enrichment(sample_size=10)
