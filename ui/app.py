"""
Real Estate Data Viewer - Streamlit UI
Main application with sidebar navigation
"""

import streamlit as st
import sys
import os

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Page config - must be first Streamlit command
st.set_page_config(
    page_title="Real Estate Viewer",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import pages after path is set
from pages import properties, price_changes, analytics, assistant

# Custom CSS for better styling
st.markdown("""
<style>
    .stMetric {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
    }
    .main .block-container {
        padding-top: 2rem;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar navigation
st.sidebar.title("🏠 Real Estate Viewer")
st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigation",
    ["🏠 Properties", "💰 Price Changes", "📊 Analytics", "🤖 AI Assistant"],
    label_visibility="collapsed"
)

st.sidebar.markdown("---")
st.sidebar.markdown("**Data Sources:**")
st.sidebar.markdown("• TuCasaRD")
st.sidebar.markdown("• RemaxRD")
st.sidebar.markdown("• Mudaté")
st.sidebar.markdown("• MrHome")
st.sidebar.markdown("• Grupal")

# Route to pages
if page == "🏠 Properties":
    properties.render()
elif page == "💰 Price Changes":
    price_changes.render()
elif page == "📊 Analytics":
    analytics.render()
elif page == "🤖 AI Assistant":
    assistant.render()
