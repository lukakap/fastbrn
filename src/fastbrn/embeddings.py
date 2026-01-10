"""Embeddings module using sentence-transformers for local embedding generation."""

from typing import TYPE_CHECKING, Any, Optional

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

# Lazy loading to avoid slow imports at CLI startup
_model: Optional["SentenceTransformer"] = None

# Default model - good balance of quality and speed for knowledge retrieval
DEFAULT_MODEL = "all-MiniLM-L6-v2"


def get_model(model_name: str = DEFAULT_MODEL) -> "SentenceTransformer":
    """Get or initialize the sentence transformer model (lazy loading)."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(model_name)
    return _model


def generate_embedding(text: str, model_name: str = DEFAULT_MODEL) -> list[float]:
    """Generate embedding for a single text string.

    Args:
        text: The text to generate an embedding for
        model_name: Name of the sentence-transformers model to use

    Returns:
        List of floats representing the embedding vector
    """
    model = get_model(model_name)
    embedding: Any = model.encode(text, convert_to_numpy=True)
    return list(embedding.tolist())


def generate_embeddings(texts: list[str], model_name: str = DEFAULT_MODEL) -> list[list[float]]:
    """Generate embeddings for multiple texts in batch.

    Args:
        texts: List of texts to generate embeddings for
        model_name: Name of the sentence-transformers model to use

    Returns:
        List of embedding vectors (each a list of floats)
    """
    if not texts:
        return []

    model = get_model(model_name)
    embeddings: Any = model.encode(texts, convert_to_numpy=True, show_progress_bar=len(texts) > 10)
    return [list(emb.tolist()) for emb in embeddings]


def get_embedding_dimension(model_name: str = DEFAULT_MODEL) -> int:
    """Get the dimension of embeddings for the given model.

    Args:
        model_name: Name of the sentence-transformers model

    Returns:
        Integer dimension of the embedding vectors
    """
    model = get_model(model_name)
    return int(model.get_sentence_embedding_dimension())


def cosine_similarity(embedding1: list[float], embedding2: list[float]) -> float:
    """Calculate cosine similarity between two embeddings.

    Args:
        embedding1: First embedding vector
        embedding2: Second embedding vector

    Returns:
        Cosine similarity score between -1 and 1
    """
    a = np.array(embedding1)
    b = np.array(embedding2)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
