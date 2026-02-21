"""
Query Router - Production-grade query classification.

Features:
- Negation handling ("NOT in Piantini")
- Calibrated confidence scoring
- Structured logging
- Context-aware keyword matching
"""

import re
from typing import Literal, Tuple, List, Set
from enum import Enum
from services.rag.rag_logger import router_logger


class QueryType(Enum):
    SQL = "sql"           # Structured query (price, bedrooms, location filters)
    SEMANTIC = "semantic" # Vibe-based ("cozy", "modern", "family-friendly")
    HYBRID = "hybrid"     # Both structured + semantic


# ============================================
# Keyword Configuration
# ============================================

# Keywords that indicate structured/SQL query
SQL_KEYWORDS = {
    # Price
    "price", "precio", "bajo", "under", "menos", "mayor", "over", "más", "entre", "between",
    # Rooms
    "habitacion", "habitaciones", "bedroom", "bedrooms", "cuarto", "cuartos",
    "baño", "baños", "bathroom", "bathrooms", "parking", "parqueo",
    # Size
    "metro", "metros", "m2", "mt2", "grande", "pequeño",
    # Property types
    "apartment", "apartamento", "casa", "house", "villa", "penthouse", "terreno",
    "land", "comercial", "commercial", "oficina", "office", "local",
    # Transaction
    "venta", "sale", "alquiler", "rent", "renta",
    # Known locations - individual words for matching
    "piantini", "naco", "evaristo", "gazcue", "serrallés", "serralles",
    "santiago", "bavaro", "bávaro", "samana", "samaná", "cabarete", "sosua",
    "esperilla", "cacicazgos", "paraiso", "paraíso", "ensanche", "ozama",
    "arroyo", "hondo", "mirador", "vergel", "jardines", "altos",
    # Multi-word locations - add each word
    "punta", "cana", "santo", "domingo", "puerto", "plata", "bella", "vista",
    "la", "romana", "juan", "dolio", "cap", "costa",
    # Currency
    "usd", "dop", "dolares", "pesos", "dollars"
}

# Location phrases to detect (checked separately from word matching)
LOCATION_PHRASES = [
    "punta cana", "santo domingo", "puerto plata", "bella vista", "la romana",
    "juan dolio", "cap cana", "costa cana", "la esperilla", "los cacicazgos",
    "arroyo hondo", "altos de arroyo", "mirador norte", "mirador sur",
]

# Keywords that indicate semantic/vibe query
SEMANTIC_KEYWORDS = {
    # Vibes
    "cozy", "acogedor", "moderno", "modern", "lujo", "luxury", "lujoso",
    "amplio", "spacious", "familiar", "family", "tranquilo", "quiet", "peaceful",
    # Features
    "vista", "view", "panoramic", "panorámica", "natural", "luz", "light", "luminoso",
    "privado", "private", "seguro", "safe", "secure", "céntrico", "central",
    # Style
    "nuevo", "new", "renovado", "renovated", "elegante", "elegant", "minimalista",
    "contemporáneo", "contemporary", "tropical", "rústico", "rustic",
    # Amenities (vibe-based)
    "pool", "piscina", "gym", "gimnasio", "jacuzzi", "terraza", "terrace", "jardín", "garden"
}

# Negation patterns
NEGATION_PATTERNS = [
    r'\bno\s+en\b',      # "no en Piantini"
    r'\bnot\s+in\b',     # "not in Naco"
    r'\bsin\b',          # "sin piscina"
    r'\bwithout\b',      # "without pool"
    r'\bexcluir\b',      # "excluir Gazcue"
    r'\bexclude\b',      # "exclude"
    r'\bexcepto\b',      # "excepto"
    r'\bexcept\b',
]


def detect_negations(query: str) -> List[str]:
    """Detect negation patterns in query."""
    query_lower = query.lower()
    found = []
    for pattern in NEGATION_PATTERNS:
        if re.search(pattern, query_lower):
            found.append(pattern)
    return found


def extract_query_features(query: str) -> dict:
    """Extract features from query for classification."""
    query_lower = query.lower()
    words = set(re.findall(r'[\w]+', query_lower))

    # Check for location phrases (multi-word locations)
    location_matches = []
    for phrase in LOCATION_PHRASES:
        if phrase in query_lower:
            location_matches.append(phrase)

    # Get keyword matches
    sql_matches = words.intersection(SQL_KEYWORDS)

    # Add location phrase matches to SQL keywords (boost score)
    if location_matches:
        sql_matches = sql_matches.union(set(location_matches))

    features = {
        "sql_keywords": sql_matches,
        "semantic_keywords": words.intersection(SEMANTIC_KEYWORDS),
        "has_price_pattern": bool(re.search(r'\$[\d,]+|[\d,]+k|[\d,]+\s*(usd|dop|dolares|pesos)', query_lower)),
        "has_room_pattern": bool(re.search(r'\d+\s*(hab|bed|baño|bath|parking|cuarto)', query_lower)),
        "has_negations": detect_negations(query),
        "has_question_mark": "?" in query,
        "has_location": len(location_matches) > 0,
        "word_count": len(words),
    }

    return features


def classify_query(query: str) -> Tuple[QueryType, float, dict]:
    """
    Classify a user query to determine the best search strategy.

    Returns:
        Tuple of (QueryType, confidence score 0-1, features dict)
    """
    features = extract_query_features(query)

    sql_score = len(features["sql_keywords"])
    semantic_score = len(features["semantic_keywords"])

    # Boost SQL score for explicit patterns
    if features["has_price_pattern"]:
        sql_score += 3
    if features["has_room_pattern"]:
        sql_score += 2

    # IMPORTANT: If a location is detected, use SQL only (not hybrid)
    # Location queries should be filtered precisely, not mixed with semantic results
    if features.get("has_location"):
        sql_score += 5  # Strong boost to force SQL classification

    # Negations make queries more complex (hybrid)
    has_negation = len(features["has_negations"]) > 0

    total = sql_score + semantic_score
    if total == 0:
        # Default to semantic for ambiguous queries
        return QueryType.SEMANTIC, 0.5, features
    
    sql_ratio = sql_score / total
    
    # Determine type and confidence
    if has_negation:
        # Negations require hybrid approach
        query_type = QueryType.HYBRID
        confidence = 0.7
    elif sql_ratio > 0.75:
        query_type = QueryType.SQL
        confidence = min(0.95, 0.6 + (sql_ratio - 0.75) * 2)
    elif sql_ratio < 0.25:
        query_type = QueryType.SEMANTIC
        confidence = min(0.95, 0.6 + (0.25 - sql_ratio) * 2)
    else:
        query_type = QueryType.HYBRID
        confidence = 0.5 + (0.5 - abs(sql_ratio - 0.5))
    
    return query_type, round(confidence, 2), features


def get_search_strategy(query: str) -> dict:
    """
    Get the recommended search strategy for a query.
    
    Returns:
        Dict with query_type, confidence, features, and recommended handlers
    """
    query_type, confidence, features = classify_query(query)
    
    strategy = {
        "query": query,
        "query_type": query_type.value,
        "confidence": confidence,
        "features": {
            "sql_keywords": list(features["sql_keywords"]),
            "semantic_keywords": list(features["semantic_keywords"]),
            "has_price": features["has_price_pattern"],
            "has_rooms": features["has_room_pattern"],
            "has_negations": features["has_negations"],
        },
        "handlers": []
    }
    
    if query_type == QueryType.SQL:
        strategy["handlers"] = ["text_to_sql"]
    elif query_type == QueryType.SEMANTIC:
        strategy["handlers"] = ["vector_search"]
    else:
        strategy["handlers"] = ["text_to_sql", "vector_search"]
        strategy["merge_strategy"] = "interleave"
    
    # Log the classification
    router_logger.info(
        f"Query classified as {query_type.value} (confidence: {confidence}) - "
        f"SQL keywords: {len(features['sql_keywords'])}, "
        f"Semantic: {len(features['semantic_keywords'])}"
    )
    
    return strategy


# Quick test
if __name__ == "__main__":
    test_queries = [
        "Apartamento en Piantini menos de $200,000",
        "3 habitaciones en Naco",
        "Modern apartment with pool and great views",
        "Casa amplia y luminosa para familia",
        "2 bed apartment under $150k in Santo Domingo with modern vibe",
        "Casas en Santo Domingo pero NO en Gazcue",  # Negation test
        "Apartment not in Piantini",  # Negation test
    ]
    
    print("Query Classification Tests (Production):")
    print("=" * 70)
    for q in test_queries:
        strategy = get_search_strategy(q)
        print(f"\n📝 Query: {q}")
        print(f"   Type: {strategy['query_type']} (confidence: {strategy['confidence']})")
        print(f"   Handlers: {strategy['handlers']}")
        if strategy['features']['has_negations']:
            print(f"   ⚠️  Negations detected: {strategy['features']['has_negations']}")
