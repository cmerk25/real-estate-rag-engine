"""
Properties API endpoint - Get detailed property information.
Includes semantic search endpoint using pgvector.
"""

import sys
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

sys.path.insert(0, '.')

from api.schemas.chat import PropertyDetail


router = APIRouter()


# Schema for semantic search request
class SemanticSearchRequest(BaseModel):
    query: str
    filters: Optional[dict] = None
    limit: int = 10


@router.get("/properties/{property_id}", response_model=PropertyDetail)
async def get_property(property_id: int):
    """
    Get detailed information about a specific property.

    Includes full description, all images, and agent contact info.
    """
    try:
        from core.database import db_session
        from core.models import Property

        with db_session() as session:
            prop = session.query(Property).filter(Property.id == property_id).first()

            if not prop:
                raise HTTPException(status_code=404, detail="Property not found")

            # Parse image URLs from JSON
            image_urls = []
            if prop.image_urls:
                try:
                    image_urls = json.loads(prop.image_urls)
                    if isinstance(image_urls, list):
                        image_urls = image_urls[:20]  # Limit images
                except (json.JSONDecodeError, TypeError):
                    pass

            # Get agent info if available
            agent_name = None
            agent_phone = None
            if prop.agent:
                agent_name = prop.agent.name
                agent_phone = prop.agent.phone or prop.agent.mobile or prop.agent.whatsapp

            return PropertyDetail(
                id=prop.id,
                title=prop.title,
                description=prop.description,
                price=prop.price,
                price_currency=prop.price_currency or "USD",
                listing_type=prop.listing_type.value if prop.listing_type else None,
                property_type=prop.property_type.value if prop.property_type else None,
                condition=prop.condition.value if prop.condition else None,
                status=prop.status,
                address=prop.address,
                sector=prop.sector,
                city=prop.city,
                province=prop.province,
                bedrooms=prop.bedrooms,
                bathrooms=prop.bathrooms,
                half_bathrooms=prop.half_bathrooms,
                parking_spots=prop.parking_spots,
                floor_level=prop.floor_level,
                construction_size=prop.construction_size,
                lot_size=prop.lot_size,
                year_built=prop.year_built,
                source_url=prop.source_url,
                main_image_url=prop.main_image_url,
                image_urls=image_urls,
                agent_name=agent_name,
                agent_phone=agent_phone
            )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Property fetch error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Error fetching property details"
        )


@router.get("/properties")
async def search_properties(
    sector: str = None,
    city: str = None,
    min_price: float = None,
    max_price: float = None,
    bedrooms: int = None,
    limit: int = 20
):
    """
    Simple property search with filters.

    For advanced natural language search, use the /chat endpoint.
    """
    try:
        from sqlalchemy import text
        from core.database import engine

        # Build query dynamically
        conditions = ["status = 'available'"]
        params = {"limit": min(limit, 50)}

        if sector:
            conditions.append("LOWER(sector) LIKE :sector")
            params["sector"] = f"%{sector.lower()}%"

        if city:
            conditions.append("LOWER(city) LIKE :city")
            params["city"] = f"%{city.lower()}%"

        if min_price:
            conditions.append("price >= :min_price")
            params["min_price"] = min_price

        if max_price:
            conditions.append("price <= :max_price")
            params["max_price"] = max_price

        if bedrooms:
            conditions.append("bedrooms >= :bedrooms")
            params["bedrooms"] = bedrooms

        where_clause = " AND ".join(conditions)

        sql = f"""
            SELECT id, title, price, price_currency, sector, city,
                   bedrooms, bathrooms, source_url
            FROM properties
            WHERE {where_clause}
            ORDER BY scraped_at DESC
            LIMIT :limit
        """

        with engine.connect() as conn:
            result = conn.execute(text(sql), params)
            columns = list(result.keys())
            rows = result.fetchall()

            properties = [dict(zip(columns, row)) for row in rows]

            return {
                "count": len(properties),
                "properties": properties
            }

    except Exception as e:
        print(f"Property search error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Error searching properties"
        )


@router.post("/search/semantic")
async def semantic_search(request: SemanticSearchRequest):
    """
    Semantic search using existing pgvector infrastructure.
    
    Uses embeddings to find properties matching the semantic meaning of the query,
    not just keyword matches. Ideal for natural language queries like
    "apartamento luminoso con vibra artística".
    
    Args:
        request: SemanticSearchRequest with query, optional filters, and limit
        
    Returns:
        List of properties matching the semantic query
    """
    try:
        from services.rag.vector_search import search_by_vibe
        
        # Use existing vector search service
        results = search_by_vibe(
            query=request.query,
            limit=request.limit,
            filters=request.filters or {}
        )
        
        # Format results for frontend
        properties = []
        for prop in results:
            properties.append({
                "id": prop.id,
                "title": prop.title,
                "price": float(prop.price) if prop.price else None,
                "price_currency": prop.price_currency,
                "property_type": prop.property_type,
                "listing_type": prop.listing_type,
                "sector": prop.sector,
                "city": prop.city,
                "bedrooms": prop.bedrooms,
                "bathrooms": float(prop.bathrooms) if prop.bathrooms else None,
                "main_image_url": prop.main_image_url,
                "source_site": prop.source_site
            })
        
        return {
            "properties": properties,
            "method": "semantic",
            "count": len(properties)
        }
        
    except ImportError as e:
        raise HTTPException(
            status_code=503,
            detail=f"Semantic search not available: {str(e)}"
        )
    except Exception as e:
        print(f"Semantic search error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Error performing semantic search"
        )
