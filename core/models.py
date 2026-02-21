"""
SQLAlchemy Models for Real Estate Scraper
Supports: Properties, Projects, Agents, and their relationships
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Text, Boolean, 
    DateTime, ForeignKey, Table, Enum as SQLEnum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum

Base = declarative_base()


class ListingType(enum.Enum):
    """Type of listing - Sale or Rent"""
    SALE = "sale"
    RENT = "rent"


class PropertyType(enum.Enum):
    """Type of property"""
    APARTMENT = "apartamento"
    HOUSE = "casa"
    VILLA = "villa"
    PENTHOUSE = "penthouse"
    LAND = "terreno"
    COMMERCIAL = "comercial"
    OFFICE = "oficina"
    OTHER = "otro"


class PropertyCondition(enum.Enum):
    """Condition of the property"""
    NEW = "nuevo"
    RESALE = "reventa"
    UNDER_CONSTRUCTION = "en_construccion"
    RENOVATED = "renovado"


class DataStatus(enum.Enum):
    """Pipeline status for data processing"""
    RAW = "raw"              # Just scraped, not processed
    CLEANING = "cleaning"    # Currently being processed by Janitor
    READY = "ready"          # Cleaned and ready for RAG
    ERROR = "error"          # Processing failed


# Association table for Property amenities (many-to-many)
property_amenities = Table(
    'property_amenities',
    Base.metadata,
    Column('property_id', Integer, ForeignKey('properties.id'), primary_key=True),
    Column('amenity_id', Integer, ForeignKey('amenities.id'), primary_key=True)
)

# Association table for Project amenities (many-to-many)  
project_amenities = Table(
    'project_amenities',
    Base.metadata,
    Column('project_id', Integer, ForeignKey('projects.id'), primary_key=True),
    Column('amenity_id', Integer, ForeignKey('amenities.id'), primary_key=True)
)


class Agent(Base):
    """Agent/Broker information"""
    __tablename__ = 'agents'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Basic Info
    name = Column(String(255), nullable=False)
    title = Column(String(100))  # e.g., "Asesor Inmobiliario", "Broker"
    
    # Contact Information
    phone = Column(String(50))
    mobile = Column(String(50))
    whatsapp = Column(String(50))
    email = Column(String(255))
    
    # Agency/Company
    agency_name = Column(String(255))  # e.g., "REMAX Metropolitana"
    agency_branch = Column(String(255))  # e.g., "Bayside"
    
    # Source tracking
    source_site = Column(String(100))  # tucasard, remaxrd, mudate
    source_agent_id = Column(String(100))  # Original ID from source
    
    # Profile
    profile_url = Column(String(500))
    profile_image_url = Column(String(500))
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    properties = relationship("Property", back_populates="agent")
    projects = relationship("Project", back_populates="agent")
    
    def __repr__(self):
        return f"<Agent(id={self.id}, name='{self.name}', agency='{self.agency_name}')>"


class Amenity(Base):
    """Amenities/Features that can be shared across properties"""
    __tablename__ = 'amenities'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    name_en = Column(String(100))  # English translation
    category = Column(String(50))  # interior, exterior, building, social
    
    def __repr__(self):
        return f"<Amenity(id={self.id}, name='{self.name}')>"


class Property(Base):
    """Individual property listing"""
    __tablename__ = 'properties'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # === Source Tracking ===
    source_site = Column(String(100), nullable=False)  # tucasard, remaxrd, mudate
    source_id = Column(String(100))  # Original listing ID/code from source
    source_url = Column(String(500), unique=True)  # Full URL of listing
    
    # === Basic Information ===
    title = Column(String(500), nullable=False)
    description = Column(Text)
    
    # === Pricing ===
    price = Column(Float)
    price_currency = Column(String(10), default='USD')  # USD, DOP (RD$)
    maintenance_fee = Column(Float)
    maintenance_currency = Column(String(10))
    
    # === Classification ===
    listing_type = Column(SQLEnum(ListingType))  # sale, rent
    property_type = Column(SQLEnum(PropertyType))  # apartment, house, etc.
    condition = Column(SQLEnum(PropertyCondition))  # new, resale, etc.
    status = Column(String(50), default='available')  # available, sold, rented
    
    # === Location ===
    address = Column(String(500))
    sector = Column(String(255))  # Neighborhood
    city = Column(String(255))
    province = Column(String(255))
    country = Column(String(100), default='República Dominicana')
    latitude = Column(Float)
    longitude = Column(Float)
    
    # === Physical Characteristics ===
    bedrooms = Column(Integer)
    bathrooms = Column(Float)
    half_bathrooms = Column(Integer)
    parking_spots = Column(Integer)
    floor_level = Column(Integer)
    total_floors = Column(Integer)  # In building
    
    # === Size (in square meters) ===
    construction_size = Column(Float)  # Built area
    lot_size = Column(Float)  # Land/solar area
    
    # === Media ===
    main_image_url = Column(String(500))
    image_urls = Column(Text)  # JSON array of image URLs
    video_url = Column(String(500))
    virtual_tour_url = Column(String(500))
    
    # === Agent Relationship ===
    agent_id = Column(Integer, ForeignKey('agents.id'))
    agent = relationship("Agent", back_populates="properties")
    
    # === Project Relationship (if part of a project) ===
    project_id = Column(Integer, ForeignKey('projects.id'))
    project = relationship("Project", back_populates="units")
    
    # === Amenities (many-to-many) ===
    amenities = relationship("Amenity", secondary=property_amenities)
    
    # === Additional Details ===
    year_built = Column(Integer)
    features_json = Column(Text)  # JSON for additional features not in amenities
    
    # === Timestamps ===
    scraped_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_checked_at = Column(DateTime)  # Last time we verified this listing exists
    removed_at = Column(DateTime)  # When listing was detected as removed (404)
    listing_date = Column(DateTime)  # When originally listed (if available)
    
    # === Pipeline Status (Janitor/RAG) ===
    data_status = Column(String(20), default='raw')  # raw, cleaning, ready, error
    ai_enrichment_json = Column(Text)  # JSONB: vision tags, standardized location, etc.
    last_cleaned_at = Column(DateTime)  # When Janitor last processed this
    cleaning_error = Column(Text)  # Error message if processing failed
    
    def __repr__(self):
        return f"<Property(id={self.id}, title='{self.title[:50]}...', price={self.price})>"


class Project(Base):
    """Real Estate Development Projects (multiple units)"""
    __tablename__ = 'projects'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # === Source Tracking ===
    source_site = Column(String(100), nullable=False)
    source_id = Column(String(100))
    source_url = Column(String(500), unique=True)
    
    # === Basic Information ===
    name = Column(String(500), nullable=False)
    developer_name = Column(String(255))
    description = Column(Text)
    
    # === Pricing Range ===
    price_from = Column(Float)
    price_to = Column(Float)
    price_currency = Column(String(10), default='USD')
    
    # === Classification ===
    project_type = Column(String(100))  # residential, commercial, mixed
    status = Column(String(50))  # pre-sale, under_construction, ready, sold_out
    
    # === Location ===
    address = Column(String(500))
    sector = Column(String(255))
    city = Column(String(255))
    province = Column(String(255))
    country = Column(String(100), default='República Dominicana')
    latitude = Column(Float)
    longitude = Column(Float)
    
    # === Project Details ===
    total_units = Column(Integer)
    available_units = Column(Integer)
    floors = Column(Integer)
    delivery_date = Column(DateTime)
    
    # === Unit Specifications ===
    bedrooms_range = Column(String(50))  # e.g., "1-3"
    bathrooms_range = Column(String(50))
    size_range = Column(String(100))  # e.g., "65-180 m²"
    
    # === Media ===
    main_image_url = Column(String(500))
    image_urls = Column(Text)  # JSON array
    brochure_url = Column(String(500))
    video_url = Column(String(500))
    
    # === Agent Relationship ===
    agent_id = Column(Integer, ForeignKey('agents.id'))
    agent = relationship("Agent", back_populates="projects")
    
    # === Units (individual properties in this project) ===
    units = relationship("Property", back_populates="project")
    
    # === Amenities (many-to-many) ===
    amenities = relationship("Amenity", secondary=project_amenities)
    
    # === Additional Details ===
    features_json = Column(Text)  # JSON for additional features
    
    # === Timestamps ===
    scraped_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<Project(id={self.id}, name='{self.name}', units={self.total_units})>"


class ScrapingLog(Base):
    """Track scraping runs for monitoring and debugging"""
    __tablename__ = 'scraping_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    source_site = Column(String(100), nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    
    # Statistics
    pages_scraped = Column(Integer, default=0)
    properties_found = Column(Integer, default=0)
    properties_new = Column(Integer, default=0)
    properties_updated = Column(Integer, default=0)
    projects_found = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)
    
    # Status
    status = Column(String(50))  # running, completed, failed
    error_message = Column(Text)
    
    def __repr__(self):
        return f"<ScrapingLog(id={self.id}, site='{self.source_site}', status='{self.status}')>"


class PriceHistory(Base):
    """Track price changes for properties over time"""
    __tablename__ = 'price_history'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Reference to property
    property_id = Column(Integer, ForeignKey('properties.id'), nullable=False)
    
    # Price change details
    old_price = Column(Float)
    new_price = Column(Float)
    old_currency = Column(String(10))
    new_currency = Column(String(10))
    change_percent = Column(Float)  # Percentage change (negative = price drop)
    
    # Timestamp
    changed_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    property = relationship("Property", backref="price_changes")
    
    def __repr__(self):
        direction = "↓" if self.change_percent and self.change_percent < 0 else "↑"
        return f"<PriceHistory(property_id={self.property_id}, {self.old_price}→{self.new_price} {direction}{abs(self.change_percent or 0):.1f}%)>"

