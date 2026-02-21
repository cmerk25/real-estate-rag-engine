
import os
import time
import json
import logging
import requests
from io import BytesIO
from PIL import Image
from dotenv import load_dotenv
import google.generativeai as genai

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Load Database
from core.database import db_session
from core.models import Property

# Load Config
load_dotenv()
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

# --- CONFIG (FREE TIER SAFE) ---
RATE_LIMIT_DELAY = 15  # Seconds between requests (Safe for 15 RPM limits)
MAX_DAILY_REQUESTS = 50 # Prevent abuse
TARGET_MODEL = "gemini-2.5-flash"

if not GEMINI_KEY:
    logging.error("❌ GEMINI_API_KEY not found in .env")
    exit(1)

genai.configure(api_key=GEMINI_KEY)

def analyze_image(image_url):
    """Download and analyze image with Gemini Vision"""
    try:
        # Download Image
        response = requests.get(image_url, timeout=10)
        if response.status_code != 200:
            logging.warning(f"Failed to download image: {image_url}")
            return None
            
        img_data = response.content
        image = Image.open(BytesIO(img_data))
        
        # Call Gemini
        model = genai.GenerativeModel(TARGET_MODEL)
        prompt = """
        Analyze this real estate listing photo. 
        Return a valid JSON object with these keys:
        {
            "ai_tags": ["list", "of", "5", "tags", "e.g. Modern, Fixer Upper, Pool"],
            "room_type": "Kitchen/Bedroom/Exterior/etc",
            "quality_score": 5 (1-10 scale rating of the property condition),
            "renovation_needed": boolean
        }
        Only return the JSON.
        """
        
        response = model.generate_content([prompt, image])
        text = response.text.replace('```json', '').replace('```', '').strip()
        data = json.loads(text)
        return data

    except Exception as e:
        logging.error(f"AI Analysis Failed: {e}")
        return None

def run_enrichment():
    logging.info(f"🚀 Starting AI Enrichment (Rate Limit: {RATE_LIMIT_DELAY}s)")
    
    with db_session() as session:
        # batch query: find 50 properties with image but NO ai_analysis in features_json
        # Note: This is a simplified check. A proper JSON query would be better but depends on DB.
        # Here we just iterate and check python side for simplicity in this script.
        properties = session.query(Property).filter(
            Property.main_image_url.isnot(None)
        ).limit(MAX_DAILY_REQUESTS * 2).all() # Fetch extra to filter
        
        processed_count = 0
        
        for prop in properties:
            if processed_count >= MAX_DAILY_REQUESTS:
                logging.info("🛑 Daily limit reached.")
                break
                
            # Check if already analyzed
            current_features = {}
            if prop.features_json:
                try:
                    current_features = json.loads(prop.features_json)
                except:
                    current_features = {}
            
            if "ai_analysis" in current_features:
                continue # Skip already processed
            
            logging.info(f"📸 Analyzing Property ID {prop.id}: {prop.title[:30]}...")
            
            ai_result = analyze_image(prop.main_image_url)
            
            if ai_result:
                # Update DB
                current_features["ai_analysis"] = ai_result
                prop.features_json = json.dumps(current_features)
                session.commit()
                logging.info(f"   ✅ Enriched! Tags: {ai_result.get('ai_tags')}")
                processed_count += 1
                
                # RATE LIMIT WAIT
                logging.info(f"   ⏳ Waiting {RATE_LIMIT_DELAY}s (Free Tier Safety)...")
                time.sleep(RATE_LIMIT_DELAY)
            else:
                logging.warning("   ⚠️ Verification failed or no result.")

    logging.info("✨ Enrichment Cycle Complete.")

if __name__ == "__main__":
    run_enrichment()
