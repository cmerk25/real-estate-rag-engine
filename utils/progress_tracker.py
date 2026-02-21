"""
Progress Tracker for Real Estate Scrapers
Allows scrapers to resume from where they stopped.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any


class ProgressTracker:
    """Track scraping progress for resume capability"""
    
    def __init__(self, site_name: str, listing_type: str = "all", base_dir: str = None):
        """
        Initialize progress tracker.
        
        Args:
            site_name: Name of the site being scraped (e.g., 'tucasard', 'mudate')
            listing_type: Type of listing ('sale', 'rent', 'all')
            base_dir: Base directory for progress files (defaults to project root/progress)
        """
        self.site_name = site_name
        self.listing_type = listing_type
        
        # Set up progress directory
        if base_dir:
            self.progress_dir = Path(base_dir)
        else:
            # Default to progress/ in project root
            self.progress_dir = Path(__file__).parent.parent / "progress"
        
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        self.progress_file = self.progress_dir / f"{site_name}_{listing_type}.json"
        
    def load_progress(self) -> Optional[Dict[str, Any]]:
        """Load existing progress from file"""
        if not self.progress_file.exists():
            return None
            
        try:
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"⚠️ Error loading progress file: {e}")
            return None
    
    def save_progress(
        self,
        current_page: int,
        last_url: str = None,
        properties_scraped: int = 0,
        extra_data: Dict[str, Any] = None
    ) -> None:
        """
        Save current progress to file.
        
        Args:
            current_page: The current page number being scraped
            last_url: URL of the last property scraped
            properties_scraped: Total properties scraped so far
            extra_data: Any additional data to store
        """
        progress = {
            "site": self.site_name,
            "listing_type": self.listing_type,
            "last_page": current_page,
            "last_url": last_url,
            "properties_scraped": properties_scraped,
            "updated_at": datetime.now().isoformat()
        }
        
        if extra_data:
            progress.update(extra_data)
        
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress, f, indent=2, ensure_ascii=False)
        except IOError as e:
            print(f"⚠️ Error saving progress: {e}")
    
    def get_resume_point(self) -> tuple:
        """
        Get the page and URL to resume from.
        
        Returns:
            Tuple of (start_page, last_url, properties_count) or (1, None, 0) if no progress
        """
        progress = self.load_progress()
        if progress:
            return (
                progress.get("last_page", 1),
                progress.get("last_url"),
                progress.get("properties_scraped", 0)
            )
        return (1, None, 0)
    
    def mark_complete(self, total_properties: int = 0) -> None:
        """Mark the scraping as complete"""
        progress = self.load_progress() or {}
        progress.update({
            "status": "completed",
            "total_properties": total_properties,
            "completed_at": datetime.now().isoformat()
        })
        
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress, f, indent=2, ensure_ascii=False)
            print(f"✅ Progress marked complete: {self.progress_file.name}")
        except IOError as e:
            print(f"⚠️ Error saving completion status: {e}")
    
    def reset(self) -> None:
        """Delete progress file to start fresh"""
        if self.progress_file.exists():
            self.progress_file.unlink()
            print(f"🔄 Progress reset for {self.site_name} ({self.listing_type})")
    
    def display_status(self) -> None:
        """Print current progress status"""
        progress = self.load_progress()
        if progress:
            print(f"\n📊 Progress for {self.site_name} ({self.listing_type}):")
            print(f"   Last page: {progress.get('last_page', 'N/A')}")
            print(f"   Properties: {progress.get('properties_scraped', 0)}")
            print(f"   Updated: {progress.get('updated_at', 'N/A')}")
            if progress.get('status') == 'completed':
                print(f"   ✅ Completed!")
        else:
            print(f"\n📊 No progress found for {self.site_name} ({self.listing_type})")


# Quick test
if __name__ == "__main__":
    tracker = ProgressTracker("test_site", "sale")
    tracker.save_progress(5, "http://example.com/prop/123", 47)
    tracker.display_status()
    print("\nLoaded:", tracker.load_progress())
    print("Resume point:", tracker.get_resume_point())
    tracker.reset()
