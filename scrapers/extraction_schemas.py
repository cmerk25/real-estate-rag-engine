"""
Pydantic schemas for structured property extraction across all scrapers.
Used with Crawl4AI's LLM extraction strategy.
"""

from typing import Optional, List, Literal
from pydantic import BaseModel, Field


class PropertyExtraction(BaseModel):
    """Schema for extracting property data from listing pages."""
    
    title: str = Field(..., description="Property title/name")
    price: Optional[float] = Field(None, description="Numeric price value")
    currency: Literal["USD", "DOP"] = Field("USD", description="Currency: USD or DOP (Dominican Peso)")
    
    # Classification
    listing_type: Literal["sale", "rent"] = Field("sale", description="Whether property is for sale or rent")
    property_type: Optional[str] = Field(None, description="Type: apartamento, casa, villa, terreno, penthouse, etc.")
    
    # Features
    bedrooms: Optional[int] = Field(None, description="Number of bedrooms")
    bathrooms: Optional[int] = Field(None, description="Number of bathrooms")
    parking_spots: Optional[int] = Field(None, description="Number of parking spots")
    size_m2: Optional[float] = Field(None, description="Size in square meters (m²)")
    
    # Location
    sector: Optional[str] = Field(None, description="Neighborhood/sector name")
    city: Optional[str] = Field(None, description="City name")
    
    # Content
    description: Optional[str] = Field(None, description="Property description text")
    
    # Agent/Contact
    agent_name: Optional[str] = Field(None, description="Agent or seller name")
    agent_phone: Optional[str] = Field(None, description="Contact phone number")
    agent_email: Optional[str] = Field(None, description="Contact email address")


class PropertyListExtraction(BaseModel):
    """Schema for extracting multiple property URLs from a listing page."""
    
    property_urls: List[str] = Field(
        default_factory=list,
        description="List of property detail page URLs found on this page"
    )
    has_next_page: bool = Field(
        False, 
        description="Whether there is a next page of listings"
    )


class ImageExtraction(BaseModel):
    """Schema for extracting images from a property page."""
    
    image_urls: List[str] = Field(
        default_factory=list,
        description="List of property image URLs (cloudfront, cloudinary, or direct image links)"
    )
