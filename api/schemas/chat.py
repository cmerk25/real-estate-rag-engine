"""
Pydantic schemas for the Real Estate Assistant API.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""
    message: str = Field(..., min_length=1, max_length=1000, description="User's question")
    session_id: Optional[str] = Field(None, description="Session ID for conversation history")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "message": "Apartamentos en Piantini de 2 habitaciones",
                    "session_id": None
                }
            ]
        }
    }


class PropertyCard(BaseModel):
    """Property summary for chat responses."""
    id: int
    title: str
    price: Optional[float] = None
    price_currency: str = "USD"
    sector: Optional[str] = None
    city: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[float] = None
    half_bathrooms: Optional[int] = None
    source_url: Optional[str] = None


class SearchStatistics(BaseModel):
    """Summary statistics for search results."""
    count: int = 0
    avg_price: Optional[float] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    price_currency: str = "USD"
    top_locations: List[tuple] = Field(default_factory=list)
    property_types: dict = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Response body for chat endpoint."""
    response: str = Field(..., description="Natural language response")
    properties: List[PropertyCard] = Field(default_factory=list, description="Matching properties")
    query_type: str = Field(..., description="Query classification: sql, semantic, or hybrid")
    total_results: int = Field(..., description="Total number of results found")
    session_id: str = Field(..., description="Session ID for continuing conversation")
    latency_ms: Optional[float] = Field(None, description="Processing time in milliseconds")
    statistics: Optional[SearchStatistics] = Field(None, description="Summary statistics")


class PropertyDetail(BaseModel):
    """Detailed property information."""
    id: int
    title: str
    description: Optional[str] = None
    price: Optional[float] = None
    price_currency: str = "USD"
    listing_type: Optional[str] = None
    property_type: Optional[str] = None
    condition: Optional[str] = None
    status: Optional[str] = None

    # Location
    address: Optional[str] = None
    sector: Optional[str] = None
    city: Optional[str] = None
    province: Optional[str] = None

    # Features
    bedrooms: Optional[int] = None
    bathrooms: Optional[float] = None
    half_bathrooms: Optional[int] = None
    parking_spots: Optional[int] = None
    floor_level: Optional[int] = None
    construction_size: Optional[float] = None
    lot_size: Optional[float] = None
    year_built: Optional[int] = None

    # Media
    source_url: Optional[str] = None
    main_image_url: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)

    # Agent
    agent_name: Optional[str] = None
    agent_phone: Optional[str] = None
