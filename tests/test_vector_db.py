"""Tests for vector database operations."""

import pytest

from fastbrn.vector_db import VectorDatabase


@pytest.fixture
def temp_vector_db():
    """Create an ephemeral (in-memory) vector database for testing."""
    vdb = VectorDatabase(ephemeral=True)
    vdb.reset()  # Ensure clean state
    yield vdb


class TestVectorDatabase:
    def test_add_and_search_entry(self, temp_vector_db):
        temp_vector_db.add_entry(
            entry_id=1,
            content="Redis is a fast in-memory database",
            project="test-project",
            tags="redis,database",
        )

        results = temp_vector_db.search("fast database", search_all=True)
        assert len(results) > 0
        assert results[0][0] == 1  # entry_id

    def test_add_entries_batch(self, temp_vector_db):
        entries = [
            (1, "Redis caching strategies", "project1", "redis"),
            (2, "PostgreSQL optimization tips", "project1", "postgres"),
            (3, "MongoDB sharding guide", "common", "mongodb"),
        ]
        temp_vector_db.add_entries_batch(entries)

        assert temp_vector_db.get_entry_count() == 3

    def test_delete_entry(self, temp_vector_db):
        temp_vector_db.add_entry(
            entry_id=1,
            content="To be deleted",
            project="common",
        )
        assert temp_vector_db.has_entry(1)

        temp_vector_db.delete_entry(1)
        assert not temp_vector_db.has_entry(1)

    def test_update_entry_project(self, temp_vector_db):
        temp_vector_db.add_entry(
            entry_id=1,
            content="Test content",
            project="old-project",
        )

        temp_vector_db.update_entry_project(1, "new-project")

        # Search should find it in new project
        results = temp_vector_db.search("Test content", project="new-project")
        assert len(results) > 0

    def test_search_with_project_filter(self, temp_vector_db):
        temp_vector_db.add_entry(1, "Redis cache", "project1", None)
        temp_vector_db.add_entry(2, "Redis tips", "common", None)
        temp_vector_db.add_entry(3, "Redis guide", "project2", None)

        # Search only project1 + common
        results = temp_vector_db.search("Redis", project="project1", include_common=True)
        entry_ids = [r[0] for r in results]
        assert 1 in entry_ids
        assert 2 in entry_ids
        assert 3 not in entry_ids

    def test_search_all_projects(self, temp_vector_db):
        temp_vector_db.add_entry(1, "Redis cache", "project1", None)
        temp_vector_db.add_entry(2, "Redis tips", "project2", None)

        results = temp_vector_db.search("Redis", search_all=True)
        assert len(results) == 2

    def test_get_missing_entry_ids(self, temp_vector_db):
        temp_vector_db.add_entry(1, "Entry 1", "common", None)
        temp_vector_db.add_entry(3, "Entry 3", "common", None)

        missing = temp_vector_db.get_missing_entry_ids([1, 2, 3, 4, 5])
        assert set(missing) == {2, 4, 5}

    def test_has_entry(self, temp_vector_db):
        assert not temp_vector_db.has_entry(1)

        temp_vector_db.add_entry(1, "Test", "common", None)
        assert temp_vector_db.has_entry(1)

    def test_semantic_similarity(self, temp_vector_db):
        temp_vector_db.add_entry(1, "How to optimize PostgreSQL queries", "common", None)
        temp_vector_db.add_entry(2, "The weather is nice today", "common", None)
        temp_vector_db.add_entry(3, "Database performance tuning tips", "common", None)

        # Semantic search should rank database-related entries higher
        results = temp_vector_db.search("SQL query optimization", search_all=True)
        entry_ids = [r[0] for r in results]

        # Entry 1 and 3 should be ranked before entry 2
        assert entry_ids.index(1) < entry_ids.index(2)
        assert entry_ids.index(3) < entry_ids.index(2)
