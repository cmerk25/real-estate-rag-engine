"""
Groq AI Property Validator
===========================
Alternative AI validator using Groq for faster inference (lower latency).

Cost comparison (per 19,257 properties):
- Gemini Free: $0 (14 RPM limit, ~24-30 hours)
- Groq llama-3.1-8b: ~$1.50 (very fast, ~4-6 hours)
- Groq llama-3.3-70b: ~$12 (faster + better quality)

Usage:
    from services.janitor.groq_validator import validate_property_with_groq
    validated = validate_property_with_groq(property_data, api_key="gsk_...")
"""
import json
import logging
from typing import Dict, Any, Optional
from groq import Groq

logger = logging.getLogger(__name__)

# Same validation prompt as Gemini validator
VALIDATION_PROMPT = """Analyze this Dominican Republic real estate property and extract/correct data.

Property Data:
{property_json}

Tasks:
1. Extract missing bedrooms/bathrooms from title/description
2. Validate price and currency (USD or DOP)
3. Classify property_type (APARTMENT, HOUSE, VILLA, TOWNHOUSE, PENTHOUSE, STUDIO, LAND, COMMERCIAL, OFFICE)
4. Classify listing_type (SALE or RENT)
5. Clean description (remove HTML, emojis, agent contact info)
6. Extract features array (pool, gym, security, parking, etc.)
7. Validate location (city/sector)

Return ONLY valid JSON:
{{
  "bedrooms": <int or null>,
  "bathrooms": <float or null>,
  "construction_size": <int or null>,
  "lot_size": <int or null>,
  "parking_spots": <int or null>,
  "price": <int>,
  "price_currency": "USD" or "DOP",
  "listing_type": "SALE" or "RENT",
  "property_type": "<type>",
  "description": "<cleaned text>",
  "features": ["feature1", "feature2"],
  "city": "<city name>",
  "sector": "<sector name>",
  "data_quality": "good" or "partial" or "poor"
}}"""


def validate_property_with_groq(
    property_data: Dict[str, Any],
    api_key: str,
    model: str = "llama-3.1-8b-instant"
) -> Optional[Dict[str, Any]]:
    """
    Validate and enrich property data using Groq AI.

    Args:
        property_data: Raw property data from scraper
        api_key: Groq API key
        model: Groq model to use
            - "llama-3.1-8b-instant" (fastest, cheapest: $0.05/M input)
            - "llama-3.3-70b-versatile" (better quality: $0.59/M input)
            - "mixtral-8x7b-32768" (balanced: $0.24/M input)

    Returns:
        Validated property data or None if validation fails
    """
    try:
        client = Groq(api_key=api_key)

        # Prepare property JSON for prompt (truncate description to save tokens)
        desc = (property_data.get('description') or '')[:1500]
        property_json = json.dumps({
            'title': property_data.get('title', ''),
            'description': desc,
            'price': property_data.get('price'),
            'price_currency': property_data.get('price_currency'),
            'bedrooms': property_data.get('bedrooms'),
            'bathrooms': property_data.get('bathrooms'),
            'construction_size': property_data.get('construction_size'),
            'lot_size': property_data.get('lot_size'),
            'property_type': property_data.get('property_type'),
            'listing_type': property_data.get('listing_type'),
            'city': property_data.get('city'),
            'sector': property_data.get('sector'),
        }, indent=2, ensure_ascii=False)

        # Call Groq API with JSON mode for reliable parsing
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a real estate data expert for Dominican Republic. Extract and validate property data accurately. Return ONLY valid JSON."
                },
                {
                    "role": "user",
                    "content": VALIDATION_PROMPT.format(property_json=property_json)
                }
            ],
            temperature=0.1,
            max_tokens=1024,
            top_p=1,
            stream=False,
            response_format={"type": "json_object"}
        )

        # Parse response
        response_text = (completion.choices[0].message.content or "").strip()

        if not response_text:
            logger.error("Groq returned empty response")
            return None

        # Extract JSON from response (handle markdown code blocks)
        if '```json' in response_text:
            response_text = response_text.split('```json')[1].split('```')[0].strip()
        elif '```' in response_text:
            response_text = response_text.split('```')[1].split('```')[0].strip()

        validated_data = json.loads(response_text)

        # Merge with original data (keep original if AI didn't provide)
        result = property_data.copy()
        result.update({k: v for k, v in validated_data.items() if v is not None})

        # Add AI enrichment metadata
        result['ai_enrichment_json'] = json.dumps({
            'provider': 'groq',
            'model': model,
            'prompt_tokens': completion.usage.prompt_tokens,
            'completion_tokens': completion.usage.completion_tokens,
            'total_tokens': completion.usage.total_tokens,
            'validated_fields': list(validated_data.keys())
        })

        return result

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse Groq response as JSON: {e}")
        logger.debug(f"Response was: {response_text[:500]}")
        return None
    except Exception as e:
        logger.error(f"Groq validation failed: {e}")
        return None


def estimate_groq_cost(num_properties: int, model: str = "llama-3.1-8b-instant") -> Dict[str, float]:
    """
    Estimate cost for validating properties with Groq.

    Args:
        num_properties: Number of properties to validate
        model: Groq model name

    Returns:
        Dict with cost breakdown
    """
    # Average tokens per property (estimated from testing)
    avg_input_tokens = 700
    avg_output_tokens = 200

    total_input_tokens = num_properties * avg_input_tokens
    total_output_tokens = num_properties * avg_output_tokens

    # Groq pricing (per 1M tokens)
    pricing = {
        "llama-3.1-8b-instant": {"input": 0.05, "output": 0.08},
        "llama-3.3-70b-versatile": {"input": 0.59, "output": 0.79},
        "mixtral-8x7b-32768": {"input": 0.24, "output": 0.24},
    }

    model_pricing = pricing.get(model, {"input": 0.24, "output": 0.24})

    input_cost = (total_input_tokens / 1_000_000) * model_pricing["input"]
    output_cost = (total_output_tokens / 1_000_000) * model_pricing["output"]
    total_cost = input_cost + output_cost

    return {
        "num_properties": num_properties,
        "model": model,
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "input_cost_usd": round(input_cost, 2),
        "output_cost_usd": round(output_cost, 2),
        "total_cost_usd": round(total_cost, 2),
        "cost_per_property_cents": round((total_cost / num_properties) * 100, 3)
    }


if __name__ == "__main__":
    # Test cost estimation
    print("Groq Cost Estimates for 19,257 properties:")
    print("=" * 60)

    for model in ["llama-3.1-8b-instant", "mixtral-8x7b-32768", "llama-3.3-70b-versatile"]:
        cost = estimate_groq_cost(19257, model)
        print(f"\n{model}:")
        print(f"  Input:  {cost['input_tokens']:,} tokens = ${cost['input_cost_usd']}")
        print(f"  Output: {cost['output_tokens']:,} tokens = ${cost['output_cost_usd']}")
        print(f"  Total:  ${cost['total_cost_usd']} (${cost['cost_per_property_cents']:.3f}¢ per property)")

    print("\n" + "=" * 60)
    print("Recommended: llama-3.1-8b-instant (fastest + cheapest)")
