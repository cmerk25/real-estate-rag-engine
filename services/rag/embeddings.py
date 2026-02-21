"""
Embedding Service using SentenceTransformers (local, no API costs).

Model: all-MiniLM-L6-v2
- Dimensions: 384
- Speed: ~14,000 sentences/sec on GPU, ~3,000 on CPU
- Quality: Good balance of speed and accuracy for semantic search

Usage:
    from services.rag.embeddings import generate_embedding, generate_embeddings_batch

    # Single embedding
    vec = generate_embedding("Modern apartment in Piantini")

    # Batch (more efficient)
    vecs = generate_embeddings_batch(["text1", "text2", "text3"])
"""

from typing import List, Optional, Dict, Any
import numpy as np

# Singleton model instance (lazy loaded)
_model = None


def get_model():
    """Lazy load the SentenceTransformer model."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print("Loading embedding model (all-MiniLM-L6-v2)...")
            _model = SentenceTransformer('all-MiniLM-L6-v2')
            print("Embedding model loaded successfully")
        except ImportError:
            raise ImportError(
                "sentence-transformers not installed. "
                "Run: pip install sentence-transformers"
            )
    return _model


def create_property_text(prop: Dict[str, Any]) -> str:
    """
    Create searchable text from property fields.
    Combines relevant fields into a single string for embedding.

    Args:
        prop: Dictionary with property fields (title, sector, city, description, property_type)

    Returns:
        Concatenated text suitable for embedding
    """
    parts = []

    # Title is most important
    if prop.get('title'):
        parts.append(prop['title'])

    # Location info
    if prop.get('sector'):
        parts.append(f"in {prop['sector']}")
    if prop.get('city'):
        parts.append(prop['city'])

    # Property type
    if prop.get('property_type'):
        ptype = prop['property_type']
        # Handle enum values
        if hasattr(ptype, 'value'):
            ptype = ptype.value
        parts.append(str(ptype))

    # Description (truncated to avoid overly long embeddings)
    if prop.get('description'):
        desc = str(prop['description'])[:500]
        parts.append(desc)

    return " | ".join(parts) if parts else ""


def generate_embedding(text: str) -> List[float]:
    """
    Generate embedding vector for a single text.

    Args:
        text: Text to embed

    Returns:
        List of 384 floats representing the embedding
    """
    if not text or not text.strip():
        # Return zero vector for empty text
        return [0.0] * 384

    model = get_model()
    embedding = model.encode(text, convert_to_numpy=True)
    return embedding.tolist()


def generate_embeddings_batch(texts: List[str], show_progress: bool = True) -> List[List[float]]:
    """
    Generate embeddings for multiple texts (more efficient than single calls).

    Args:
        texts: List of texts to embed
        show_progress: Show progress bar (default True)

    Returns:
        List of embedding vectors (each 384 floats)
    """
    if not texts:
        return []

    # Handle empty strings
    cleaned_texts = [t if t and t.strip() else "empty" for t in texts]

    model = get_model()
    embeddings = model.encode(
        cleaned_texts,
        convert_to_numpy=True,
        show_progress_bar=show_progress
    )

    return embeddings.tolist()


def embedding_to_pgvector_string(embedding: List[float]) -> str:
    """
    Convert embedding list to PostgreSQL vector string format.

    Args:
        embedding: List of floats

    Returns:
        String in format "[0.1,0.2,0.3,...]" for pgvector
    """
    return "[" + ",".join(map(str, embedding)) + "]"


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calculate cosine similarity between two vectors.
    Useful for testing/debugging.

    Args:
        vec1, vec2: Embedding vectors

    Returns:
        Similarity score between -1 and 1 (1 = identical)
    """
    a = np.array(vec1)
    b = np.array(vec2)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# Quick test
if __name__ == "__main__":
    print("Testing embedding service...")

    # Test single embedding
    text = "Modern 3 bedroom apartment in Piantini with ocean views"
    emb = generate_embedding(text)
    print(f"\nSingle embedding:")
    print(f"  Text: {text}")
    print(f"  Dimensions: {len(emb)}")
    print(f"  Sample values: {emb[:5]}")

    # Test batch
    texts = [
        "Luxury penthouse with pool",
        "Cozy family house with garden",
        "Commercial office space downtown"
    ]
    embeddings = generate_embeddings_batch(texts, show_progress=False)
    print(f"\nBatch embeddings:")
    for t, e in zip(texts, embeddings):
        print(f"  '{t[:30]}...' -> {len(e)} dims")

    # Test similarity
    sim = cosine_similarity(embeddings[0], embeddings[1])
    print(f"\nSimilarity between first two: {sim:.4f}")

    # Test pgvector format
    pg_str = embedding_to_pgvector_string(emb[:5])
    print(f"\npgvector format sample: {pg_str}")
