"""
Price Changes Dashboard
Track price drops and increases
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
import os
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.database import db_session
from core.models import Property, PriceHistory


def get_price_changes(days: int = 7, source: str = None):
    """Get recent price changes"""
    with db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        query = session.query(PriceHistory).filter(PriceHistory.changed_at >= cutoff)
        
        changes = query.order_by(PriceHistory.changed_at.desc()).all()
        
        results = []
        for c in changes:
            prop = session.query(Property).get(c.property_id)
            if prop:
                # Filter by source if specified
                if source and source != 'All' and prop.source_site != source.lower():
                    continue
                    
                results.append({
                    'property': prop.title[:50] if prop.title else 'N/A',
                    'old_price': c.old_price,
                    'new_price': c.new_price,
                    'currency': c.new_currency or 'USD',
                    'change_pct': c.change_percent,
                    'sector': prop.sector or 'N/A',
                    'source': prop.source_site,
                    'date': c.changed_at,
                    'url': prop.source_url
                })
        
        return results


def get_removed_listings(days: int = 7, source: str = None):
    """Get recently removed listings"""
    with db_session() as session:
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        query = session.query(Property).filter(
            Property.status == 'removed',
            Property.removed_at >= cutoff
        )
        
        if source and source != 'All':
            query = query.filter(Property.source_site == source.lower())
        
        removed = query.order_by(Property.removed_at.desc()).all()
        
        results = []
        for p in removed:
            results.append({
                'property': p.title[:50] if p.title else 'N/A',
                'price': p.price,
                'currency': p.price_currency or 'USD',
                'sector': p.sector or 'N/A',
                'source': p.source_site,
                'removed_at': p.removed_at
            })
        
        return results


def render():
    """Render the price changes page"""
    st.header("💰 Price Changes Dashboard")
    
    # Filters
    col1, col2 = st.columns(2)
    with col1:
        days = st.selectbox("Timeframe", [7, 14, 30, 90], format_func=lambda x: f"Last {x} days")
    with col2:
        source = st.selectbox("Source", ["All", "TuCasaRD", "RemaxRD", "Mudate", "MrHome", "inmobiliariagrupal"])
    
    # Tabs for different views
    tab1, tab2 = st.tabs(["📉 Price Changes", "🗑️ Removed Listings"])
    
    with tab1:
        changes = get_price_changes(days=days, source=source)
        
        if changes:
            # Summary metrics
            col1, col2, col3, col4 = st.columns(4)
            
            drops = [c for c in changes if c['change_pct'] and c['change_pct'] < 0]
            increases = [c for c in changes if c['change_pct'] and c['change_pct'] > 0]
            
            with col1:
                st.metric("Total Changes", len(changes))
            with col2:
                st.metric("Price Drops", len(drops), delta=f"-{len(drops)}", delta_color="inverse")
            with col3:
                st.metric("Price Increases", len(increases), delta=f"+{len(increases)}")
            with col4:
                if drops:
                    avg_drop = sum(c['change_pct'] for c in drops) / len(drops)
                    st.metric("Avg Drop", f"{abs(avg_drop):.1f}%")
                else:
                    st.metric("Avg Drop", "N/A")
            
            st.markdown("---")
            
            # Changes table
            df = pd.DataFrame(changes)
            df['old_display'] = df.apply(lambda x: f"{x['currency']} {x['old_price']:,.0f}" if x['old_price'] else 'N/A', axis=1)
            df['new_display'] = df.apply(lambda x: f"{x['currency']} {x['new_price']:,.0f}" if x['new_price'] else 'N/A', axis=1)
            df['change_display'] = df['change_pct'].apply(lambda x: f"{x:+.1f}%" if x else 'N/A')
            df['date_display'] = df['date'].apply(lambda x: x.strftime("%Y-%m-%d %H:%M") if x else 'N/A')
            
            st.dataframe(
                df[['property', 'old_display', 'new_display', 'change_display', 'sector', 'source', 'date_display']],
                column_config={
                    'property': 'Property',
                    'old_display': 'Old Price',
                    'new_display': 'New Price',
                    'change_display': 'Change %',
                    'sector': 'Location',
                    'source': 'Source',
                    'date_display': 'Date'
                },
                hide_index=True,
                use_container_width=True
            )
            
            # Chart: Price changes distribution
            if changes:
                fig = px.histogram(
                    df, x='change_pct', nbins=20,
                    title='Price Change Distribution',
                    labels={'change_pct': 'Change %', 'count': 'Count'}
                )
                fig.update_layout(showlegend=False)
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info(f"📊 No price changes recorded in the last {days} days.\n\nRun `python main.py --update all` to start tracking changes!")
    
    with tab2:
        removed = get_removed_listings(days=days, source=source)
        
        if removed:
            st.metric("Removed Listings", len(removed))
            
            df = pd.DataFrame(removed)
            df['price_display'] = df.apply(lambda x: f"{x['currency']} {x['price']:,.0f}" if x['price'] else 'N/A', axis=1)
            df['date_display'] = df['removed_at'].apply(lambda x: x.strftime("%Y-%m-%d") if x else 'N/A')
            
            st.dataframe(
                df[['property', 'price_display', 'sector', 'source', 'date_display']],
                column_config={
                    'property': 'Property',
                    'price_display': 'Last Price',
                    'sector': 'Location',
                    'source': 'Source',
                    'date_display': 'Removed'
                },
                hide_index=True,
                use_container_width=True
            )
        else:
            st.info(f"✅ No listings removed in the last {days} days.")
