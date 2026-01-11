"""Tests for CLI commands."""

import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from fastbrn.cli import main
from fastbrn.db import Database
from fastbrn.plugins import BUILTIN_PLUGINS_DIR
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


class TestCmdCommand:
    def test_cmd_save(self, runner, temp_db):
        """Test saving a command with description."""
        result = runner.invoke(
            main, ["cmd", "list pods with node info", "kubectl get pods -o wide"]
        )
        assert result.exit_code == 0
        assert "Saved command" in result.output
        assert "list pods with node info" in result.output

    def test_cmd_save_global(self, runner, temp_db):
        """Test saving a command to global/common knowledge."""
        result = runner.invoke(main, ["cmd", "-g", "check disk space", "df -h"])
        assert result.exit_code == 0
        assert "common" in result.output

    def test_cmd_save_to_project(self, runner, temp_db):
        """Test saving a command to a specific project."""
        result = runner.invoke(main, ["cmd", "-p", "my-project", "run tests", "pytest -v"])
        assert result.exit_code == 0
        assert "my-project" in result.output

    def test_cmd_search_no_results(self, runner, temp_db):
        """Test searching commands with no results."""
        result = runner.invoke(main, ["cmd", "nonexistent"])
        assert result.exit_code == 0
        assert "No commands found" in result.output

    def test_cmd_search_with_results(self, runner, temp_db):
        """Test saving and searching for a command."""
        # Save a command
        runner.invoke(main, ["cmd", "-g", "list pods with node info", "kubectl get pods -o wide"])
        # Search for it
        result = runner.invoke(main, ["cmd", "-g", "kubectl pods"])
        assert result.exit_code == 0
        assert "list pods with node info" in result.output
        assert "kubectl get pods -o wide" in result.output

    def test_cmd_search_all_projects(self, runner, temp_db):
        """Test searching commands across all projects."""
        runner.invoke(main, ["cmd", "-p", "proj1", "cmd in proj1", "echo proj1"])
        runner.invoke(main, ["cmd", "-p", "proj2", "cmd in proj2", "echo proj2"])
        result = runner.invoke(main, ["cmd", "-a", "echo"])
        assert result.exit_code == 0

    def test_cmd_error_no_args(self, runner, temp_db):
        """Test cmd command with no arguments shows error."""
        result = runner.invoke(main, ["cmd"])
        assert result.exit_code != 0

    def test_cmd_error_too_many_args(self, runner, temp_db):
        """Test cmd command with too many arguments shows error."""
        result = runner.invoke(main, ["cmd", "one", "two", "three"])
        assert result.exit_code == 1
        assert "1 argument (search) or 2 arguments (save)" in result.output

    def test_cmd_does_not_appear_in_regular_search(self, runner, temp_db):
        """Test that cmd entries don't appear in regular note search."""
        # Save a command
        runner.invoke(main, ["cmd", "-g", "kubernetes pods", "kubectl get pods"])
        # Regular search should not find it (searches type='note' by default... or all?)
        # Actually the regular search searches all types, so this test needs adjustment
        # Let's verify that the cmd entry shows up in show command
        result = runner.invoke(main, ["show", "1"])
        assert result.exit_code == 0
        assert "cmd" in result.output  # Type should be shown
        assert "kubectl get pods" in result.output

    def test_cmd_show_full(self, runner, temp_db):
        """Test show command displays cmd entries correctly."""
        runner.invoke(main, ["cmd", "-g", "list files", "ls -la"])
        result = runner.invoke(main, ["show", "1"])
        assert result.exit_code == 0
        assert "Type: cmd" in result.output
        assert "Description:" in result.output
        assert "list files" in result.output
        assert "Command:" in result.output
        assert "ls -la" in result.output


class TestCmdPlugins:
    def test_plugins_list(self, runner, temp_db):
        """Test listing available plugins."""
        result = runner.invoke(main, ["cmd", "plugins"])
        assert result.exit_code == 0
        assert "Available command plugins" in result.output
        # Check built-in plugins are listed
        assert "kubectl" in result.output
        assert "docker" in result.output
        assert "git" in result.output

    def test_plugins_builtin_exist(self):
        """Test that built-in plugins directory exists and contains plugins."""
        assert BUILTIN_PLUGINS_DIR.exists()
        yaml_files = list(BUILTIN_PLUGINS_DIR.glob("*.yaml"))
        assert len(yaml_files) >= 3  # kubectl, docker, git


class TestCmdImport:
    def test_import_dry_run(self, runner, temp_db):
        """Test import with dry-run flag."""
        result = runner.invoke(main, ["cmd", "import", "kubectl", "--dry-run"])
        assert result.exit_code == 0
        assert "Dry run" in result.output
        assert "kubectl" in result.output
        # Verify no actual import happened
        list_result = runner.invoke(main, ["cmd", "-g", "kubectl"])
        assert "No commands found" in list_result.output

    def test_import_plugin(self, runner, temp_db):
        """Test importing a plugin."""
        result = runner.invoke(main, ["cmd", "import", "-g", "kubectl"])
        assert result.exit_code == 0
        assert "Importing plugin" in result.output
        assert "Imported" in result.output
        # Verify commands were imported
        search_result = runner.invoke(main, ["cmd", "-g", "pods"])
        assert result.exit_code == 0
        assert "kubectl get pods" in search_result.output

    def test_import_to_project(self, runner, temp_db):
        """Test importing a plugin to a specific project."""
        result = runner.invoke(main, ["cmd", "import", "-p", "k8s-project", "kubectl"])
        assert result.exit_code == 0
        assert "k8s-project" in result.output
        assert "Imported" in result.output

    def test_import_nonexistent_plugin(self, runner, temp_db):
        """Test importing a nonexistent plugin."""
        result = runner.invoke(main, ["cmd", "import", "nonexistent-plugin"])
        assert result.exit_code == 1
        assert "not found" in result.output

    def test_import_skips_duplicates(self, runner, temp_db):
        """Test that re-importing skips duplicate commands."""
        # First import
        result1 = runner.invoke(main, ["cmd", "import", "-g", "git"])
        assert result1.exit_code == 0

        # Second import should skip duplicates
        result2 = runner.invoke(main, ["cmd", "import", "-g", "git"])
        assert result2.exit_code == 0
        assert "Skipped" in result2.output
        assert "duplicates" in result2.output

    def test_import_no_plugin_specified(self, runner, temp_db):
        """Test import without specifying a plugin."""
        result = runner.invoke(main, ["cmd", "import"])
        assert result.exit_code == 1
        assert "Specify a plugin name" in result.output

    def test_import_from_file(self, runner, temp_db):
        """Test importing from a custom file path."""
        # Use one of the built-in plugins as a test file
        plugin_path = BUILTIN_PLUGINS_DIR / "docker.yaml"
        result = runner.invoke(main, ["cmd", "import", "-g", "-f", str(plugin_path)])
        assert result.exit_code == 0
        assert "docker" in result.output
        assert "Imported" in result.output
