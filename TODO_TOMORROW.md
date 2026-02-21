# TODO List - 2026-02-09

## Priority 1: Incremental Scraping System 🔄

### Problem
Current scrapers re-scrape ALL properties on every run, wasting time on unchanged listings.

### Solution: Smart Incremental Scraping
**Goal:** Only scrape NEW listings + properties with price changes

#### Task 1.1: Implement "Latest Listings" Discovery
- [ ] **RemaxRD**: Sort API by date, stop when reaching known properties
  - Endpoint: `/api/properties?sort=date_desc&page=1`
  - Strategy: Scrape pages 1-5, check if `source_id` exists in DB
  - Stop condition: 2 consecutive pages with 100% known properties

- [ ] **Mudate**: Add discovery mode to scraper
  - Strategy: Check listing date/ID, skip if already in DB
  - Use `last_scraped_at` column to track freshness

- [ ] **MrHome**: Similar to Mudate

- [ ] **Plusval/TuCasa/Others**: Implement page-1 discovery first

#### Task 1.2: Add Incremental Scraping Flags
```python
# New scraper modes
python run_remaxrd.py --mode=new_only     # Only new listings
python run_remaxrd.py --mode=update       # Update existing (price tracking)
python run_remaxrd.py --mode=full         # Full re-scrape (current behavior)
```

#### Task 1.3: Database Schema Enhancement
```sql
-- Add tracking columns (if not exists)
ALTER TABLE properties ADD COLUMN IF NOT EXISTS last_scraped_at TIMESTAMP;
ALTER TABLE properties ADD COLUMN IF NOT EXISTS scrape_frequency VARCHAR(20) DEFAULT 'daily';
CREATE INDEX IF NOT EXISTS idx_last_scraped ON properties(last_scraped_at);
```

#### Task 1.4: Smart Scheduling
- [ ] Create `run_incremental_daily.py`:
  - New listings: ALL sources (fast, ~5-10 min)
  - Price updates: Properties scraped >7 days ago (rotating batch)
  - Full re-scrape: Once per month per source

**Estimated Time:** 3-4 hours

---

## Priority 2: React Landing Page + Property Search UI 🎨

### Design Goal
Modern, fast, mobile-first property search experience with map integration.

#### Task 2.1: Setup React + Vite Project
```bash
cd RealEstateScraper
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install @tanstack/react-query axios
npm install leaflet react-leaflet  # Map integration
npm install tailwindcss postcss autoprefixer
npm install @headlessui/react @heroicons/react
```

#### Task 2.2: Landing Page Components
- [ ] **Hero Section**
  - Search bar with autocomplete (locations, property types)
  - Background: Blurred property images carousel
  - CTA: "Encuentra tu hogar ideal" button

- [ ] **Quick Stats** (below hero)
  - Total properties available: 21,190
  - Cities covered: 15+
  - Average price: $XXX,XXX
  - New listings this week: XX

- [ ] **Featured Properties** (below stats)
  - 6-8 property cards (grid layout)
  - Image, price, location, bedrooms, bathrooms
  - Click → Property detail modal

- [ ] **Search Filters** (sidebar or dropdown)
  - Price range slider
  - Location (dropdown with all cities)
  - Property type (apartment, house, commercial)
  - Bedrooms/bathrooms
  - Amenities: Pool, parking, gym, security

- [ ] **Map View Toggle**
  - Switch between list view and map view
  - Leaflet map with property markers
  - Cluster markers for dense areas
  - Click marker → Property preview popup

#### Task 2.3: API Integration
- [ ] Connect to existing FastAPI backend (`/api/chat`, `/api/properties`)
- [ ] Add new endpoints if needed:
  - `GET /api/properties` - Paginated property list with filters
  - `GET /api/properties/featured` - Featured properties
  - `GET /api/stats` - Quick stats for hero section
  - `GET /api/locations` - List of all cities/sectors for autocomplete

#### Task 2.4: Polish & UX
- [ ] Responsive design (mobile, tablet, desktop)
- [ ] Loading skeletons for async data
- [ ] Image lazy loading
- [ ] Smooth transitions and animations
- [ ] Dark mode toggle (optional)
- [ ] Share property button (WhatsApp, Facebook)

**Design Inspiration:**
- Zillow.com (property cards)
- Airbnb (search filters, map view)
- Realtor.com (hero section)

**Estimated Time:** 6-8 hours (MVP), 2-3 days (polished)

---

## Priority 3: Backend API Enhancements 🔧

### Task 3.1: Add Pagination to Property Endpoints
```python
# api/routes/properties.py
@router.get("/properties")
def list_properties(
    page: int = 1,
    per_page: int = 20,
    price_min: Optional[int] = None,
    price_max: Optional[int] = None,
    city: Optional[str] = None,
    property_type: Optional[str] = None,
    bedrooms: Optional[int] = None,
    has_pool: Optional[bool] = None,
):
    # Return paginated results with total count
    pass
```

### Task 3.2: Add Geolocation Support
- [ ] Add `latitude`, `longitude` columns to `properties` table
- [ ] Geocode existing properties using OpenStreetMap Nominatim API
  - Free tier: 1 request/second
  - Batch script: `geocode_properties.py`
- [ ] Add map bounds filtering:
  ```python
  GET /api/properties?bounds=18.4,-70.0,19.0,-69.5
  ```

### Task 3.3: Add Featured/Highlighted Properties Logic
- [ ] Algorithm to select featured properties:
  - Recently added (last 7 days)
  - High quality (has images, complete data, enriched metadata)
  - Price diversity (show range of budgets)
  - Location diversity (different cities)
  - Good investment potential (from enrichment metadata)

**Estimated Time:** 3-4 hours

---

## Priority 4: RAG System Improvements 🧠

### Task 4.1: Query Analytics
- [ ] Create `logs/query_analytics.jsonl` to track:
  - User queries
  - Strategy used (SQL, semantic, hybrid)
  - Results count
  - Query time
  - User clicked on which properties (if tracked)

- [ ] Build simple dashboard to analyze:
  - Most common query types
  - Average query time
  - Success rate (queries with >0 results)
  - Popular locations, price ranges, property types

### Task 4.2: Query Suggestions
- [ ] Pre-compute popular queries based on DB data:
  ```python
  suggestions = [
      "Apartamentos en Piantini bajo $300,000",
      "Casas con piscina en zona turística",
      "Inversión: propiedades con alta rentabilidad",
      "Penthouses con vista al mar",
      # ...
  ]
  ```
- [ ] Show as chips below search bar on landing page

### Task 4.3: Result Ranking Improvements
- [ ] Add scoring factors:
  - Image quality (has images > 5)
  - Data completeness (all fields populated)
  - Enrichment confidence (metadata quality)
  - Recency (newer listings rank higher)
  - Price reasonableness (not outliers)

**Estimated Time:** 2-3 hours

---

## Priority 5: Image Optimization 📸

### Task 5.1: Generate Thumbnails
- [ ] Create multiple sizes for each image:
  - `thumbnail_small.jpg` (150x150) - for cards
  - `thumbnail_medium.jpg` (400x300) - for modals
  - `thumbnail_large.jpg` (800x600) - for detail pages

- [ ] Use Pillow library:
  ```python
  from PIL import Image

  def create_thumbnails(image_path):
      img = Image.open(image_path)

      # Small thumbnail
      img.thumbnail((150, 150))
      img.save("thumbnail_small.jpg")

      # Medium thumbnail
      img.thumbnail((400, 300))
      img.save("thumbnail_medium.jpg")
      # ...
  ```

### Task 5.2: Image CDN / Static Serving
- [ ] Serve images via FastAPI static files:
  ```python
  app.mount("/images", StaticFiles(directory="property_images"), name="images")
  ```

- [ ] Or setup CloudFlare CDN for faster delivery (free tier)
  - Point to your VPS images folder
  - Automatic caching and compression

**Estimated Time:** 2-3 hours

---

## Priority 6: Deployment & Production Setup 🚀

### Task 6.1: Environment Configuration
- [ ] Create `.env.production` with production settings
- [ ] Setup PostgreSQL on VPS (if not already)
- [ ] Configure nginx reverse proxy:
  ```nginx
  # Frontend (React)
  location / {
      root /var/www/frontend/dist;
      try_files $uri /index.html;
  }

  # Backend API
  location /api {
      proxy_pass http://localhost:8000;
  }

  # Images
  location /images {
      alias /var/www/property_images;
  }
  ```

### Task 6.2: Monitoring & Logging
- [ ] Setup PM2 for process management:
  ```bash
  pm2 start run_api.py --name realestate-api
  pm2 start run_incremental_daily.py --cron "0 */6 * * *"
  ```

- [ ] Setup logrotate for log files
- [ ] Add health check endpoint: `GET /api/health`

### Task 6.3: Domain & SSL
- [ ] Purchase domain (e.g., propiedadesrd.com)
- [ ] Setup CloudFlare DNS
- [ ] Enable SSL (Let's Encrypt via certbot)

**Estimated Time:** 3-4 hours

---

## Priority 7: Optional Enhancements 🎁

### Task 7.1: WhatsApp Integration
- [ ] Add "Contact via WhatsApp" button on property cards
- [ ] Pre-filled message:
  ```
  Hola, estoy interesado en la propiedad:
  {property_title}
  Precio: ${price}
  {property_url}
  ```

### Task 7.2: Email Alerts
- [ ] Allow users to save searches
- [ ] Email daily/weekly with new properties matching criteria
- [ ] Use SendGrid free tier (100 emails/day)

### Task 7.3: Favorites / Saved Properties
- [ ] Add localStorage-based favorites (no login required)
- [ ] Show "❤️ Saved" badge on favorited properties
- [ ] Dedicated "My Favorites" page

### Task 7.4: Share Property
- [ ] Generate shareable URLs: `/property/{id}`
- [ ] Open Graph meta tags for rich previews (WhatsApp, Facebook)
- [ ] Copy link button

**Estimated Time:** 2-3 hours each

---

## Summary Timeline

| Priority | Task | Time | Status |
|----------|------|------|--------|
| P1 | Incremental Scraping System | 3-4h | ⏳ Tomorrow |
| P2 | React Landing Page (MVP) | 6-8h | ⏳ Tomorrow |
| P3 | Backend API Enhancements | 3-4h | ⏳ Tomorrow |
| P4 | RAG System Improvements | 2-3h | 📅 Next |
| P5 | Image Optimization | 2-3h | 📅 Next |
| P6 | Deployment & Production | 3-4h | 📅 Next |
| P7 | Optional Enhancements | 2-3h each | 📅 Later |

**Tomorrow's Focus:**
1. Morning: Incremental scraping (3-4h)
2. Afternoon/Evening: React landing page MVP (6-8h)
3. If time: Backend API pagination (1-2h)

**Total estimated:** 10-14 hours for core functionality

---

## Tech Stack Summary

**Frontend:**
- React 18 + TypeScript
- Vite (build tool)
- TailwindCSS (styling)
- React Query (data fetching)
- Leaflet (maps)
- Headless UI (components)

**Backend:**
- FastAPI (existing)
- PostgreSQL 18 (existing)
- Gemini 2.0 Flash (RAG, existing)

**Infrastructure:**
- VPS (existing)
- Nginx (reverse proxy)
- PM2 (process manager)
- CloudFlare (CDN + SSL)

---

## Notes

- Check `complete_refresh.log` in the morning to verify overnight scraping completed
- Enrichment should be at ~100% by morning
- All 21k properties will have metadata for better search results
- Landing page will showcase the full power of the RAG system

---

## Questions to Consider

1. **Domain name:** What should the website be called?
   - propiedadesrd.com
   - buscadorinmobiliario.do
   - casasdr.com

2. **Monetization:** How to make money?
   - Lead generation (charge agents for contact info)
   - Premium listings (highlight certain properties)
   - Ads (Google AdSense)
   - Freemium API access

3. **Branding:** Logo, colors, tagline?
   - Professional vs. modern/casual?
   - Target market: buyers, renters, investors, or all?

4. **Legal:** Terms of service, privacy policy, data usage?
   - Scraped data - attribution to original sources
   - User data collection (if any)
