# LLM Integration Suggestions for RealEstateScraper

> **Analysis Date**: February 2026
> **Based on**: Database schema (`core/models.py`), existing RAG infrastructure (`services/rag/`), and roadmap

---

## TL;DR - My Recommendations

| Approach | Verdict | Reasoning |
|----------|---------|-----------|
| **Fine-tuning** | **NO** | Overkill. Your task is retrieval, not teaching the model new knowledge. |
| **RAG** | **YES** | Already the right path. Upgrade from keyword to vector search. |
| **LangChain** | **SKIP** | Adds complexity without value for your use case. Direct API calls are cleaner. |

---

## 1. Why NOT Fine-Tuning

Fine-tuning is for when you need the model to:
- Learn a **new style** (e.g., write like a specific author)
- Learn **domain-specific reasoning** (e.g., medical diagnosis patterns)
- Learn **proprietary knowledge** baked into weights

**Your case**: You need the LLM to *answer questions about your data*, not learn new reasoning. The property data changes constantly (new listings, price updates). Fine-tuning would:
- Require re-training every time data changes
- Cost $500-5000+ per training run
- Risk "hallucinating" outdated listings

**Bottom line**: RAG gives you fresh data at query time. Fine-tuning bakes stale data into weights.

---

## 2. RAG is the Right Approach (You're 60% There)

### What You Already Have (Good Foundation)
```
services/rag/
├── router.py        # Query classification (SQL/Semantic/Hybrid)
├── text_to_sql.py   # Natural language -> SQL
├── vector_search.py # Keyword fallback (pgvector stub ready)
├── synthesizer.py   # Result combination
```

### What's Missing (Critical Gaps)

#### Gap 1: Real Vector Search (High Priority)
Your `vector_search.py` is currently ILIKE keyword matching pretending to be semantic search.

**Recommended Stack**:
```
PostgreSQL + pgvector extension
    ↓
SentenceTransformers (local embeddings)
    Model: "all-MiniLM-L6-v2" (384 dims) or "bge-m3" (1024 dims)
    ↓
Store embeddings in: properties.embedding vector(384)
```

**Why local embeddings over API**:
- 50k+ properties = $50-200 in API costs per full re-index
- Local runs in <5 minutes on CPU
- No rate limits, no network latency

#### Gap 2: Hybrid Search with RRF (Medium Priority)
Your roadmap mentions this, and it's correct. Vectors alone fail on:
- "under $200k" (math)
- "in Piantini" (exact match)
- "3+ bedrooms" (numeric filters)

**Pattern**:
```python
# Parallel execution
sql_results = text_to_sql(query)      # Hard constraints
vector_results = vector_search(query)  # Semantic "vibe"

# Reciprocal Rank Fusion
merged = rrf_merge(sql_results, vector_results, k=60)
```

#### Gap 3: Metadata Enrichment (The "Secret Sauce")
Your descriptions are messy Spanish/English prose. Extract structured booleans once:

```json
{
  "has_pool": true,
  "is_investment_ready": true,
  "view_type": "ocean",
  "noise_level": "quiet",
  "near_beach": true
}
```

Store in the existing `ai_enrichment_json` column. Then users can filter: "Investment properties with ocean views" - which becomes a simple JSON query, not a vibe match.

**Model for extraction**: `gemini-1.5-flash` (cheap, fast, good at structured output)

---

## 3. Why NOT LangChain (For Your Case)

LangChain is useful when you need:
- Complex agent loops with tool use
- Chaining multiple LLM calls with memory
- Pre-built integrations with 100+ vector stores

**Your case is simpler**:
- Single-turn Q&A (no multi-step reasoning)
- One vector store (PostgreSQL)
- Clear flow: Query -> Retrieve -> Synthesize

**Direct approach is cleaner**:
```python
# You already have this pattern in synthesizer.py
def answer_query(user_query: str) -> str:
    strategy = router.get_search_strategy(user_query)

    if strategy["type"] == "sql":
        results = text_to_sql(user_query)
    elif strategy["type"] == "semantic":
        results = vector_search(user_query)
    else:
        results = hybrid_search(user_query)

    prompt = f"Based on these properties: {results}\nAnswer: {user_query}"
    return llm.generate(prompt)
```

Adding LangChain would give you:
- 50+ new dependencies
- Abstraction layers hiding what's happening
- Debugging nightmares when chains fail
- No real benefit for single-turn retrieval

---

## 4. Recommended Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    User Query                           │
│         "Modern 2BR apartment in Piantini under $300k"  │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                    ROUTER (router.py)                   │
│  Classify: SQL (price, beds) + Semantic (modern)        │
│  Decision: HYBRID                                       │
└─────────────────────────────────────────────────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
┌─────────────────────────┐  ┌─────────────────────────┐
│      SQL BRANCH         │  │    VECTOR BRANCH        │
│  text_to_sql.py         │  │  vector_search.py       │
│                         │  │                         │
│  WHERE bedrooms >= 2    │  │  Embed "modern" → vec   │
│  AND price < 300000     │  │  Cosine similarity      │
│  AND sector = 'Piantini'│  │  on property embeddings │
└─────────────────────────┘  └─────────────────────────┘
              │                         │
              └────────────┬────────────┘
                           ▼
┌─────────────────────────────────────────────────────────┐
│               FUSION (synthesizer.py)                   │
│  Reciprocal Rank Fusion: boost items in BOTH lists      │
│  Re-rank top 20 with cross-encoder (optional)           │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                    LLM SYNTHESIS                        │
│  "Here are 5 modern apartments matching your criteria..." │
│  Model: gemini-1.5-flash or gpt-4o-mini                 │
└─────────────────────────────────────────────────────────┘
```

---

## 5. Implementation Priority (Effort vs Impact)

| Task | Effort | Impact | Do When |
|------|--------|--------|---------|
| Install pgvector + add embedding column | 1 hour | Critical | Now |
| Embed existing properties (local model) | 2-3 hours | Critical | Now |
| Replace keyword fallback with real cosine search | 2 hours | High | After embeddings |
| Implement RRF fusion | 3 hours | High | After vector works |
| LLM metadata extraction (batch job) | 4 hours | Medium | After RAG stable |
| Cross-encoder reranking | 4 hours | Low | Future polish |
| Evaluation dataset (50 golden queries) | 3 hours | Medium | Ongoing |

---

## 6. Models I'd Recommend

| Purpose | Model | Why |
|---------|-------|-----|
| Embeddings | `all-MiniLM-L6-v2` (local) | Fast, free, 384 dims fits pgvector well |
| Query understanding | `gemini-1.5-flash` | Cheap, fast, good at Spanish |
| Final synthesis | `gemini-1.5-flash` or `gpt-4o-mini` | Good balance of quality/cost |
| Metadata extraction | `gemini-1.5-flash` | Structured JSON output mode |
| Reranking (optional) | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Best-in-class for relevance |

---

## 7. What NOT to Do

1. **Don't use OpenAI embeddings** - $0.13 per 1M tokens adds up fast with 50k properties
2. **Don't chunk descriptions** - Property descriptions are short enough to embed whole
3. **Don't use LangChain Expression Language** - Debugging is a nightmare
4. **Don't fine-tune for retrieval** - RAG is the right pattern
5. **Don't skip the SQL branch** - Vectors are terrible at "greater than" logic

---

## 8. Quick Wins (Do This Weekend)

### 1. Enable pgvector
```sql
CREATE EXTENSION IF NOT EXISTS vector;
ALTER TABLE properties ADD COLUMN embedding vector(384);
CREATE INDEX ON properties USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
```

### 2. Generate embeddings (one-time script)
```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer('all-MiniLM-L6-v2')

for prop in properties:
    text = f"{prop.title} | {prop.sector} | {prop.description[:500]}"
    embedding = model.encode(text)
    # UPDATE properties SET embedding = embedding WHERE id = prop.id
```

### 3. Real vector search
```sql
SELECT id, title, price, sector,
       1 - (embedding <=> :query_embedding) as similarity
FROM properties
WHERE 1 - (embedding <=> :query_embedding) > 0.6
ORDER BY similarity DESC
LIMIT 20;
```

---

## Summary

Your existing architecture is sound. The gaps are:
1. **Real embeddings** (not keyword fallback)
2. **Hybrid fusion** (SQL + Vector together)
3. **Structured metadata** (LLM-extracted booleans)

Skip fine-tuning. Skip LangChain. Focus on making the RAG pipeline production-grade.
