"""
AI Property Enhancer - Live Validation During Scraping
Validates and enriches properties with AI as they're scraped
"""
import json
import logging
from typing import Dict, Any, Optional
from services.janitor.groq_validator import validate_property_with_groq

logger = logging.getLogger(__name__)


class AIPropertyEnhancer:
    """
    Enhances scraped property data with AI validation
    Use this DURING scraping to get complete data in one pass
    """

    def __init__(self, groq_api_key: str = None, source_name: str = "unknown"):
        self.groq_api_key = groq_api_key
        self.source_name = source_name
        self.validated_count = 0
        self.failed_count = 0
        self.extracted_beds = 0
        self.extracted_baths = 0
        self.extracted_size = 0
        self.cleaned_descriptions = 0
        self.filtered_images = 0

    def enhance(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enhance property data with AI validation
        Returns enhanced data dict
        """
        if not self.groq_api_key or not data:
            return data

        try:
            title = data.get('title', 'Unknown')[:50]
            logger.info(f"🤖 [{self.source_name}] AI enhancing: {title}")

            # Prepare property data for AI
            property_data = {
                'title': data.get('title', ''),
                'description': data.get('description', ''),
                'price': data.get('price', 0),
                'bedrooms': data.get('bedrooms', 0),
                'bathrooms': data.get('bathrooms', 0),
                'size_m2': data.get('size_m2', 0),
                'city': data.get('city', ''),
                'sector': data.get('sector', ''),
                'image_urls': self._serialize_images(data.get('images', [])),
            }

            # Call Groq AI
            ai_result = validate_property_with_groq(
                property_id=0,  # Temporary ID
                property_data=property_data,
                api_key=self.groq_api_key
            )

            if ai_result and ai_result.get('success'):
                # Merge AI results back into data
                data = self._merge_ai_results(data, ai_result.get('updates', {}))
                self.validated_count += 1
            else:
                logger.warning(f"  ⚠️ AI validation failed for {title}")
                self.failed_count += 1

        except Exception as e:
            logger.error(f"AI enhancement error: {e}")
            self.failed_count += 1

        return data

    def _serialize_images(self, images) -> str:
        """Convert images to JSON string for AI"""
        if isinstance(images, str):
            return images
        elif isinstance(images, list):
            return json.dumps(images)
        else:
            return "[]"

    def _merge_ai_results(self, data: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
        """Merge AI validation results back into property data"""

        # Extract missing bedrooms
        if updates.get('bedrooms') and not data.get('bedrooms'):
            data['bedrooms'] = updates['bedrooms']
            self.extracted_beds += 1
            logger.info(f"  ✓ AI extracted bedrooms: {updates['bedrooms']}")

        # Extract missing bathrooms
        if updates.get('bathrooms') and not data.get('bathrooms'):
            data['bathrooms'] = updates['bathrooms']
            self.extracted_baths += 1
            logger.info(f"  ✓ AI extracted bathrooms: {updates['bathrooms']}")

        # Extract missing size
        if updates.get('size_m2') and not data.get('size_m2'):
            data['size_m2'] = updates['size_m2']
            self.extracted_size += 1
            logger.info(f"  ✓ AI extracted size: {updates['size_m2']} m²")

        # Clean description
        if updates.get('cleaned_description'):
            original_len = len(data.get('description', ''))
            cleaned_len = len(updates['cleaned_description'])
            if cleaned_len < original_len * 0.95:  # Only if significant cleaning
                data['description'] = updates['cleaned_description']
                self.cleaned_descriptions += 1
                logger.info(f"  ✓ AI cleaned description ({original_len} → {cleaned_len} chars)")

        # Filter images (remove agent photos/logos)
        if updates.get('filtered_images'):
            try:
                filtered = json.loads(updates['filtered_images'])
                original_count = len(data.get('images', []))
                if len(filtered) < original_count:
                    data['images'] = filtered
                    self.filtered_images += 1
                    logger.info(f"  ✓ AI filtered images: {original_count} → {len(filtered)}")
            except json.JSONDecodeError:
                pass

        # Extract features
        if updates.get('features_extracted'):
            data['features_extracted'] = updates['features_extracted']
            logger.info(f"  ✓ AI extracted features")

        # Extract location if missing
        if updates.get('city') and not data.get('city'):
            data['city'] = updates['city']
            logger.info(f"  ✓ AI extracted city: {updates['city']}")

        if updates.get('sector') and not data.get('sector'):
            data['sector'] = updates['sector']
            logger.info(f"  ✓ AI extracted sector: {updates['sector']}")

        return data

    def get_stats(self) -> Dict[str, int]:
        """Get enhancement statistics"""
        return {
            'validated': self.validated_count,
            'failed': self.failed_count,
            'extracted_beds': self.extracted_beds,
            'extracted_baths': self.extracted_baths,
            'extracted_size': self.extracted_size,
            'cleaned_descriptions': self.cleaned_descriptions,
            'filtered_images': self.filtered_images,
        }

    def print_stats(self):
        """Print enhancement statistics"""
        stats = self.get_stats()
        print("")
        print("🤖 AI Enhancement Stats:")
        print(f"  ✓ Properties validated: {stats['validated']}")
        print(f"  ✗ Validation failed: {stats['failed']}")
        print(f"  📍 Bedrooms extracted: {stats['extracted_beds']}")
        print(f"  🚿 Bathrooms extracted: {stats['extracted_baths']}")
        print(f"  📏 Sizes extracted: {stats['extracted_size']}")
        print(f"  📝 Descriptions cleaned: {stats['cleaned_descriptions']}")
        print(f"  🖼️ Image sets filtered: {stats['filtered_images']}")
        print("")
