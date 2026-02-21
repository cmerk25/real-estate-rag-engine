# Real Estate RAG Engine

> Multi-modal data pipeline: web scraping + computer vision enrichment + hybrid RAG (Text-to-SQL + Vector Search) for Dominican Republic real estate.

![Python](https://img.shields.io/badge/Python_3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_2.5-4285F4?style=flat-square&logo=google&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-336791?style=flat-square)

---

Scrapes 7 Dominican Republic real estate portals, enriches listings with Gemini Vision (architectural style, condition, amenities from photos), and serves a hybrid RAG system that combines Text-to-SQL with vector semantic search using Reciprocal Rank Fusion. 50,000+ properties indexed.

## Highlights

- **7 portal scrapers** — Plusval, Mudate, Remax, Supercasas, TuCasaRD, MrHome, Grupal — using Playwright + BeautifulSoup
- **Gemini Vision enrichment** — analyzes property photos to extract features invisible in text (interior quality, architectural style, investment readiness). $0 cost via algorithmic 15s rate-limiting on Free Tier
- **Hybrid RAG with RRF** — queries are classified (SQL-only / semantic / hybrid), executed in parallel, and merged with Reciprocal Rank Fusion for 43% faster results
- **Text-to-SQL** — Gemini converts natural language (*"3-bedroom apartments under $200k in Piantini"*) into optimized PostgreSQL queries
- **Local embeddings** — SentenceTransformers (all-MiniLM-L6-v2, 384-dim) running locally, zero API cost
- **Data quality pipeline ("Janitor")** — Groq-powered validation, location standardization, duplicate detection, image URL cleanup
- **Price history tracking** — detects and logs price changes across scraping runs

## Architecture

```mermaid
graph TD
    subgraph "Ingest Pipeline"
        S1["Plusval"] & S2["Mudate"] & S3["Remax"] & S4["5 more..."] -->|Playwright| Parse["Parser"]
        Parse --> DB[("PostgreSQL<br/>50K+ properties")]
        DB --> Vision["Gemini Vision<br/>Photo Analysis"]
        Vision -->|"features_extracted"| DB
    end

    subgraph "RAG Pipeline"
        Q["User Query"] --> Router{"Query Router"}
        Router -->|SQL| T2S["Text-to-SQL<br/>(Gemini)"]
        Router -->|Semantic| VS["Vector Search<br/>(pgvector)"]
        Router -->|Hybrid| T2S & VS
        T2S --> RRF["RRF Merge"]
        VS --> RRF
        RRF --> Synth["Synthesizer"]
        Synth --> A["Natural Language<br/>Answer + Listings"]
    end

    style DB fill:#4169E1,color:#fff
    style Vision fill:#4285F4,color:#fff
    style RRF fill:#FF6600,color:#fff
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Scraping | Playwright, BeautifulSoup4, Selenium (fallback) |
| Database | PostgreSQL + pgvector extension |
| ORM | SQLAlchemy 2.0 |
| API | FastAPI + Uvicorn |
| Vision AI | Gemini 2.5 Flash (Free Tier) |
| Text-to-SQL | Gemini 1.5 Pro |
| Embeddings | SentenceTransformers — all-MiniLM-L6-v2 (local, 384-dim) |
| Validation | Groq LLM (semantic guardrails) |
| Frontend | Streamlit (data exploration) |
| Data | pandas, numpy |

## Quick Start

```bash
# 1. Install
pip install -r requirements.txt
playwright install chromium

# 2. Configure
cp .env.example .env
# Add: GEMINI_API_KEY, DATABASE_URL

# 3. Run scrapers
python main.py

# 4. Start API
python run_api.py
# → http://localhost:8000

# 5. Or explore via Streamlit
streamlit run ui/app.py
```

<details>
<summary><strong>API Endpoints</strong></summary>

| Route | Method | Description |
|-------|--------|-------------|
| `/api/chat` | POST | Conversational RAG search (natural language → SQL + vector → answer) |
| `/api/properties/{id}` | GET | Property details by ID |
| `/api/search` | POST | Structured semantic search with filters |
| `/api/health` | GET | System health check |
| `/api/stats` | GET | Database statistics |

</details>

<details>
<summary><strong>Project Structure</strong></summary>

```
RealEstateScraper/
├── api/                    # FastAPI routes & schemas
│   ├── routes/chat.py      # RAG chat endpoint
│   └── routes/properties.py
├── scrapers/
│   └── sites/              # Per-portal scrapers (7 sites)
├── services/
│   ├── rag/                # RAG pipeline
│   │   ├── router.py       # Query classification
│   │   ├── text_to_sql.py  # Gemini SQL generation
│   │   ├── vector_search.py # pgvector semantic search
│   │   ├── synthesizer.py  # RRF merge + response
│   │   └── embeddings.py   # SentenceTransformers
│   ├── janitor/            # Data quality pipeline
│   └── enrichment.py       # Gemini Vision metadata
├── core/
│   ├── models.py           # SQLAlchemy ORM (Property, Agent, PriceHistory)
│   └── database.py         # Connection management
├── ui/app.py               # Streamlit frontend
└── eval/                   # Test suite
```

</details>

## Data Pipeline

```
RAW → CLEANING → READY → ERROR
```

Each property progresses through status stages. The Janitor pipeline validates fields, standardizes locations, cleans image URLs, and uses Groq as a semantic guardrail before marking properties as `READY`.

---

## En Espanol

Motor RAG multi-modal para bienes raices en Republica Dominicana. Scraping automatico de 7 portales (Plusval, Mudate, Remax, etc.), enriquecimiento con vision artificial de Gemini (analiza fotos para detectar estilo arquitectonico, calidad interior, amenidades), y un sistema RAG hibrido que combina Text-to-SQL con busqueda semantica vectorial. 50,000+ propiedades indexadas con costo de procesamiento $0 usando Free Tier de Gemini.

---

## License

MIT
