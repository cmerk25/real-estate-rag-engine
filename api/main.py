"""
Real Estate Assistant API - FastAPI Application

A ChatGPT-style conversational interface for searching Dominican Republic real estate.

Features:
- Natural language property search (SQL + semantic)
- Chat history with session management
- Property details endpoint
- Static frontend serving

Run: python run_api.py
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from api.routes import chat, properties


# Create FastAPI app
app = FastAPI(
    title="Real Estate Assistant API",
    description="ChatGPT-style conversational search for Dominican Republic properties",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)


# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:3000",  # For React dev server if needed
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Include API routes
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(properties.router, prefix="/api", tags=["Properties"])


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "real-estate-assistant",
        "version": "1.0.0"
    }


@app.get("/api/stats")
async def get_stats():
    """Get basic database statistics."""
    try:
        from sqlalchemy import text
        from core.database import engine

        with engine.connect() as conn:
            # Total properties
            result = conn.execute(text("SELECT COUNT(*) FROM properties"))
            total = result.scalar()

            # With embeddings
            result = conn.execute(text(
                "SELECT COUNT(*) FROM properties WHERE embedding IS NOT NULL"
            ))
            with_embeddings = result.scalar()

            # By listing type
            result = conn.execute(text("""
                SELECT listing_type, COUNT(*) as count
                FROM properties
                WHERE listing_type IS NOT NULL
                GROUP BY listing_type
            """))
            listing_types = {row[0]: row[1] for row in result.fetchall()}

            return {
                "total_properties": total,
                "with_embeddings": with_embeddings,
                "embedding_coverage": f"{100*with_embeddings/total:.1f}%" if total > 0 else "0%",
                "by_listing_type": listing_types
            }

    except Exception as e:
        return {"error": str(e)}


# Serve static frontend files
web_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")

if os.path.exists(web_dir):
    # Serve static files (CSS, JS)
    css_dir = os.path.join(web_dir, "css")
    js_dir = os.path.join(web_dir, "js")

    if os.path.exists(css_dir):
        app.mount("/css", StaticFiles(directory=css_dir), name="css")
    if os.path.exists(js_dir):
        app.mount("/js", StaticFiles(directory=js_dir), name="js")

    # Serve index.html for root path
    @app.get("/")
    async def serve_frontend():
        index_path = os.path.join(web_dir, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"message": "Frontend not found. API available at /api/docs"}
else:
    @app.get("/")
    async def root():
        return {
            "message": "Real Estate Assistant API",
            "docs": "/api/docs",
            "health": "/api/health"
        }
