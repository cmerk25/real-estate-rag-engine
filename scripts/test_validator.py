"""Quick test of the AI validator on 1 property."""
from dotenv import load_dotenv
load_dotenv()

import traceback
from sqlalchemy import text
from core.database import engine
from services.janitor.data_validator import validate_property_with_ai, apply_corrections

with engine.connect() as conn:
    r = conn.execute(text(
        "SELECT id, title, description, price, price_currency, "
        "listing_type::text, property_type::text, "
        "bedrooms, bathrooms, construction_size, lot_size, parking_spots, "
        "features_json, source_site "
        "FROM properties WHERE data_status = 'raw' AND status = 'available' LIMIT 1"
    ))
    columns = list(r.keys())
    row = r.fetchone()
    
    if row:
        prop = dict(zip(columns, row))
        print(f"Property: {prop['id']} - {prop['title'][:60]}")
        print(f"Current: beds={prop['bedrooms']}, baths={prop['bathrooms']}, "
              f"size={prop['construction_size']}, price={prop['price']}")
        print()
        
        result = validate_property_with_ai(prop)
        if result:
            import json
            print("AI corrections:")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            
            print("\nApplying corrections...")
            try:
                success = apply_corrections(prop['id'], result, conn)
                conn.commit()
                print(f"Applied: {success}")
            except Exception as e:
                print(f"ERROR applying: {e}")
                traceback.print_exc()
        else:
            print("AI returned None - check logs above")
    else:
        print("No raw properties found")
