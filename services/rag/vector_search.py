"""
Vector Search - Semantic search with pgvector (when available).

Architecture:
- Uses pgvector for embedding similarity search when installed
- Falls back to keyword-based search otherwise
- Ready for future pgvector integration

To enable pgvector:
1. Install: sudo apt install postgresql-XX-pgvector
2. Enable: CREATE EXTENSION vector;
3. Add embedding column: ALTER TABLE properties ADD COLUMN embedding vector(384);
4. Generate embeddings: python -m services.rag.generate_embeddings
"""

import os
import re
from typing import List, Dict, Any, Optional
from sqlalchemy import text
from core.database import engine
from services.rag.rag_logger import synth_logger


# Check if pgvector is available
def check_pgvector_available() -> bool:
    """Check if pgvector extension is installed."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(
                "SELECT * FROM pg_extension WHERE extname = 'vector'"
            ))
            return len(result.fetchall()) > 0
    except:
        return False


PGVECTOR_AVAILABLE = check_pgvector_available()


# ============================================
# Semantic Keywords for Fallback Search
# ============================================

VIBE_KEYWORDS = {
    # Modern/Contemporary
    "modern": ["moderno", "contemporáneo", "nuevo", "renovado", "updated"],
    "moderno": ["modern", "contemporáneo", "nuevo", "renovado"],
    
    # Luxury
    "luxury": ["lujo", "lujoso", "premium", "exclusivo", "high-end"],
    "lujo": ["luxury", "lujoso", "premium", "exclusivo"],
    
    # Cozy/Comfort
    "cozy": ["acogedor", "cómodo", "confortable", "warm", "homey"],
    "acogedor": ["cozy", "cómodo", "confortable"],
    
    # Spacious
    "spacious": ["amplio", "espacioso", "grande", "roomy"],
    "amplio": ["spacious", "espacioso", "grande"],
    
    # Views
    "view": ["vista", "panoramic", "panorámica", "ocean", "city"],
    "vista": ["view", "panoramic", "panorámica"],
    
    # Quiet/Peaceful
    "quiet": ["tranquilo", "peaceful", "sereno", "calm"],
    "tranquilo": ["quiet", "peaceful", "sereno"],
    
    # Family
    "family": ["familiar", "familia", "kids", "niños"],
    "familiar": ["family", "familia"],
    
    # Pool/Amenities
    "pool": ["piscina", "swimming", "alberca"],
    "piscina": ["pool", "swimming"],
    
    # Central/Location
    "central": ["céntrico", "downtown", "centro"],
    "céntrico": ["central", "downtown", "centro"],
}


def expand_query_keywords(query: str) -> List[str]:
    """Expand query with synonyms and related terms."""
    query_lower = query.lower()
    words = set(re.findall(r'\w+', query_lower))
    
    expanded = set(words)
    for word in words:
        if word in VIBE_KEYWORDS:
            expanded.update(VIBE_KEYWORDS[word])
    
    return list(expanded)


def keyword_search(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """
    Fallback keyword-based search when pgvector not available.
    Searches title and description for semantic keywords.
    """
    keywords = expand_query_keywords(query)
    
    if not keywords:
        return []
    
    # Build search conditions
    conditions = []
    for kw in keywords[:5]:  # Limit to 5 keywords
        conditions.append(f"(title ILIKE '%{kw}%' OR description ILIKE '%{kw}%')")
    
    where_clause = " OR ".join(conditions)
    
    sql = f"""
        SELECT id, title, price, price_currency, sector, city, 
               bedrooms, bathrooms, source_url, description
        FROM properties 
        WHERE ({where_clause})
        AND status = 'available'
        ORDER BY scraped_at DESC
        LIMIT {limit}
    """
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
            
            return [dict(zip(columns, row)) for row in rows]
    except Exception as e:
        synth_logger.error(f"Keyword search error: {e}")
        return []


def vector_search(
    query: str,
    limit: int = 20,
    filters: Optional[Dict[str, Any]] = None,
    similarity_threshold: float = 0.0
) -> List[Dict[str, Any]]:
    """
    pgvector-based semantic search using cosine similarity with optional pre-filtering.

    Pre-filtering applies SQL constraints BEFORE vector search for efficiency.
    This is critical for queries like "Luxury apartments in Piantini under $1M"
    where SQL filters (location, price) should narrow candidates before semantic matching.

    Args:
        query: Natural language search query
        limit: Max results to return
        filters: Optional SQL filters dict, e.g.:
            {
                "price_max": 1000000,
                "price_min": 200000,
                "sector": "Piantini",
                "bedrooms_min": 2,
                "has_pool": True  # From features_extracted JSONB
            }
        similarity_threshold: Minimum similarity score (0-1, default 0)

    Returns:
        List of property dicts sorted by similarity
    """
    if not PGVECTOR_AVAILABLE:
        synth_logger.warning("pgvector not available, using keyword fallback")
        return keyword_search(query, limit)

    try:
        # Import embedding service
        from services.rag.embeddings import generate_embedding, embedding_to_pgvector_string

        # Generate embedding for the query
        synth_logger.info(f"Generating embedding for query: {query[:50]}...")
        query_embedding = generate_embedding(query)
        embedding_str = embedding_to_pgvector_string(query_embedding)

        # Build WHERE clause with optional filters
        where_conditions = [
            "embedding IS NOT NULL",
            "status = 'available'"
        ]
        params = {
            "query_embedding": embedding_str,
            "limit": limit
        }

        # Apply pre-filters if provided
        if filters:
            if "price_max" in filters:
                where_conditions.append("price <= :price_max")
                params["price_max"] = filters["price_max"]

            if "price_min" in filters:
                where_conditions.append("price >= :price_min")
                params["price_min"] = filters["price_min"]

            if "sector" in filters:
                where_conditions.append("sector ILIKE :sector")
                params["sector"] = f"%{filters['sector']}%"

            if "city" in filters:
                where_conditions.append("city ILIKE :city")
                params["city"] = f"%{filters['city']}%"

            if "bedrooms_min" in filters:
                where_conditions.append("bedrooms >= :bedrooms_min")
                params["bedrooms_min"] = filters["bedrooms_min"]

            if "bedrooms_max" in filters:
                where_conditions.append("bedrooms <= :bedrooms_max")
                params["bedrooms_max"] = filters["bedrooms_max"]

            # JSONB filters (from features_extracted)
            if "has_pool" in filters:
                where_conditions.append("features_extracted->>'has_pool' = :has_pool")
                params["has_pool"] = 'true' if filters["has_pool"] else 'false'

            if "is_investment_ready" in filters:
                where_conditions.append("features_extracted->>'is_investment_ready' = :is_investment_ready")
                params["is_investment_ready"] = 'true' if filters["is_investment_ready"] else 'false'

            if "view_type" in filters:
                where_conditions.append("features_extracted->>'view_type' = :view_type")
                params["view_type"] = filters["view_type"]

        where_clause = " AND ".join(where_conditions)

        # Similarity threshold filter
        if similarity_threshold > 0:
            having_clause = f"HAVING (1 - (embedding <=> :query_embedding::vector)) >= {similarity_threshold}"
        else:
            having_clause = ""

        # Semantic search using cosine similarity with pre-filtering
        sql = f"""
            SELECT id, title, price, price_currency, sector, city,
                   bedrooms, bathrooms, source_url, description,
                   1 - (embedding <=> :query_embedding::vector) as similarity
            FROM properties
            WHERE {where_clause}
            {having_clause}
            ORDER BY embedding <=> :query_embedding::vector
            LIMIT :limit
        """

        with engine.connect() as conn:
            result = conn.execute(text(sql), params)
            columns = list(result.keys())
            rows = result.fetchall()

            results = [dict(zip(columns, row)) for row in rows]

            filter_info = f" with {len(filters)} filters" if filters else ""
            synth_logger.info(
                f"pgvector search{filter_info} found {len(results)} results "
                f"(top similarity: {results[0]['similarity']:.3f if results else 0})"
            )
            return results

    except ImportError as e:
        synth_logger.error(f"Embedding service not available: {e}")
        return keyword_search(query, limit)
    except Exception as e:
        synth_logger.error(f"pgvector search error: {e}")
        return keyword_search(query, limit)


def search_by_vibe(
    query: str,
    limit: int = 20,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Main entry point for semantic/vibe-based search.
    Uses pgvector if available, otherwise keyword fallback.

    Args:
        query: Natural language search query
        limit: Max results to return
        filters: Optional pre-filters (price, location, features)

    Returns:
        Dict with success, query, method, results, count
    """
    results = vector_search(query, limit, filters=filters)

    return {
        "success": len(results) > 0,
        "query": query,
        "method": "pgvector" if PGVECTOR_AVAILABLE else "keyword",
        "filters_applied": filters if filters else {},
        "results": results,
        "count": len(results)
    }


# ============================================
# Future: Embedding Generation
# ============================================

def generate_embeddings_for_properties():
    """
    Generate embeddings for all properties.
    Run this after installing pgvector and adding embedding column.
    
    Requires:
    - pip install sentence-transformers
    - ALTER TABLE properties ADD COLUMN embedding vector(384);
    """
    try:
        from sentence_transformers import SentenceTransformer
        
        model = SentenceTransformer('all-MiniLM-L6-v2')  # 384 dimensions
        
        # Get properties without embeddings
        with engine.connect() as conn:
            result = conn.execute(text(
                "SELECT id, title, description, sector, city FROM properties WHERE embedding IS NULL LIMIT 100"
            ))
            properties = result.fetchall()
        
        for prop in properties:
            # Create text for embedding
            text_to_embed = f"{prop.title} {prop.description or ''} {prop.sector or ''} {prop.city or ''}"
            
            # Generate embedding
            embedding = model.encode(text_to_embed)
            
            # Store (would need proper SQL here)
            print(f"Generated embedding for property {prop.id}")
        
        print(f"Generated embeddings for {len(properties)} properties")
        
    except ImportError:
        print("Install sentence-transformers: pip install sentence-transformers")


# Quick test
if __name__ == "__main__":
    print(f"pgvector available: {PGVECTOR_AVAILABLE}")
    
    test_queries = [
        "Modern apartment with great views",
        "Casa acogedora para familia",
        "Luxury penthouse with pool",
    ]
    
    print("\nVector Search Tests:")
    print("=" * 50)
    for q in test_queries:
        print(f"\n📝 Query: {q}")
        result = search_by_vibe(q)
        print(f"   Method: {result['method']}")
        print(f"   Results: {result['count']}")
        if result['results']:
            print(f"   Sample: {result['results'][0].get('title', 'N/A')[:50]}...")
