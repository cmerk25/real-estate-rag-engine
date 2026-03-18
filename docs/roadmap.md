# Enterprise RAG Roadmap: RealEstateScraper

> **Role**: RAG Specialist / AI Architect
> **Objective**: Transform current "Toy RAG" (Text-to-SQL + Regex) into a **Production Semantic Search Engine**.
> **Core Philosophy**: "Hybrid is King." We cannot rely solely on Vectors (bad at precision) or SQL (bad at nuance).

---

## 🏗️ Phase 1: The Vector Foundation (Critical Path)
*Current Status*: **Stubbed/Fake**. We are pretending to do vector search using `ILIKE` keywords. This is the bottleneck.

### 1.1 Infrastructure & Embeddings
- [ ] **Activate pgvector**:
  - Migration: `CREATE EXTENSION vector;`
  - Columns: Add `embedding_desc vector(768)` (using Google PaLM/Gemini dims).
- [ ] **Embedding Service (`services/rag/embeddings.py`)**:
  - **Model Selection**: `models/embedding-001` (Gemini) is standard, but `bge-m3` or `all-MiniLM-L6-v2` (Local - SentenceTransformers) are cheaper/faster for 50k rows. 
  - *Recommendation*: **SentenceTransformers (Local)** to avoid per-row API costs on re-indexing.
- [ ] **Ingestion Pipeline**:
  - `ChunkingStrategy`: Do not embed raw HTML. 
  - *Pattern*: `Title + " | " + Sector + " | " + Cleaned Description + " | Features: " + Tags`
  - Create `services/rag/indexer.py` to manage backfilling/incremental updates.

### 1.2 "True" Vector Search
- [ ] **Cosine Similarity SQL**:
  ```sql
  SELECT id, 1 - (embedding_desc <=> :query_vector) as similarity
  FROM properties
  WHERE 1 - (embedding_desc <=> :query_vector) > 0.65 -- Cutoff threshold
  ORDER BY similarity DESC LIMIT 50;
  ```

---

## 🧠 Phase 2: Advanced Hybrid Architecture
*The `router.py` is currently a rigid switch statement. We need a "Soft Merger".*

### 2.1 Parallel Execution Strategy
- [ ] **Discard the Boolean Router**: Currently, we pick *one* path.
- [ ] **New Logic**: Always run **BOTH** (SQL + Vector) in parallel threads.
  - *SQL* enforces hard constraints (Price < $200k, Sector = Piantini).
  - *Vector* finds the "vibe" (Spacious, modern, quiet).

### 2.2 Reciprocal Rank Fusion (RRF)
- [ ] **Implement RRF** in `services/rag/synthesizer.py`:
  - Instead of simple appending, scoring is: $Score = \frac{1}{k + rank_{sql}} + \frac{1}{k + rank_{vector}}$
  - This boosts properties found by **both** methods significantly.

### 2.3 Pre-Filtering (Metadata Filtering)
- [ ] **Hybrid Filter**: "Luxury apartments in Piantini under $1M"
  - **SQL Filter**: `WHERE sector='Piantini' AND price < 1000000`
  - **Vector Search**: Search "Luxury apartment" *inside* that filtered subset.
  - *Why*: Vectors are terrible at "greater than/less than" math. SQL handles constraints; Vectors handle descriptors.

---

## 💎 Phase 3: Metadata Enrichment (The "Secret Sauce")
*Garbage In, Garbage Out. Scraped descriptions are messy prose. We need structured Booleans.*

### 3.1 LLM Extractor Service (`services/enrichment.py`)
- [ ] **One-time Batch Job**: Use `gemini-1.5-flash` (cheap/fast) to extract JSON from Description:
  - `has_pool` (bool)
  - `is_investment_ready` (bool) - ("airbnb friendly", "alta rentabilidad")
  - `view_type` (ocean, city, mountain, none)
  - `security_level` (gated, doorman, cameras)
  - `noise_level` (quiet, busy)
- [ ] **Store in JSONB**: Add column `features_extracted` (JSONB) to `properties`.
- [ ] **Enable Filters**: Allow users to query: "Investment properties only" (a purely semantic concept mapped to a boolean).

---

## 📊 Phase 4: Evaluation & Observability
*How do we know it's working? "It feels better" is not a metric.*

### 4.1 TruLens / RAGAS Setup
- [ ] **Golden Dataset**: Curate 50 pairs of `(Query, List[Ideal_Property_IDs])`.
- [ ] **Metrics**:
  - **HitRate@5**: % of times the right house is in top 5.
  - **Faithfulness**: Does the LLM answer actually match the retrieved rows? (Prevent hallucinations).
  - **Relevance**: semantic similarity between Query and Retrieved Chunks.

---

## 🔮 Phase 5: Agentic Features (Future)
- [ ] **ReQuerying**: If `total_results == 0`, the LLM should be allowed to *rewrite* its own query (e.g., removing the "Price" constraint) and try again automatically.
- [ ] **Cross-Encoder Re-Ranking**: Use a `cross-encoder/ms-marco-MiniLM-L-6-v2` to score the final top 20 candidates before sending to LLM. (Slow but incredibly accurate).

---

## 🚀 Immediate Action Plan (Next 24 Hours)

1.  **Stop the bleeding**: The current `vector_search.py` is misleading. Rename it `keyword_fallback.py`.
2.  **Schema Change**: Apply the `vector` extension and add the column.
3.  **Embeddings Script**: Write the script to embed the newest 100 properties as a visible POC.
