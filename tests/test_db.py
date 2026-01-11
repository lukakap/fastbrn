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


class TestCmdEntries:
    def test_add_cmd_entry(self, temp_db):
        """Test adding a command entry with type and artifact."""
        entry_id = temp_db.add_entry(
            content="list pods with node info",
            project="k8s-project",
            entry_type="cmd",
            artifact="kubectl get pods -o wide",
        )
        assert entry_id > 0

        entry = temp_db.get_entry(entry_id)
        assert entry is not None
        assert entry.content == "list pods with node info"
        assert entry.type == "cmd"
        assert entry.artifact == "kubectl get pods -o wide"

    def test_search_cmd_entries_only(self, temp_db):
        """Test searching filters by entry type."""
        # Add a regular note
        temp_db.add_entry(content="kubectl tips and tricks", project="common")
        # Add a command entry
        temp_db.add_entry(
            content="list pods",
            project="common",
            entry_type="cmd",
            artifact="kubectl get pods",
        )

        # Search all types
        all_results = temp_db.search("kubectl", search_all=True)
        assert len(all_results) == 2

        # Search only cmd entries
        cmd_results = temp_db.search("kubectl", search_all=True, entry_type="cmd")
        assert len(cmd_results) == 1
        assert cmd_results[0].type == "cmd"

    def test_search_artifact_field(self, temp_db):
        """Test that artifact field is searchable via FTS."""
        temp_db.add_entry(
            content="check resources",
            project="common",
            entry_type="cmd",
            artifact="kubectl top pods",
        )

        # Search by artifact content
        results = temp_db.search("top", search_all=True, entry_type="cmd")
        assert len(results) == 1
        assert results[0].artifact == "kubectl top pods"

    def test_list_cmd_entries_only(self, temp_db):
        """Test listing filters by entry type."""
        temp_db.add_entry(content="regular note", project="common")
        temp_db.add_entry(
            content="command desc",
            project="common",
            entry_type="cmd",
            artifact="ls -la",
        )

        # List all
        all_entries = temp_db.list_entries(list_all=True)
        assert len(all_entries) == 2

        # List only commands
        cmd_entries = temp_db.list_entries(list_all=True, entry_type="cmd")
        assert len(cmd_entries) == 1
        assert cmd_entries[0].type == "cmd"

    def test_default_entry_type_is_note(self, temp_db):
        """Test that entries default to type='note'."""
        entry_id = temp_db.add_entry(content="Just a note")
        entry = temp_db.get_entry(entry_id)
        assert entry.type == "note"
        assert entry.artifact is None

    def test_export_includes_type_and_artifact(self, temp_db):
        """Test that export includes type and artifact fields."""
        temp_db.add_entry(
            content="export test",
            project="common",
            entry_type="cmd",
            artifact="echo test",
        )

        entries = temp_db.export_entries()
        assert len(entries) == 1
        assert entries[0]["type"] == "cmd"
        assert entries[0]["artifact"] == "echo test"
