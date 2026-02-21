"""
Chat API endpoint - Process natural language queries through RAG pipeline.
"""

import sys
import uuid
from fastapi import APIRouter, HTTPException
from typing import Dict, List

sys.path.insert(0, '.')

from api.schemas.chat import ChatRequest, ChatResponse, PropertyCard, SearchStatistics


router = APIRouter()

# Simple in-memory session storage
# For production, use Redis or database
sessions: Dict[str, List[dict]] = {}


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Process a chat message through the RAG pipeline.

    Supports:
    - Structured queries: "Apartments in Piantini under $200k"
    - Semantic queries: "Modern apartment with ocean views"
    - Hybrid queries: "Luxury 3 bed in Naco with pool"
    """
    # Generate or use existing session ID
    session_id = request.session_id or str(uuid.uuid4())

    # Initialize session if needed
    if session_id not in sessions:
        sessions[session_id] = []

    try:
        # Import here to avoid circular imports and allow lazy loading
        from services.rag.synthesizer import run_rag_query

        # Run RAG query
        result = run_rag_query(request.message)

        # Convert results to PropertyCard objects
        properties = []
        for prop in result.get("results", [])[:10]:
            properties.append(PropertyCard(
                id=prop.get("id", 0),
                title=(prop.get("title") or "Property")[:60],
                price=prop.get("price"),
                price_currency=prop.get("price_currency", "USD"),
                sector=prop.get("sector"),
                city=prop.get("city"),
                bedrooms=prop.get("bedrooms"),
                bathrooms=prop.get("bathrooms"),
                half_bathrooms=prop.get("half_bathrooms"),
                source_url=prop.get("source_url")
            ))

        # Store in session history
        sessions[session_id].append({
            "role": "user",
            "content": request.message
        })
        sessions[session_id].append({
            "role": "assistant",
            "content": result.get("response", ""),
            "properties_count": len(properties)
        })

        # Limit session history to last 20 messages
        if len(sessions[session_id]) > 20:
            sessions[session_id] = sessions[session_id][-20:]

        # Build statistics object
        stats_data = result.get("statistics", {})
        statistics = SearchStatistics(
            count=stats_data.get("count", 0),
            avg_price=stats_data.get("avg_price"),
            min_price=stats_data.get("min_price"),
            max_price=stats_data.get("max_price"),
            price_currency=stats_data.get("price_currency", "USD"),
            top_locations=stats_data.get("top_locations", []),
            property_types=stats_data.get("property_types", {})
        )

        return ChatResponse(
            response=result.get("response", "No response generated"),
            properties=properties,
            query_type=result.get("strategy", {}).get("query_type", "unknown"),
            total_results=result.get("total_results", 0),
            session_id=session_id,
            latency_ms=result.get("latency_ms"),
            statistics=statistics
        )

    except Exception as e:
        # Log error but don't expose internals
        print(f"Chat error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Error processing your request. Please try again."
        )


@router.get("/chat/history/{session_id}")
async def get_chat_history(session_id: str):
    """
    Get chat history for a session.

    Returns list of messages with roles (user/assistant).
    """
    if session_id not in sessions:
        return {"messages": [], "session_id": session_id}

    return {
        "messages": sessions[session_id],
        "session_id": session_id
    }


@router.delete("/chat/history/{session_id}")
async def clear_chat_history(session_id: str):
    """Clear chat history for a session."""
    if session_id in sessions:
        del sessions[session_id]
    return {"status": "cleared", "session_id": session_id}
