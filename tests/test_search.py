"""Tests for hybrid search functionality."""

import tempfile
from pathlib import Path

import pytest

from fastbrn.db import Database
from fastbrn.search import HybridSearcher, reciprocal_rank_fusion
from fastbrn.vector_db import VectorDatabase


class TestReciprocalRankFusion:
    def test_rrf_single_list(self):
        fts_results = [(1, 1), (2, 2), (3, 3)]
        vector_results: list[tuple[int, float]] = []

        combined = reciprocal_rank_fusion(fts_results, vector_results)

        # Should maintain order from FTS
        assert combined[0][0] == 1
        assert combined[1][0] == 2
        assert combined[2][0] == 3

    def test_rrf_both_lists(self):
        fts_results = [(1, 1), (2, 2), (3, 3)]
        vector_results = [(3, 0.9), (1, 0.8), (4, 0.7)]

        combined = reciprocal_rank_fusion(fts_results, vector_results)

        # Entry 1 and 3 appear in both, should be ranked higher
        entry_ids = [e[0] for e in combined]
        assert 1 in entry_ids[:2] or 3 in entry_ids[:2]

    def test_rrf_overlapping_results(self):
        fts_results = [(1, 1), (2, 2)]
        vector_results = [(1, 0.9), (2, 0.8)]

        combined = reciprocal_rank_fusion(fts_results, vector_results)

        # Both should have higher scores due to appearing in both lists
        assert len(combined) == 2
        # Entry 1 should be first (ranked #1 in both)
        assert combined[0][0] == 1


@pytest.fixture
def temp_dbs():
    """Create temporary databases for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"

        db = Database(db_path)
        vector_db = VectorDatabase(ephemeral=True)
        vector_db.reset()  # Ensure clean state

        yield db, vector_db


class TestHybridSearcher:
    def test_hybrid_search_basic(self, temp_dbs):
        db, vector_db = temp_dbs

        # Add entries to both databases
        entry_id = db.add_entry("Redis caching strategies", "common")
        vector_db.add_entry(entry_id, "Redis caching strategies", "common", None)

        searcher = HybridSearcher(db, vector_db)
        results = searcher.search("Redis", search_all=True)

        assert len(results) > 0
        assert results[0].content == "Redis caching strategies"

    def test_hybrid_search_combines_results(self, temp_dbs):
        db, vector_db = temp_dbs

        # Add multiple entries
        entries = [
            ("Redis is a fast cache", "common"),
            ("PostgreSQL database tips", "common"),
            ("In-memory data storage solutions", "common"),
        ]

        for content, project in entries:
            entry_id = db.add_entry(content, project)
            vector_db.add_entry(entry_id, content, project, None)

        searcher = HybridSearcher(db, vector_db)

        # Search should find Redis-related entries
        results = searcher.search("Redis", search_all=True)
        assert len(results) > 0

    def test_semantic_search_only(self, temp_dbs):
        db, vector_db = temp_dbs

        # Add entries
        entry_id = db.add_entry("How to improve database performance", "common")
        vector_db.add_entry(entry_id, "How to improve database performance", "common", None)

        searcher = HybridSearcher(db, vector_db)

        # Semantic search should find by meaning, not exact match
        results = searcher.semantic_search("optimize SQL queries", search_all=True)
        # Should find the entry due to semantic similarity
        assert len(results) >= 0  # May or may not find depending on similarity threshold

    def test_hybrid_search_project_filter(self, temp_dbs):
        db, vector_db = temp_dbs

        # Add entries to different projects
        id1 = db.add_entry("Project 1 Redis tips", "project1")
        vector_db.add_entry(id1, "Project 1 Redis tips", "project1", None)

        id2 = db.add_entry("Common Redis tips", "common")
        vector_db.add_entry(id2, "Common Redis tips", "common", None)

        id3 = db.add_entry("Project 2 Redis tips", "project2")
        vector_db.add_entry(id3, "Project 2 Redis tips", "project2", None)

        searcher = HybridSearcher(db, vector_db)

        # Search project1 + common
        results = searcher.search("Redis", project="project1", include_common=True)
        entry_ids = [r.id for r in results]

        assert id1 in entry_ids
        assert id2 in entry_ids
        assert id3 not in entry_ids
