"""
Janitor Pipeline - Main orchestrator for data cleaning and AI enrichment.
Processes properties with data_status='raw' and enriches them.
"""

import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import text

from core.database import db_session
from core.models import Property, DataStatus
from services.janitor.location_standardizer import standardize_location


class JanitorPipeline:
    """
    Orchestrates data cleaning and AI enrichment for properties.
    
    Pipeline steps:
    1. Location standardization (dictionary-based)
    2. Vision analysis (optional, requires Gemini API)
    """
    
    def __init__(self, enable_vision: bool = False, batch_size: int = 50):
        self.enable_vision = enable_vision
        self.batch_size = batch_size
        self.stats = {
            "processed": 0,
            "locations_standardized": 0,
            "vision_analyzed": 0,
            "errors": 0
        }
    
    def get_pending_properties(self, session: Session, limit: int = None) -> List[Property]:
        """Get properties with data_status='raw'."""
        # Use text filter for PostgreSQL enum compatibility
        query = session.query(Property).filter(
            text("data_status = 'raw'")
        ).order_by(Property.scraped_at.desc())
        
        if limit:
            query = query.limit(limit)
        
        return query.all()
    
    def process_property(self, session: Session, prop: Property) -> bool:
        """Process a single property through the pipeline."""
        try:
            # Mark as cleaning using raw SQL
            session.execute(
                text("UPDATE properties SET data_status = 'cleaning' WHERE id = :id"),
                {"id": prop.id}
            )
            
            enrichment = {}
            
            # Step 1: Location standardization
            if prop.sector or prop.city:
                std_sector, std_city = standardize_location(prop.sector, prop.city)
                
                if std_sector != prop.sector or std_city != prop.city:
                    enrichment["original_location"] = {
                        "sector": prop.sector,
                        "city": prop.city
                    }
                    enrichment["standardized_location"] = {
                        "sector": std_sector,
                        "city": std_city
                    }
                    prop.sector = std_sector
                    prop.city = std_city
                    self.stats["locations_standardized"] += 1
            
            # Step 2: Vision analysis (if enabled)
            if self.enable_vision and prop.image_urls:
                enrichment["vision_pending"] = True
            
            # Store enrichment data
            enrichment_json = json.dumps(enrichment, ensure_ascii=False) if enrichment else None
            
            # Mark as ready using raw SQL for enum
            session.execute(
                text("""
                    UPDATE properties 
                    SET data_status = 'ready', 
                        ai_enrichment_json = :enrichment,
                        last_cleaned_at = :now,
                        cleaning_error = NULL,
                        sector = :sector,
                        city = :city
                    WHERE id = :id
                """),
                {
                    "id": prop.id,
                    "enrichment": enrichment_json,
                    "now": datetime.utcnow(),
                    "sector": prop.sector,
                    "city": prop.city
                }
            )
            
            self.stats["processed"] += 1
            return True
            
        except Exception as e:
            session.execute(
                text("UPDATE properties SET data_status = 'error', cleaning_error = :err WHERE id = :id"),
                {"id": prop.id, "err": str(e)[:500]}
            )
            self.stats["errors"] += 1
            return False
    
    def run(self, limit: int = None) -> Dict[str, Any]:
        """Run the pipeline on pending properties."""
        print("=" * 60)
        print("🧹 JANITOR PIPELINE")
        print("=" * 60)
        
        with db_session() as session:
            pending = self.get_pending_properties(session, limit or self.batch_size)
            total = len(pending)
            
            if not pending:
                print("\n✅ No pending properties to process")
                return self.stats
            
            print(f"\n📋 Processing {total} properties...")
            
            for i, prop in enumerate(pending, 1):
                if i % 100 == 0 or i == total:
                    print(f"   Progress: {i}/{total} ({i*100//total}%)")
                
                self.process_property(session, prop)
            
            session.commit()
        
        print("\n" + "=" * 60)
        print("📊 SUMMARY")
        print(f"   Processed: {self.stats['processed']}")
        print(f"   Locations standardized: {self.stats['locations_standardized']}")
        print(f"   Errors: {self.stats['errors']}")
        print("=" * 60)
        
        return self.stats


def run_janitor(limit: int = None, enable_vision: bool = False):
    """CLI entry point for running the Janitor pipeline."""
    pipeline = JanitorPipeline(enable_vision=enable_vision)
    return pipeline.run(limit=limit)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Run the Janitor data cleaning pipeline")
    parser.add_argument("--limit", type=int, help="Max properties to process")
    parser.add_argument("--vision", action="store_true", help="Enable Vision AI analysis")
    
    args = parser.parse_args()
    run_janitor(limit=args.limit, enable_vision=args.vision)
