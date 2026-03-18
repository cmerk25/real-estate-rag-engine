# Master Project Roadmap: RealEstateScraper to SaaS Platform

This document merges the **Product Vision** (Business Phases) with the **Technical Architecture** (Engineering Reality), focusing on a **SaaS Data Platform** (API-First).

> **Architect's Assessment**: We are pivoting to a **pure SaaS data platform**. This simplifies the frontend significantly (no complex map clustering or geocoding headaches) but increases the need for robust **API Management, Metering, and Multi-tenancy**.

---

## 🏛️ Phase 1: Data Foundation (Status: 90% Complete)
*Goal: High-quality, searchable data inventory.*
- [x] **Multi-source Scraping**: 7 sources, ~20k properties.
- [x] **Image Pipeline**: Downloading and storage.
- [x] **Janitor/Cleaning**: Basic standardization.
- [ ] **Data Enrichment (Critical)**:
    - **Vector Embeddings**: Generate embeddings for "Vibe Search" (Quiet, Modern, Luxury).
    - **Metadata Extraction**: Use LLMs to standardize features (Pool=True, Security=True).
    - **Deduplication**: Finalize the "Same Property, Different Broker" logic.

---

## 🔌 Phase 2: The SaaS API Layer (The Product)
*Goal: FastAPI backend serving high-value data as a service.*
*Timeframe: 3-5 Days*

### Core Tech Stack
- **Framework**: FastAPI (Async, Pydantic).
- **DB Driver**: SQLAlchemy (Async) + SQLModel.
- **Search Engine**: **Hybrid RAG** (SQL + Vector).
- **Auth/Monetization**: **Stripe + API Keys** (Key management is core to SaaS).

### Endpoints Structure
| Endpoint | Method | Purpose | Technical Note |
| :--- | :--- | :--- | :--- |
| `/api/v1/properties/search` | POST | Power Search | **Hybrid RAG** (SQL filters + Vector Vibe). The core value prop. |
| `/api/v1/properties/{id}` | GET | Details | Returns full metadata & standardized feature list. |
| `/api/v1/market/valuation` | GET | Price Analysis | Statistical analysis of similar properties (Price/m²). |
| `/api/v1/leads/match` | POST | Lead Matching | "I have a buyer for X" -> Returns matching properties. |

### ⚠️ Critical Architecture Decisions (SaaS Specific)
1.  **API Key Metering**: You need to track usage per key (e.g., "Developer Plan" = 1000 requests/day).
    - *Tool*: Redis or bespoke `api_keys` table with usage counters.
2.  **Rate Limiting**: Strict per-IP and per-Key limits.
3.  **Authentication**: OAuth2/JWT for the Agency Dashboard, API Keys for programmatic access.

---

## 💻 Phase 3: Frontend Dashboard (Saas Console)
*Goal: Admin panel for Agencies/Developers to manage their subscription & data.*
*Timeframe: 1-2 Weeks*

### Key Features
- **Data Explorer**: Grid/List view to browse the database (No Map).
- **Smart Search Bar**: Interface to test the RAG search capabilities.
- **API Playground**: Swagger/Redoc integration for devs to test endpoints.
- **Usage Metrics**: "You have used 450/1000 searches this month."

---

## 🤝 Phase 4: CRM & Lead Intelligence (The Upsell)
*Goal: High-value tools for Real Estate Agencies.*

### Logic
- **Automated Property Matching**: Agent inputs a lead's requirements -> System monitors daily scrapes -> Emails Agent when a match is found.
- **Market Alerts**: "The average price in Piantini just dropped 2%."

---

## 🏢 Phase 5: Agency White-Label (B2B Enterprise)
*Goal: Powering other people's businesses.*

### Multi-Tenancy Strategy
- **Agency Accounts**: Agents sign up under an "Agency Organization".
- **Team Management**: "Agency Admin" can see what their agents are searching for.
- **Row Level Security**: Segregate private agency data (leads) from public scraped data (properties).

---

## 🚀 Immediate Execution Plan (Next 48h)

1.  **Database Upgrade**:
    - Enable `vector` extension (for RAG).
    - Create `api_keys` table for authentication.
2.  **FastAPI Scaffold**:
    - Init `backend/` folder.
    - Setup `alembic` for migrations.
    - Create `Property` Pydantic models.
3.  **Embeddings Script**: Backfill embeddings so the "Power Search" actually works.
