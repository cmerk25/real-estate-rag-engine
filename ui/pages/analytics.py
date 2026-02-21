"""
Analytics Page
Charts and statistics for property data
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.database import db_session
from core.models import Property, Agent
from sqlalchemy import func


def get_analytics_data():
    """Get all analytics data"""
    with db_session() as session:
        # Total counts
        total_properties = session.query(Property).count()
        total_agents = session.query(Agent).count()
        
        # By source
        by_source = session.query(
            Property.source_site,
            func.count(Property.id)
        ).group_by(Property.source_site).all()
        
        # By listing type
        by_listing = session.query(
            Property.listing_type,
            func.count(Property.id)
        ).group_by(Property.listing_type).all()
        
        # By property type
        by_property_type = session.query(
            Property.property_type,
            func.count(Property.id)
        ).group_by(Property.property_type).all()
        
        # Average prices by source (USD only for fair comparison)
        avg_prices = session.query(
            Property.source_site,
            func.avg(Property.price)
        ).filter(
            Property.price_currency == 'USD',
            Property.price > 0
        ).group_by(Property.source_site).all()
        
        # Top sectors by count
        top_sectors = session.query(
            Property.sector,
            func.count(Property.id).label('count')
        ).filter(
            Property.sector.isnot(None)
        ).group_by(Property.sector).order_by(
            func.count(Property.id).desc()
        ).limit(10).all()
        
        # Price distribution
        prices = session.query(Property.price).filter(
            Property.price.isnot(None),
            Property.price > 0,
            Property.price < 10000000  # Cap for outliers
        ).all()
        
        return {
            'total_properties': total_properties,
            'total_agents': total_agents,
            'by_source': dict(by_source),
            'by_listing': {str(k.value) if k else 'Unknown': v for k, v in by_listing},
            'by_property_type': {str(k.value) if k else 'Unknown': v for k, v in by_property_type},
            'avg_prices': dict(avg_prices),
            'top_sectors': [(s, c) for s, c in top_sectors if s],
            'prices': [p[0] for p in prices]
        }


def render():
    """Render the analytics page"""
    st.header("📊 Analytics Dashboard")
    
    # Get data
    data = get_analytics_data()
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Properties", f"{data['total_properties']:,}")
    with col2:
        st.metric("Total Agents", f"{data['total_agents']:,}")
    with col3:
        st.metric("Sources", len(data['by_source']))
    with col4:
        avg_all = sum(data['avg_prices'].values()) / len(data['avg_prices']) if data['avg_prices'] else 0
        st.metric("Avg Price (USD)", f"${avg_all:,.0f}")
    
    st.markdown("---")
    
    # Charts row 1
    col1, col2 = st.columns(2)
    
    with col1:
        # Properties by source - pie chart
        if data['by_source']:
            fig = px.pie(
                values=list(data['by_source'].values()),
                names=list(data['by_source'].keys()),
                title='Properties by Source',
                hole=0.4
            )
            fig.update_traces(textposition='inside', textinfo='percent+label')
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # By listing type - bar chart
        if data['by_listing']:
            fig = px.bar(
                x=list(data['by_listing'].keys()),
                y=list(data['by_listing'].values()),
                title='Listing Type Distribution',
                labels={'x': 'Type', 'y': 'Count'}
            )
            st.plotly_chart(fig, use_container_width=True)
    
    # Charts row 2
    col1, col2 = st.columns(2)
    
    with col1:
        # Average price by source
        if data['avg_prices']:
            fig = px.bar(
                x=list(data['avg_prices'].keys()),
                y=list(data['avg_prices'].values()),
                title='Average Price by Source (USD)',
                labels={'x': 'Source', 'y': 'Avg Price (USD)'}
            )
            fig.update_traces(texttemplate='$%{y:,.0f}', textposition='outside')
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Property type distribution
        if data['by_property_type']:
            fig = px.pie(
                values=list(data['by_property_type'].values()),
                names=list(data['by_property_type'].keys()),
                title='Property Types',
                hole=0.3
            )
            st.plotly_chart(fig, use_container_width=True)
    
    # Top sectors
    st.subheader("📍 Top Sectors by Listing Count")
    if data['top_sectors']:
        sectors_df = pd.DataFrame(data['top_sectors'], columns=['Sector', 'Count'])
        fig = px.bar(
            sectors_df, x='Count', y='Sector',
            orientation='h',
            title='Top 10 Sectors'
        )
        fig.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)
    
    # Price distribution histogram
    st.subheader("💰 Price Distribution")
    if data['prices']:
        fig = px.histogram(
            x=data['prices'],
            nbins=50,
            title='Property Price Distribution',
            labels={'x': 'Price (USD)', 'count': 'Count'}
        )
        st.plotly_chart(fig, use_container_width=True)
