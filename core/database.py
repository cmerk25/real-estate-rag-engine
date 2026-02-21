"""
Database connection and session management for Real Estate Scraper
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from contextlib import contextmanager
import os
import urllib.parse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database credentials
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "real_estate_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "password")

# Construct connection string with URL-encoded password
encoded_password = urllib.parse.quote_plus(DB_PASSWORD)
DATABASE_URL = f"postgresql+pg8000://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Create engine
engine = create_engine(DATABASE_URL, echo=False)

# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Dependency for getting DB session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session():
    """Context manager for DB operations"""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(drop_existing=False):
    """Initialize database tables
    
    Args:
        drop_existing: If True, drop all existing tables before creating
    """
    # Import Base from models to ensure all models are registered
    from core.models import Base
    
    if drop_existing:
        print("⚠️ Dropping all existing tables...")
        Base.metadata.drop_all(bind=engine)
    
    print("🔨 Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print(f"✅ Database tables created in {DB_NAME}")
    
    # List created tables
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"\n📋 Tables ({len(tables)}):")
    for table in tables:
        print(f"   - {table}")
