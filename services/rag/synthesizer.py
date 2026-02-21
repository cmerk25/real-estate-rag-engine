"""
Synthesizer - Production-grade result merging and response generation.

Features:
- Structured output format
- Relevance-based merging
- Comprehensive logging
- Graceful fallbacks
"""

from typing import List, Dict, Any, Optional
import os
import google.generativeai as genai
from services.rag.rag_logger import synth_logger, log_llm_call
import time


# Configure Gemini
API_KEY = os.getenv("GEMINI_API_KEY")
if API_KEY:
    genai.configure(api_key=API_KEY)


# ============================================
# Response Generation Prompt
# ============================================

RESPONSE_PROMPT = """You are a helpful Dominican Republic real estate assistant.
Generate a concise, informative response based on the search results.

<rules>
1. Be concise - summarize key findings in 2-3 sentences max
2. Highlight: price range, location clusters, and standout features
3. If no results, suggest alternative searches (broaden location, adjust price)
4. Format prices as USD $X,XXX or RD$ X,XXX,XXX
5. Use Spanish terms for property types (apartamento, casa, etc.)
6. Never invent properties - only reference provided results
</rules>

<query>{query}</query>

<results count="{count}">
{results_summary}
</results>

<response_format>
Provide a natural language summary. If results exist, mention:
- Price range observed
- Most common locations
- Notable properties (if any stand out)
</response_format>

Your response:"""


def format_property_summary(prop: Dict[str, Any], index: int = 0) -> str:
    """Format a single property for the prompt."""
    price = prop.get('price')
    if price:
        currency = prop.get('price_currency', 'USD')
        price_str = f"${price:,.0f} {currency}" if currency == 'USD' else f"RD${price:,.0f}"
    else:
        price_str = "Price N/A"
    
    location = f"{prop.get('sector', 'N/A')}, {prop.get('city', 'N/A')}"
    beds = prop.get('bedrooms', 'N/A')
    baths = prop.get('bathrooms', 'N/A')
    title = prop.get('title', 'Property')[:50]
    
    return f"{index+1}. {title} | {price_str} | {beds}bd/{baths}ba | {location}"


def score_result_relevance(prop: Dict[str, Any], query_lower: str) -> float:
    """Score a property's relevance to the query."""
    score = 0.0
    
    # Check if location matches
    sector = (prop.get('sector') or '').lower()
    city = (prop.get('city') or '').lower()
    
    if sector and sector in query_lower:
        score += 3.0
    if city and city in query_lower:
        score += 2.0
    
    # Check if property type matches
    prop_type = (prop.get('property_type') or '').lower()
    if prop_type in query_lower:
        score += 2.0
    
    # Penalize missing price
    if not prop.get('price'):
        score -= 1.0
    
    # Boost complete listings
    if prop.get('bedrooms') and prop.get('bathrooms'):
        score += 0.5
    
    return score


def merge_results_rrf(
    sql_results: List[Dict],
    vector_results: List[Dict],
    query: str,
    k: int = 60
) -> List[Dict]:
    """
    Reciprocal Rank Fusion (RRF) for hybrid search.

    Properties found by BOTH SQL and vector search get significantly boosted.
    This is the gold standard for hybrid search merging.

    Formula: Score = 1/(k + rank_sql) + 1/(k + rank_vector)

    Args:
        sql_results: Results from text-to-SQL search
        vector_results: Results from semantic/vector search
        query: Original query (for logging)
        k: RRF constant (default 60, higher = more smoothing)

    Returns:
        Merged and ranked results (top 20)
    """
    # Build rank maps (1-indexed)
    sql_ranks = {r.get('id'): i + 1 for i, r in enumerate(sql_results) if r.get('id')}
    vector_ranks = {r.get('id'): i + 1 for i, r in enumerate(vector_results) if r.get('id')}

    # Combine all unique results
    all_results = {}
    for r in sql_results + vector_results:
        rid = r.get('id')
        if rid and rid not in all_results:
            all_results[rid] = r.copy()

    # Calculate RRF scores
    scored_results = []
    both_count = 0

    for rid, prop in all_results.items():
        # High rank (1000) for items not in a list = low score contribution
        sql_rank = sql_ranks.get(rid, 1000)
        vector_rank = vector_ranks.get(rid, 1000)

        # RRF formula
        rrf_score = (1 / (k + sql_rank)) + (1 / (k + vector_rank))

        # Track items found by both methods
        in_both = rid in sql_ranks and rid in vector_ranks
        if in_both:
            both_count += 1

        prop['_rrf_score'] = rrf_score
        prop['_in_both'] = in_both
        scored_results.append(prop)

    # Sort by RRF score descending
    scored_results.sort(key=lambda x: x['_rrf_score'], reverse=True)

    # Clean up internal scores
    for r in scored_results:
        r.pop('_rrf_score', None)
        r.pop('_in_both', None)

    synth_logger.info(
        f"RRF merge: {len(sql_results)} SQL + {len(vector_results)} vector "
        f"→ {len(scored_results)} unique ({both_count} in both)"
    )

    return scored_results[:20]


def merge_results(
    sql_results: List[Dict],
    vector_results: List[Dict],
    query: str,
    strategy: str = "rrf"
) -> List[Dict]:
    """
    Merge results from SQL and vector search.

    Strategies:
    - rrf: Reciprocal Rank Fusion (RECOMMENDED for hybrid search)
    - relevance: Score and sort by relevance to query
    - interleave: Alternate between SQL and vector results
    """
    # Use RRF by default for hybrid search
    if strategy == "rrf":
        return merge_results_rrf(sql_results, vector_results, query)

    query_lower = query.lower()

    # Deduplicate by ID
    seen_ids = set()
    all_results = []

    for r in sql_results + vector_results:
        rid = r.get('id')
        if rid and rid not in seen_ids:
            seen_ids.add(rid)
            r['_relevance_score'] = score_result_relevance(r, query_lower)
            all_results.append(r)

    if strategy == "relevance":
        # Sort by relevance score descending
        all_results.sort(key=lambda x: x.get('_relevance_score', 0), reverse=True)
    elif strategy == "interleave":
        # Alternate - but this is now secondary
        pass

    # Clean up internal score before returning
    for r in all_results:
        r.pop('_relevance_score', None)

    synth_logger.info(f"Merged {len(sql_results)} SQL + {len(vector_results)} vector → {len(all_results)} unique results")

    return all_results[:20]


@log_llm_call(synth_logger)
def generate_response(query: str, results: List[Dict[str, Any]]) -> str:
    """Generate a natural language response from search results."""
    
    # Fallback without LLM
    if not API_KEY:
        return _generate_fallback_response(query, results)
    
    try:
        results_summary = "\n".join([
            format_property_summary(r, i) for i, r in enumerate(results[:10])
        ])
        
        if not results_summary:
            results_summary = "No properties found matching the criteria."
        
        prompt = RESPONSE_PROMPT.format(
            query=query,
            count=len(results),
            results_summary=results_summary
        )
        
        model = genai.GenerativeModel('gemini-2.0-flash')
        response = model.generate_content(
            prompt, 
            generation_config={
                "temperature": 0.3,  # Lower for more consistent output
                "max_output_tokens": 300
            }
        )
        
        return response.text.strip()
        
    except Exception as e:
        synth_logger.error(f"Response generation failed: {e}")
        return _generate_fallback_response(query, results)


def _generate_fallback_response(query: str, results: List[Dict[str, Any]]) -> str:
    """Generate response without LLM."""
    if not results:
        return f"No encontré propiedades para: '{query}'. Intenta ampliar la búsqueda o ajustar los filtros."
    
    # Calculate price range
    prices = [r.get('price') for r in results if r.get('price')]
    if prices:
        min_price = min(prices)
        max_price = max(prices)
        price_range = f"${min_price:,.0f} - ${max_price:,.0f}"
    else:
        price_range = "N/A"
    
    # Get location distribution
    locations = {}
    for r in results:
        loc = r.get('sector') or r.get('city') or 'Unknown'
        locations[loc] = locations.get(loc, 0) + 1
    top_locations = sorted(locations.items(), key=lambda x: x[1], reverse=True)[:3]
    
    response = f"Encontré {len(results)} propiedades. "
    response += f"Rango de precios: {price_range}. "
    if top_locations:
        locs = ", ".join([f"{loc} ({cnt})" for loc, cnt in top_locations])
        response += f"Ubicaciones principales: {locs}."
    
    return response


def calculate_statistics(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Calculate summary statistics for search results."""
    stats = {
        "count": len(results),
        "avg_price": None,
        "min_price": None,
        "max_price": None,
        "price_currency": "USD",
        "top_locations": [],
        "property_types": {}
    }

    if not results:
        return stats

    # Price statistics
    prices = [r.get('price') for r in results if r.get('price') and r.get('price') > 0]
    if prices:
        stats["min_price"] = min(prices)
        stats["max_price"] = max(prices)
        stats["avg_price"] = sum(prices) / len(prices)

    # Location distribution
    locations = {}
    for r in results:
        loc = r.get('city') or r.get('sector') or 'Unknown'
        if loc and loc != 'Unknown':
            locations[loc] = locations.get(loc, 0) + 1
    stats["top_locations"] = sorted(locations.items(), key=lambda x: x[1], reverse=True)[:5]

    # Property type distribution
    for r in results:
        ptype = r.get('property_type')
        if ptype:
            stats["property_types"][ptype] = stats["property_types"].get(ptype, 0) + 1

    return stats


def run_rag_query(query: str) -> Dict[str, Any]:
    """
    Complete RAG pipeline: classify, search, merge, synthesize.

    IMPORTANT: For hybrid queries, SQL and Vector searches run in PARALLEL
    using threading for lower latency.
    """
    from services.rag.router import get_search_strategy, QueryType
    from services.rag.text_to_sql import search_with_sql
    from services.rag.vector_search import search_by_vibe
    import concurrent.futures

    start_time = time.time()

    # 1. Classify query
    strategy = get_search_strategy(query)
    synth_logger.info(f"Query strategy: {strategy['query_type']} (handlers: {strategy['handlers']})")

    sql_results = []
    vector_results = []

    # 2. Execute searches (PARALLEL for hybrid queries)
    handlers = strategy["handlers"]

    if len(handlers) > 1:
        # HYBRID: Run both SQL and Vector in parallel
        synth_logger.info("Running SQL + Vector searches in PARALLEL")

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = {}

            if "text_to_sql" in handlers:
                futures['sql'] = executor.submit(search_with_sql, query)

            if "vector_search" in handlers:
                futures['vector'] = executor.submit(search_by_vibe, query)

            # Collect results
            for search_type, future in futures.items():
                try:
                    result = future.result(timeout=10)  # 10 second timeout
                    if search_type == 'sql' and result["success"]:
                        sql_results = result["results"]
                        synth_logger.info(f"SQL search returned {len(sql_results)} results")
                    elif search_type == 'vector' and result["success"]:
                        vector_results = result["results"]
                        synth_logger.info(f"Vector search returned {len(vector_results)} results")
                except Exception as e:
                    synth_logger.error(f"{search_type} search failed: {e}")

    else:
        # SINGLE METHOD: Run sequentially
        if "text_to_sql" in handlers:
            sql_response = search_with_sql(query)
            if sql_response["success"]:
                sql_results = sql_response["results"]
            synth_logger.info(f"SQL search returned {len(sql_results)} results")

        if "vector_search" in handlers:
            try:
                vector_response = search_by_vibe(query)
                if vector_response["success"]:
                    vector_results = vector_response["results"]
                synth_logger.info(f"Vector search returned {len(vector_results)} results")
            except Exception as e:
                synth_logger.warning(f"Vector search failed: {e}")

    # 3. Merge results with RRF (Reciprocal Rank Fusion) - best for hybrid
    # Use RRF for hybrid queries, relevance for single-method queries
    merge_strategy = "rrf" if len(strategy["handlers"]) > 1 else "relevance"
    merged_results = merge_results(sql_results, vector_results, query, merge_strategy)

    # 4. Calculate statistics
    stats = calculate_statistics(merged_results)

    # 5. Generate response
    response_text = generate_response(query, merged_results)

    total_time = (time.time() - start_time) * 1000
    synth_logger.info(f"RAG pipeline completed in {total_time:.0f}ms")

    return {
        "query": query,
        "strategy": strategy,
        "sql_count": len(sql_results),
        "vector_count": len(vector_results),
        "total_results": len(merged_results),
        "results": merged_results[:10],
        "response": response_text,
        "statistics": stats,
        "latency_ms": round(total_time, 2)
    }
