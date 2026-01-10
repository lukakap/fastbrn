"""Tests for CLI commands."""

import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from fastbrn.cli import main
from fastbrn.db import Database
from fastbrn.vector_db import VectorDatabase


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def temp_db(monkeypatch):
    """Create a temporary database and patch the default path."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        vector_path = Path(tmpdir) / "chroma"
        monkeypatch.setattr("fastbrn.cli.Database", lambda: Database(db_path))
        monkeypatch.setattr("fastbrn.cli.VectorDatabase", lambda: VectorDatabase(vector_path))
        yield Database(db_path)


class TestAddCommand:
    def test_add_simple(self, runner, temp_db):
        result = runner.invoke(main, ["add", "Test content"])
        assert result.exit_code == 0
        assert "Saved to" in result.output
        assert "Test content" in result.output

    def test_add_global(self, runner, temp_db):
        result = runner.invoke(main, ["add", "-g", "Global content"])
        assert result.exit_code == 0
        assert "common" in result.output

    def test_add_with_source(self, runner, temp_db):
        result = runner.invoke(main, ["add", "-s", "slack", "From slack"])
        assert result.exit_code == 0

    def test_add_with_tags(self, runner, temp_db):
        result = runner.invoke(main, ["add", "-t", "tag1,tag2", "Tagged content"])
        assert result.exit_code == 0

    def test_add_from_stdin(self, runner, temp_db):
        result = runner.invoke(main, ["add"], input="Piped content\n")
        assert result.exit_code == 0
        assert "Piped content" in result.output


class TestSearchCommand:
    def test_search_no_results(self, runner, temp_db):
        result = runner.invoke(main, ["search", "nonexistent"])
        assert result.exit_code == 0
        assert "No results found" in result.output

    def test_search_with_results(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Redis is fast"])
        result = runner.invoke(main, ["search", "-g", "Redis"])
        assert result.exit_code == 0
        assert "Redis" in result.output

    def test_search_fts_mode(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "PostgreSQL is reliable"])
        result = runner.invoke(main, ["search", "-g", "-m", "fts", "PostgreSQL"])
        assert result.exit_code == 0
        assert "PostgreSQL" in result.output

    def test_search_semantic_mode(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Database performance tips"])
        result = runner.invoke(main, ["search", "-g", "-m", "semantic", "fast database"])
        assert result.exit_code == 0

    def test_search_hybrid_mode(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Redis caching strategies"])
        result = runner.invoke(main, ["search", "-g", "-m", "hybrid", "Redis"])
        assert result.exit_code == 0


class TestListCommand:
    def test_list_empty(self, runner, temp_db):
        result = runner.invoke(main, ["list", "-g"])
        assert result.exit_code == 0
        assert "No entries found" in result.output

    def test_list_with_entries(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Test entry"])
        result = runner.invoke(main, ["list", "-g"])
        assert result.exit_code == 0
        assert "Test entry" in result.output


class TestShowCommand:
    def test_show_entry(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Full content here"])
        result = runner.invoke(main, ["show", "1"])
        assert result.exit_code == 0
        assert "Full content here" in result.output

    def test_show_nonexistent(self, runner, temp_db):
        result = runner.invoke(main, ["show", "999"])
        assert result.exit_code == 1
        assert "not found" in result.output


class TestDeleteCommand:
    def test_delete_with_confirmation(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "To delete"])
        result = runner.invoke(main, ["delete", "1"], input="y\n")
        assert result.exit_code == 0
        assert "Deleted" in result.output

    def test_delete_cancelled(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "To keep"])
        result = runner.invoke(main, ["delete", "1"], input="n\n")
        assert result.exit_code == 0
        assert "Cancelled" in result.output

    def test_delete_force(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Force delete"])
        result = runner.invoke(main, ["delete", "-f", "1"])
        assert result.exit_code == 0
        assert "Deleted" in result.output


class TestPromoteCommand:
    def test_promote_entry(self, runner, temp_db):
        runner.invoke(main, ["add", "-p", "my-project", "Project specific"])
        result = runner.invoke(main, ["promote", "1"])
        assert result.exit_code == 0
        assert "Promoted" in result.output

    def test_promote_already_common(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Already common"])
        result = runner.invoke(main, ["promote", "1"])
        assert result.exit_code == 0
        assert "already in common" in result.output


class TestProjectsCommand:
    def test_projects_empty(self, runner, temp_db):
        result = runner.invoke(main, ["projects"])
        assert result.exit_code == 0
        assert "No entries" in result.output

    def test_projects_with_entries(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Common 1"])
        runner.invoke(main, ["add", "-p", "project1", "Project 1"])
        result = runner.invoke(main, ["projects"])
        assert result.exit_code == 0
        assert "common" in result.output
        assert "project1" in result.output


class TestExportCommand:
    def test_export_json(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Export me"])
        result = runner.invoke(main, ["export"])
        assert result.exit_code == 0
        assert '"content": "Export me"' in result.output


class TestSyncCommand:
    def test_sync_empty(self, runner, temp_db):
        result = runner.invoke(main, ["sync"])
        assert result.exit_code == 0
        assert "No entries to sync" in result.output

    def test_sync_already_synced(self, runner, temp_db):
        # Add entry (which also adds to vector DB)
        runner.invoke(main, ["add", "-g", "Test entry"])
        result = runner.invoke(main, ["sync"])
        assert result.exit_code == 0
        assert "already synced" in result.output

    def test_sync_force(self, runner, temp_db):
        runner.invoke(main, ["add", "-g", "Test entry for force sync"])
        result = runner.invoke(main, ["sync", "-f"])
        assert result.exit_code == 0
        assert "Synced" in result.output
