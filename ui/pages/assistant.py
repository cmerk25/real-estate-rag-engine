"""
AI Assistant Page - Enhanced with RAG (Hybrid Search)
Supports:
- Structured queries (price, bedrooms, location) → Text-to-SQL
- Semantic queries (modern vibe, spacious) → Vector/keyword search
- Hybrid queries → Both combined
"""

import streamlit as st
import time
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# --- Configuration ---
API_KEY = os.getenv("GEMINI_API_KEY")


def render_property_card(prop: dict):
    """Render a single property as a nice card."""
    title = prop.get('title', 'Property')[:60]
    price = prop.get('price')
    currency = prop.get('price_currency', 'USD')
    sector = prop.get('sector', 'Unknown')
    city = prop.get('city', '')
    beds = prop.get('bedrooms', '-')
    baths = prop.get('bathrooms', '-')
    url = prop.get('source_url', '#')
    
    price_str = f"${price:,.0f} {currency}" if price else "Price N/A"
    location = f"{sector}, {city}" if city else sector
    
    with st.container():
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"**[{title}...]({url})**")
            st.caption(f"📍 {location} | 🛏️ {beds} | 🚿 {baths}")
        with col2:
            st.markdown(f"### {price_str}")
        st.divider()


def render():
    st.header("🤖 Real Estate Assistant")
    st.markdown("Ask me about properties in Dominican Republic!")
    
    # Show search type info
    with st.expander("💡 How it works"):
        st.markdown("""
        **I understand two types of queries:**
        
        🔢 **Structured** (price, bedrooms, location):
        - "Apartamentos en Piantini menos de $200,000"
        - "3 bedroom house for rent"
        
        ✨ **Semantic** (vibes, descriptions):
        - "Modern apartment with great views"
        - "Cozy family home with garden"
        
        🔄 **Hybrid** (both):
        - "Luxury penthouse under $500k with pool"
        """)
    
    if not API_KEY:
        st.warning("⚠️ GEMINI_API_KEY not set. Using keyword-based search only.")
    
    # Initialize chat history
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "¡Hola! I can help you find properties. Try asking:\n- 'Apartments in Piantini under $200k'\n- 'Modern 3 bedroom house'\n- 'Luxury villa with pool'"}
        ]
    
    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            # Display property cards if present
            if "properties" in message:
                for prop in message["properties"][:5]:
                    render_property_card(prop)
    
    # Chat input
    if prompt := st.chat_input("Ask about properties..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Process query
        with st.chat_message("assistant"):
            with st.spinner("🔍 Searching..."):
                response_data = process_rag_query(prompt)
            
            # Display response
            st.markdown(response_data["response"])
            
            # Show search strategy
            strategy = response_data.get("strategy", {})
            query_type = strategy.get("query_type", "unknown")
            st.caption(f"🔎 Search type: {query_type.upper()} | Found: {response_data.get('total_results', 0)} properties")
            
            # Display property cards
            properties = response_data.get("results", [])
            if properties:
                st.markdown("---")
                st.subheader("📋 Top Results")
                for prop in properties[:5]:
                    render_property_card(prop)
        
        # Add to history
        st.session_state.messages.append({
            "role": "assistant",
            "content": response_data["response"],
            "properties": properties[:5]
        })


def process_rag_query(query: str) -> dict:
    """Process query through RAG pipeline."""
    try:
        from services.rag.synthesizer import run_rag_query
        return run_rag_query(query)
    except Exception as e:
        # Fallback to simple search
        return fallback_search(query, str(e))


def fallback_search(query: str, error: str = None) -> dict:
    """Simple fallback search when RAG fails."""
    from sqlalchemy import text
    from core.database import db_session
    
    # Basic keyword search
    keywords = query.lower().split()
    
    # Build simple ILIKE query
    conditions = []
    for kw in keywords[:5]:  # Limit keywords
        if len(kw) > 2:
            conditions.append(f"(title ILIKE '%{kw}%' OR sector ILIKE '%{kw}%' OR description ILIKE '%{kw}%')")
    
    if not conditions:
        return {
            "response": "Please provide more specific search terms.",
            "results": [],
            "total_results": 0,
            "strategy": {"query_type": "fallback"}
        }
    
    where_clause = " OR ".join(conditions)
    sql = f"""
        SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url
        FROM properties
        WHERE {where_clause}
        ORDER BY updated_at DESC
        LIMIT 10
    """
    
    try:
        with db_session() as session:
            result = session.execute(text(sql))
            columns = result.keys()
            rows = result.fetchall()
            results = [dict(zip(columns, row)) for row in rows]
            
            if results:
                response = f"Found {len(results)} properties matching your search."
            else:
                response = "No properties found. Try different keywords."
            
            if error:
                response += f"\n\n*(Note: Using fallback search due to: {error[:100]})*"
            
            return {
                "response": response,
                "results": results,
                "total_results": len(results),
                "strategy": {"query_type": "fallback"}
            }
    except Exception as e:
        return {
            "response": f"Search error: {e}",
            "results": [],
            "total_results": 0,
            "strategy": {"query_type": "error"}
        }


# For direct testing
if __name__ == "__main__":
    import streamlit as st
    render()
