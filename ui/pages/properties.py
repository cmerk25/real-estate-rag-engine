"""
Properties Explorer Page
Browse and filter all property listings
"""

import streamlit as st
import pandas as pd
import json
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.database import db_session
from core.models import Property, Agent
from sqlalchemy import func


def safe_json_loads(json_str):
    """Safely parse JSON, returning empty list on error."""
    if not json_str:
        return []
    try:
        return json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        return []


# Valid Dominican Republic cities for filtering
DR_CITIES = {
    'santo domingo', 'santiago', 'la romana', 'san pedro de macoris', 
    'puerto plata', 'san cristobal', 'higuey', 'la vega', 'san francisco de macoris',
    'boca chica', 'bavaro', 'punta cana', 'cabarete', 'sosua', 'juan dolio',
    'sabaneta', 'moca', 'bonao', 'azua', 'bani', 'nagua', 'cotui', 'samana',
    'las terrenas', 'jarabacoa', 'constanza', 'barahona', 'monte plata',
    'santo domingo este', 'santo domingo norte', 'santo domingo oeste',
    'distrito nacional', 'san isidro', 'los alcarrizos', 'villa mella',
    'haina', 'san jose de ocoa', 'pedernales', 'bayahibe', 'cabrera',
    'maimon', 'gaspar hernandez', 'rio san juan', 'sanchez', 'guayacanes',
    'la caleta', 'el seibo', 'monte cristi', 'dajabon', 'santiago rodriguez'
}

@st.cache_data(ttl=300)
def get_filter_options():
    """Get all unique cities, sectors and agents for dropdowns (cached for 5 min)"""
    with db_session() as session:
        # Filter out values that look like square footage or numbers
        def is_valid_location(s):
            if not s:
                return False
            s_lower = s.lower().strip()
            # Exclude values containing mt2, m2, m², or that are pure numbers
            if 'mt2' in s_lower or 'm2' in s_lower or 'm²' in s_lower:
                return False
            # Exclude values that are just numbers (possibly with decimals)
            if s_lower.replace('.', '').replace(',', '').replace(' ', '').isdigit():
                return False
            # Exclude very short values (likely garbage data)
            if len(s_lower) < 3:
                return False
            return True
        
        def is_valid_city(s):
            """Check if value is EXACTLY a known DR city (not compound with sector)"""
            if not s:
                return False
            s_lower = s.lower().strip()
            # Must be an exact match to a known city (with some flexibility for accents)
            # Reject if it contains commas (likely "Sector, City" format)
            if ',' in s_lower:
                return False
            # Reject if too long (likely compound values)
            if len(s_lower) > 30:
                return False
            # Check for exact or near-exact match
            for city in DR_CITIES:
                if s_lower == city or s_lower == city.replace(' ', ''):
                    return True
            return False
        
        # Get unique cities - filter to only known DR cities
        cities = session.query(Property.city).filter(
            Property.city.isnot(None),
            Property.city != ''
        ).distinct().order_by(Property.city).all()
        city_list = ['All'] + sorted([c[0] for c in cities if c[0] and is_valid_city(c[0])])
        
        # Get unique sectors
        sectors = session.query(Property.sector).filter(
            Property.sector.isnot(None),
            Property.sector != ''
        ).distinct().order_by(Property.sector).all()
        sector_list = ['All'] + [s[0] for s in sectors if s[0] and is_valid_location(s[0])]
        
        # Get agents with property count
        agents_with_props = session.query(
            Agent.id, Agent.name, Agent.source_site, func.count(Property.id).label('prop_count')
        ).join(Property, Property.agent_id == Agent.id).group_by(
            Agent.id, Agent.name, Agent.source_site
        ).having(func.count(Property.id) > 0).order_by(
            func.count(Property.id).desc()
        ).limit(500).all()
        
        agent_list = [{'id': None, 'name': 'All Agents', 'count': 0}]
        for a in agents_with_props:
            agent_list.append({
                'id': a.id,
                'name': f"{a.name} ({a.source_site}) - {a.prop_count} listings",
                'count': a.prop_count
            })
        
        return city_list, sector_list, agent_list


def get_properties(filters: dict, limit: int = 100, offset: int = 0):
    """Fetch properties with filters"""
    with db_session() as session:
        query = session.query(Property)
        
        # Apply filters
        if filters.get('source') and filters['source'] != 'All':
            query = query.filter(Property.source_site == filters['source'].lower())
        
        if filters.get('min_price'):
            query = query.filter(Property.price >= filters['min_price'])
        
        if filters.get('max_price'):
            query = query.filter(Property.price <= filters['max_price'])
        
        if filters.get('bedrooms') and filters['bedrooms'] != 'Any':
            if filters['bedrooms'] == '5+':
                query = query.filter(Property.bedrooms >= 5)
            else:
                query = query.filter(Property.bedrooms == int(filters['bedrooms']))
        
        if filters.get('listing_type') and filters['listing_type'] != 'All':
            from core.models import ListingType
            listing_val = ListingType.SALE if filters['listing_type'].lower() == 'sale' else ListingType.RENT
            query = query.filter(Property.listing_type == listing_val)
        
        if filters.get('city') and filters['city'] != 'All':
            query = query.filter(Property.city == filters['city'])
        
        if filters.get('sector') and filters['sector'] != 'All':
            query = query.filter(Property.sector == filters['sector'])
        
        if filters.get('agent_id'):
            query = query.filter(Property.agent_id == filters['agent_id'])
        
        if filters.get('search'):
            search_term = f"%{filters['search']}%"
            query = query.filter(
                (Property.title.ilike(search_term)) |
                (Property.sector.ilike(search_term)) |
                (Property.city.ilike(search_term))
            )
        
        # Get total count
        total = query.count()
        
        # Get paginated results with agent info
        properties = query.order_by(Property.scraped_at.desc()).offset(offset).limit(limit).all()
        
        # Convert to list of dicts
        results = []
        for p in properties:
            # Get agent name if available
            agent_name = None
            if p.agent_id:
                agent = session.query(Agent).get(p.agent_id)
                if agent:
                    agent_name = agent.name
            
            results.append({
                'id': p.id,
                'title': p.title[:80] if p.title else 'N/A',
                'price': p.price,
                'currency': p.price_currency or 'USD',
                'bedrooms': p.bedrooms,
                'bathrooms': p.bathrooms,
                'sector': p.sector or 'N/A',
                'city': p.city or 'N/A',
                'source': p.source_site,
                'listing_type': str(p.listing_type.value) if p.listing_type else 'N/A',
                'property_type': str(p.property_type.value) if p.property_type else 'N/A',
                'agent': agent_name or 'N/A',
                'url': p.source_url,
                'images': safe_json_loads(p.image_urls),
                'scraped_at': p.scraped_at
            })
        
        return results, total


def render():
    """Render the properties page"""
    st.header("🏠 Property Explorer")
    
    # Get filter options
    cities, sectors, agents = get_filter_options()
    
    # Row 1: Main filters
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        source = st.selectbox("Source", ["All", "TuCasaRD", "RemaxRD", "Mudate", "MrHome", "inmobiliariagrupal"])
    
    with col2:
        min_price = st.number_input("Min Price", min_value=0, value=0, step=10000)
    
    with col3:
        max_price = st.number_input("Max Price", min_value=0, value=0, step=10000)
        max_price = max_price if max_price > 0 else None
    
    with col4:
        bedrooms = st.selectbox("Bedrooms", ["Any", "1", "2", "3", "4", "5+"])
    
    with col5:
        listing_type = st.selectbox("Type", ["All", "Sale", "Rent"])
    
    # Row 2: Location filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        city = st.selectbox("🏙️ City", cities, index=0)
    
    with col2:
        sector = st.selectbox("📍 Sector", sectors, index=0)
    
    with col3:
        agent_options = [a['name'] for a in agents]
        selected_agent = st.selectbox("👤 Agent", agent_options, index=0)
        # Get agent ID from selection
        agent_id = None
        for a in agents:
            if a['name'] == selected_agent:
                agent_id = a['id']
                break
    
    # Search bar
    search = st.text_input("🔍 Search by title, sector, or city", "")
    
    # Build filters
    filters = {
        'source': source,
        'min_price': min_price if min_price > 0 else None,
        'max_price': max_price,
        'bedrooms': bedrooms,
        'listing_type': listing_type,
        'city': city,
        'sector': sector,
        'agent_id': agent_id,
        'search': search if search else None
    }
    
    # Pagination
    page_size = 50
    if 'page' not in st.session_state:
        st.session_state.page = 0
    
    # Reset page when filters change
    filter_key = str(filters)
    if 'last_filter' not in st.session_state or st.session_state.last_filter != filter_key:
        st.session_state.page = 0
        st.session_state.last_filter = filter_key
    
    # Fetch data
    properties, total = get_properties(filters, limit=page_size, offset=st.session_state.page * page_size)
    
    # Stats row
    st.markdown(f"**Found {total:,} properties**")
    
    # Pagination controls
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        if st.button("⬅️ Previous", disabled=st.session_state.page == 0):
            st.session_state.page -= 1
            st.rerun()
    with col2:
        total_pages = max((total // page_size) + (1 if total % page_size else 0), 1)
        st.write(f"Page {st.session_state.page + 1} of {total_pages}")
    with col3:
        if st.button("Next ➡️", disabled=(st.session_state.page + 1) * page_size >= total):
            st.session_state.page += 1
            st.rerun()
    
    # Display properties as table
    if properties:
        df = pd.DataFrame(properties)
        
        # Format price column
        df['price_display'] = df.apply(
            lambda x: f"{x['currency']} {x['price']:,.0f}" if pd.notna(x['price']) else 'N/A', 
            axis=1
        )
        
        # Show table with agent column
        st.dataframe(
            df[['title', 'price_display', 'bedrooms', 'bathrooms', 'sector', 'agent', 'source', 'listing_type', 'url']],
            column_config={
                'title': 'Property',
                'price_display': 'Price',
                'bedrooms': '🛏️',
                'bathrooms': '🚿',
                'sector': 'Location',
                'agent': '👤 Agent',
                'source': 'Source',
                'listing_type': 'Type',
                'url': st.column_config.LinkColumn("Link", display_text="View")
            },
            hide_index=True,
            use_container_width=True
        )
        
        # Export button
        csv = df.to_csv(index=False)
        st.download_button(
            label="⬇️ Export to CSV",
            data=csv,
            file_name="properties.csv",
            mime="text/csv"
        )
    else:
        st.info("No properties found matching your filters.")
