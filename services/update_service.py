"""
Update Service - Centralized logic for property updates and change tracking
Works with all scrapers: TuCasaRD, RemaxRD, Mudate, MrHome
"""

import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple, List
from sqlalchemy.orm import Session
from sqlalchemy import and_

from core.models import Property, PriceHistory, Agent
from scrapers.data_validator import is_valid_property, clean_property_data
from scrapers.amenity_extractor import extract_amenities_from_text, merge_amenities


class UpdateService:
    """
    Centralized service for handling property updates and change detection.
    Use this in all scrapers to get consistent update behavior.
    """
    
    # Action constants
    ACTION_NEW = "new"
    ACTION_UPDATED = "updated"
    ACTION_UNCHANGED = "unchanged"
    ACTION_REMOVED = "removed"
    
    def __init__(self, source_name: str):
        """
        Initialize the update service for a specific source.
        
        Args:
            source_name: The scraper source (tucasard, remaxrd, mudate, mrhome)
        """
        self.source_name = source_name
        self.stats = {
            "new": 0,
            "updated": 0,
            "unchanged": 0,
            "removed": 0,
            "errors": 0
        }
    
    def save_or_update(
        self,
        session: Session,
        source_url: str,
        data: Dict[str, Any],
        agent_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[Optional[Property], str]:
        """
        Save a new property or update an existing one.
        Tracks price changes automatically.
        
        Args:
            session: SQLAlchemy session
            source_url: Unique URL of the property listing
            data: Property data dictionary with keys:
                - title (required)
                - price, price_currency
                - bedrooms, bathrooms, parking_spots
                - construction_size, lot_size
                - sector, city, province
                - listing_type, property_type
                - image_urls (list or JSON string)
                - description
                - source_id
            agent_data: Optional agent dict with: name, phone, email, whatsapp
        
        Returns:
            Tuple of (Property object or None, action string)
            action is one of: "new", "updated", "unchanged"
        """
        if not data.get('title'):
            return None, "error"
        
        # Validate data before saving (for new properties)
        data['source_url'] = source_url  # Ensure URL is in data for validation
        data = clean_property_data(data)
        
        # Check for existing property first
        existing = session.query(Property).filter_by(source_url=source_url).first()
        
        # For new properties, validate before creating
        if not existing:
            if not is_valid_property(data):
                self.stats["errors"] += 1
                return None, "rejected"
        
        if existing:
            # Update existing property
            action = self._update_property(session, existing, data)
            self.stats[action] += 1
            return existing, action
        else:
            # Create new property
            prop = self._create_property(session, source_url, data, agent_data)
            self.stats["new"] += 1
            return prop, self.ACTION_NEW
    
    def _update_property(
        self,
        session: Session,
        prop: Property,
        data: Dict[str, Any]
    ) -> str:
        """Update an existing property and track price changes."""
        
        changes_made = False
        
        # Check for price change
        new_price = data.get('price')
        new_currency = data.get('price_currency', prop.price_currency)
        
        if new_price is not None and new_price != prop.price:
            # Log price change
            price_change = PriceHistory(
                property_id=prop.id,
                old_price=prop.price,
                new_price=new_price,
                old_currency=prop.price_currency,
                new_currency=new_currency,
                change_percent=self._calc_change_percent(prop.price, new_price),
                changed_at=datetime.utcnow()
            )
            session.add(price_change)
            
            # Update property price
            prop.price = new_price
            prop.price_currency = new_currency
            changes_made = True
            
            print(f"   💰 PRICE CHANGE: {prop.price_currency} {prop.price:,.0f} → {new_currency} {new_price:,.0f}")
        
        # Update last_checked timestamp
        prop.last_checked_at = datetime.utcnow()
        
        # Update other fields if changed
        updateable_fields = [
            'title', 'description', 'bedrooms', 'bathrooms', 'parking_spots',
            'construction_size', 'lot_size', 'sector', 'city', 'province',
            'status'
        ]
        
        for field in updateable_fields:
            new_val = data.get(field)
            if new_val is not None and getattr(prop, field, None) != new_val:
                setattr(prop, field, new_val)
                changes_made = True
        
        # Update images if provided
        if data.get('image_urls'):
            new_images = data['image_urls']
            if isinstance(new_images, list):
                new_images = json.dumps(new_images)
            if new_images != prop.image_urls:
                prop.image_urls = new_images
                changes_made = True

        # Update amenities: merge DOM-scraped + description keyword extraction
        scraped_amenities = data.get('amenities') or []
        if not isinstance(scraped_amenities, list):
            scraped_amenities = []
        text_amenities = extract_amenities_from_text(data.get('description') or '')
        all_amenities = merge_amenities(scraped_amenities, text_amenities)
        new_amenities_json = json.dumps(all_amenities, ensure_ascii=False) if all_amenities else None
        if new_amenities_json and new_amenities_json != prop.amenities:
            prop.amenities = new_amenities_json
            changes_made = True

        # Ensure property is marked as active
        if prop.status == 'removed':
            prop.status = 'available'
            changes_made = True
        
        return self.ACTION_UPDATED if changes_made else self.ACTION_UNCHANGED
    
    def _create_property(
        self,
        session: Session,
        source_url: str,
        data: Dict[str, Any],
        agent_data: Optional[Dict[str, Any]] = None
    ) -> Property:
        """Create a new property record."""
        
        # Handle agent
        agent_id = None
        if agent_data and agent_data.get('name'):
            agent_id = self._get_or_create_agent(session, agent_data)
        
        # Handle images
        image_urls = data.get('image_urls', [])
        if isinstance(image_urls, list):
            image_urls_json = json.dumps(image_urls)
            main_image = image_urls[0][:500] if image_urls else None
        else:
            image_urls_json = image_urls
            try:
                images = json.loads(image_urls)
                main_image = images[0][:500] if images else None
            except (json.JSONDecodeError, TypeError, IndexError):
                main_image = None

        # Build amenities: merge DOM-scraped list with keyword extraction from description
        scraped_amenities = data.get('amenities') or []
        if not isinstance(scraped_amenities, list):
            scraped_amenities = []
        text_amenities = extract_amenities_from_text(data.get('description') or '')
        all_amenities = merge_amenities(scraped_amenities, text_amenities)
        amenities_json = json.dumps(all_amenities, ensure_ascii=False) if all_amenities else None

        prop = Property(
            source_site=self.source_name,
            source_id=data.get('source_id'),
            source_url=source_url,
            title=str(data['title'])[:500],
            description=data.get('description'),
            price=data.get('price'),
            price_currency=data.get('price_currency', 'USD'),
            listing_type=data.get('listing_type'),
            property_type=data.get('property_type'),
            status='available',
            sector=data.get('sector'),
            city=data.get('city'),
            province=data.get('province'),
            bedrooms=data.get('bedrooms'),
            bathrooms=data.get('bathrooms'),
            parking_spots=data.get('parking_spots'),
            construction_size=data.get('construction_size'),
            lot_size=data.get('lot_size'),
            main_image_url=main_image,
            image_urls=image_urls_json,
            amenities=amenities_json,
            agent_id=agent_id,
            scraped_at=datetime.utcnow(),
            last_checked_at=datetime.utcnow()
        )
        
        session.add(prop)
        print(f"   ✅ NEW: {data['title'][:50]}...")
        return prop
    
    def _get_or_create_agent(
        self,
        session: Session,
        agent_data: Dict[str, Any]
    ) -> Optional[int]:
        """Get existing agent or create new one."""
        
        name = agent_data.get('name')
        if not name:
            return None
        
        # Try to find by name and source
        agent = session.query(Agent).filter_by(
            name=name,
            source_site=self.source_name
        ).first()
        
        if not agent:
            # Truncate whatsapp to 50 chars (DB limit)
            whatsapp = agent_data.get('whatsapp')
            if whatsapp and len(whatsapp) > 50:
                # Extract just the phone number from WhatsApp URL
                import re
                phone_match = re.search(r'phone=(\d+)', whatsapp)
                whatsapp = phone_match.group(1) if phone_match else whatsapp[:50]

            agent = Agent(
                name=name,
                phone=agent_data.get('phone'),
                email=agent_data.get('email'),
                whatsapp=whatsapp,
                source_site=self.source_name
            )
            session.add(agent)
            session.flush()
        
        return agent.id
    
    def _calc_change_percent(
        self,
        old_price: Optional[float],
        new_price: Optional[float]
    ) -> Optional[float]:
        """Calculate percentage change between prices."""
        if old_price and new_price and old_price > 0:
            return ((new_price - old_price) / old_price) * 100
        return None
    
    def mark_as_removed(
        self,
        session: Session,
        property_id: int
    ) -> bool:
        """Mark a property as removed (404'd)."""
        prop = session.query(Property).get(property_id)
        if prop and prop.status != 'removed':
            prop.status = 'removed'
            prop.removed_at = datetime.utcnow()
            self.stats["removed"] += 1
            return True
        return False
    
    def get_stats(self) -> Dict[str, int]:
        """Get statistics from this session."""
        return self.stats.copy()
    
    def print_summary(self):
        """Print a summary of actions taken."""
        print(f"\n{'='*50}")
        print(f"📊 UPDATE SUMMARY: {self.source_name.upper()}")
        print(f"{'='*50}")
        print(f"   🆕 New listings:     {self.stats['new']}")
        print(f"   🔄 Updated:          {self.stats['updated']}")
        print(f"   ✅ Unchanged:        {self.stats['unchanged']}")
        print(f"   🗑️  Removed:          {self.stats['removed']}")
        print(f"   ❌ Errors:           {self.stats['errors']}")
        print(f"{'='*50}\n")


# ============================================
# Standalone functions for querying changes
# ============================================

def get_price_changes(
    session: Session,
    days: int = 7,
    source_site: Optional[str] = None,
    min_change_percent: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Get recent price changes.
    
    Args:
        session: SQLAlchemy session
        days: Number of days to look back
        source_site: Filter by source (optional)
        min_change_percent: Minimum absolute % change to include
    
    Returns:
        List of dicts with price change info
    """
    cutoff = datetime.utcnow() - timedelta(days=days)
    
    query = session.query(PriceHistory, Property).join(
        Property, PriceHistory.property_id == Property.id
    ).filter(PriceHistory.changed_at >= cutoff)
    
    if source_site:
        query = query.filter(Property.source_site == source_site)
    
    if min_change_percent:
        query = query.filter(
            (PriceHistory.change_percent >= min_change_percent) |
            (PriceHistory.change_percent <= -min_change_percent)
        )
    
    results = []
    for price_history, prop in query.order_by(PriceHistory.changed_at.desc()).all():
        results.append({
            "property_id": prop.id,
            "title": prop.title,
            "source_site": prop.source_site,
            "source_url": prop.source_url,
            "old_price": price_history.old_price,
            "new_price": price_history.new_price,
            "currency": price_history.new_currency,
            "change_percent": price_history.change_percent,
            "changed_at": price_history.changed_at,
            "sector": prop.sector,
            "city": prop.city
        })
    
    return results


def get_removed_listings(
    session: Session,
    days: int = 7,
    source_site: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Get recently removed listings.
    
    Args:
        session: SQLAlchemy session
        days: Number of days to look back
        source_site: Filter by source (optional)
    
    Returns:
        List of dicts with removed listing info
    """
    cutoff = datetime.utcnow() - timedelta(days=days)
    
    query = session.query(Property).filter(
        and_(
            Property.status == 'removed',
            Property.removed_at >= cutoff
        )
    )
    
    if source_site:
        query = query.filter(Property.source_site == source_site)
    
    results = []
    for prop in query.order_by(Property.removed_at.desc()).all():
        results.append({
            "property_id": prop.id,
            "title": prop.title,
            "source_site": prop.source_site,
            "source_url": prop.source_url,
            "price": prop.price,
            "currency": prop.price_currency,
            "removed_at": prop.removed_at,
            "sector": prop.sector,
            "city": prop.city
        })
    
    return results


def get_stale_listings(
    session: Session,
    days: int = 7,
    source_site: Optional[str] = None
) -> List[Property]:
    """
    Get listings that haven't been checked in X days.
    
    Args:
        session: SQLAlchemy session
        days: Consider stale if not checked in this many days
        source_site: Filter by source (optional)
    
    Returns:
        List of Property objects
    """
    cutoff = datetime.utcnow() - timedelta(days=days)
    
    query = session.query(Property).filter(
        and_(
            Property.status != 'removed',
            (Property.last_checked_at < cutoff) | (Property.last_checked_at.is_(None))
        )
    )
    
    if source_site:
        query = query.filter(Property.source_site == source_site)
    
    return query.all()
