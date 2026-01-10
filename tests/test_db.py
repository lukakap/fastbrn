"""Tests for database operations."""

import tempfile
from pathlib import Path

import pytest

from fastbrn.db import Database


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield Database(db_path)


class TestDatabase:
    def test_add_and_get_entry(self, temp_db):
        entry_id = temp_db.add_entry(
            content="Test content",
            project="test-project",
            source="test",
            tags="tag1, tag2",
        )
        assert entry_id > 0

        entry = temp_db.get_entry(entry_id)
        assert entry is not None
        assert entry.content == "Test content"
        assert entry.project == "test-project"
        assert entry.source == "test"
        assert entry.tags == "tag1, tag2"

    def test_delete_entry(self, temp_db):
        entry_id = temp_db.add_entry(content="To be deleted")
        assert temp_db.get_entry(entry_id) is not None

        result = temp_db.delete_entry(entry_id)
        assert result is True
        assert temp_db.get_entry(entry_id) is None

    def test_delete_nonexistent_entry(self, temp_db):
        result = temp_db.delete_entry(9999)
        assert result is False

    def test_update_entry_project(self, temp_db):
        entry_id = temp_db.add_entry(content="Test", project="old-project")
        result = temp_db.update_entry_project(entry_id, "new-project")
        assert result is True

        entry = temp_db.get_entry(entry_id)
        assert entry.project == "new-project"

    def test_search(self, temp_db):
        temp_db.add_entry(content="Redis is fast", project="project1")
        temp_db.add_entry(content="PostgreSQL is reliable", project="project1")
        temp_db.add_entry(content="Redis caching tips", project="common")

        results = temp_db.search("Redis", search_all=True)
        assert len(results) == 2

    def test_search_with_project_filter(self, temp_db):
        temp_db.add_entry(content="Redis is fast", project="project1")
        temp_db.add_entry(content="Redis caching tips", project="common")

        results = temp_db.search("Redis", project="project1", include_common=True)
        assert len(results) == 2

        results = temp_db.search("Redis", project="project1", include_common=False)
        assert len(results) == 1

    def test_list_entries(self, temp_db):
        temp_db.add_entry(content="Entry 1", project="project1")
        temp_db.add_entry(content="Entry 2", project="project1")
        temp_db.add_entry(content="Common entry", project="common")

        entries = temp_db.list_entries(project="project1", include_common=True)
        assert len(entries) == 3

        entries = temp_db.list_entries(project="project1", include_common=False)
        assert len(entries) == 2

    def test_list_all_entries(self, temp_db):
        temp_db.add_entry(content="Entry 1", project="project1")
        temp_db.add_entry(content="Entry 2", project="project2")

        entries = temp_db.list_entries(list_all=True)
        assert len(entries) == 2

    def test_get_project_counts(self, temp_db):
        temp_db.add_entry(content="Entry 1", project="project1")
        temp_db.add_entry(content="Entry 2", project="project1")
        temp_db.add_entry(content="Common", project="common")

        counts = temp_db.get_project_counts()
        assert counts["project1"] == 2
        assert counts["common"] == 1

    def test_export_entries(self, temp_db):
        temp_db.add_entry(content="Test", project="test-project", source="test", tags="tag1")

        entries = temp_db.export_entries()
        assert len(entries) == 1
        assert entries[0]["content"] == "Test"
        assert entries[0]["project"] == "test-project"

    def test_export_json(self, temp_db):
        temp_db.add_entry(content="Test entry")

        json_str = temp_db.export_json()
        assert "Test entry" in json_str
