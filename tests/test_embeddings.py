"""Tests for embeddings module."""

from fastbrn.embeddings import (
    cosine_similarity,
    generate_embedding,
    generate_embeddings,
    get_embedding_dimension,
)


class TestEmbeddings:
    def test_generate_embedding(self):
        text = "This is a test sentence"
        embedding = generate_embedding(text)

        assert isinstance(embedding, list)
        assert len(embedding) > 0
        assert all(isinstance(x, float) for x in embedding)

    def test_generate_embeddings_batch(self):
        texts = [
            "First sentence",
            "Second sentence",
            "Third sentence",
        ]
        embeddings = generate_embeddings(texts)

        assert len(embeddings) == 3
        assert all(len(e) == len(embeddings[0]) for e in embeddings)

    def test_generate_embeddings_empty(self):
        embeddings = generate_embeddings([])
        assert embeddings == []

    def test_get_embedding_dimension(self):
        dim = get_embedding_dimension()
        assert isinstance(dim, int)
        assert dim > 0
        # all-MiniLM-L6-v2 has 384 dimensions
        assert dim == 384

    def test_cosine_similarity_identical(self):
        embedding = generate_embedding("Same text")
        similarity = cosine_similarity(embedding, embedding)
        assert abs(similarity - 1.0) < 0.001  # Should be ~1.0

    def test_cosine_similarity_similar(self):
        emb1 = generate_embedding("Redis is a fast database")
        emb2 = generate_embedding("Redis is a quick database")
        similarity = cosine_similarity(emb1, emb2)
        assert similarity > 0.8  # Should be high similarity

    def test_cosine_similarity_different(self):
        emb1 = generate_embedding("Redis is a database")
        emb2 = generate_embedding("The weather is sunny today")
        similarity = cosine_similarity(emb1, emb2)
        assert similarity < 0.5  # Should be low similarity
