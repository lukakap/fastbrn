"""CLI interface for FastBrn."""

import sys
from typing import Any, Optional

import click

from fastbrn.db import Database
from fastbrn.plugins import list_plugins, load_plugin
from fastbrn.search import DEFAULT_MAX_SMART_RESULTS, HybridSearcher
from fastbrn.utils import (
    COMMON_PROJECT,
    detect_project,
    format_cmd_result,
    format_entry_full,
    format_entry_list,
    format_project_name,
    truncate_content,
)
from fastbrn.vector_db import VectorDatabase


def get_db() -> Database:
    """Get database instance with error handling."""
    try:
        return Database()
    except Exception as e:
        click.echo(
            click.style(f"Error: Could not access database: {e}", fg="red"),
            err=True,
        )
        click.echo("Please check ~/.fastbrn/ directory permissions.", err=True)
        sys.exit(1)


def get_vector_db() -> VectorDatabase:
    """Get vector database instance with error handling."""
    try:
        return VectorDatabase()
    except Exception as e:
        click.echo(
            click.style(f"Error: Could not access vector database: {e}", fg="red"),
            err=True,
        )
        click.echo("Please check ~/.fastbrn/chroma/ directory permissions.", err=True)
        sys.exit(1)


@click.group()
@click.version_option()
def main() -> None:
    """FastBrn - Save and retrieve knowledge snippets."""
    pass


@main.command()
@click.argument("content", required=False)
@click.option("-g", "--global", "is_global", is_flag=True, help="Save to common knowledge")
@click.option("-p", "--project", "project_name", help="Explicitly set project name")
@click.option("-s", "--source", help="Add source info (url, slack, meeting, etc.)")
@click.option("-t", "--tags", help="Comma-separated tags")
def add(
    content: Optional[str],
    is_global: bool,
    project_name: Optional[str],
    source: Optional[str],
    tags: Optional[str],
) -> None:
    """Save a knowledge snippet."""
    # Read from stdin if no content provided
    if content is None:
        if sys.stdin.isatty():
            click.echo(click.style("Error: No content provided", fg="red"), err=True)
            click.echo("Usage: fastbrn add <content> or echo <content> | fastbrn add", err=True)
            sys.exit(1)
        content = sys.stdin.read().strip()
        if not content:
            click.echo(click.style("Error: Empty content", fg="red"), err=True)
            sys.exit(1)

    # Determine project
    if is_global:
        project = COMMON_PROJECT
    elif project_name:
        project = project_name
    else:
        project = detect_project()

    # Save to database
    db = get_db()
    entry_id = db.add_entry(content=content, project=project, source=source, tags=tags)

    # Save to vector database for semantic search
    vector_db = get_vector_db()
    vector_db.add_entry(entry_id=entry_id, content=content, project=project, tags=tags)

    # Confirmation message
    project_str = format_project_name(project)
    content_preview = truncate_content(content, 50)
    click.echo(f'Saved to {project_str}: "{content_preview}" (id: {entry_id})')


@main.command()
@click.argument("query")
@click.option("-g", "--global", "is_global", is_flag=True, help="Search only common knowledge")
@click.option("-p", "--project", "project_name", help="Search specific project + common")
@click.option("-a", "--all", "search_all", is_flag=True, help="Search across all projects")
@click.option("-n", "--limit", default=0, help="Number of results (0=smart filtering, default)")
@click.option(
    "-m",
    "--mode",
    type=click.Choice(["hybrid", "fts", "semantic"]),
    default="hybrid",
    help="Search mode: hybrid (default), fts (full-text only), semantic (vector only)",
)
def search(
    query: str,
    is_global: bool,
    project_name: Optional[str],
    search_all: bool,
    limit: int,
    mode: str,
) -> None:
    """Search for knowledge snippets.

    Uses hybrid search (combining full-text and semantic search) by default.
    Use --mode to switch between search modes.
    """
    db = get_db()

    # Determine project scope
    if is_global:
        project = COMMON_PROJECT
        include_common = False
    elif project_name:
        project = project_name
        include_common = True
    else:
        project = detect_project()
        include_common = True

    # Perform search based on mode
    # For non-hybrid modes, use default limit if smart filtering requested (limit=0)
    simple_limit = limit if limit > 0 else DEFAULT_MAX_SMART_RESULTS

    if mode == "fts":
        # Full-text search only (no smart filtering available)
        if search_all:
            entries = db.search(query, search_all=True, limit=simple_limit)
        else:
            entries = db.search(
                query, project=project, include_common=include_common, limit=simple_limit
            )
    elif mode == "semantic":
        # Semantic search only (no smart filtering available)
        vector_db = get_vector_db()
        searcher = HybridSearcher(db, vector_db)
        entries = searcher.semantic_search(
            query,
            project=project if not search_all else None,
            include_common=include_common,
            search_all=search_all,
            limit=simple_limit,
        )
    else:
        # Hybrid search (default) - supports smart filtering
        vector_db = get_vector_db()
        searcher = HybridSearcher(db, vector_db)
        entries = searcher.search(
            query,
            project=project if not search_all else None,
            include_common=include_common,
            search_all=search_all,
            limit=limit,  # 0 = smart filtering
        )

    if not entries:
        click.echo(click.style("No results found.", dim=True))
        return

    for entry in entries:
        click.echo(format_entry_list(entry))


@main.command("list")
@click.option("-g", "--global", "is_global", is_flag=True, help="List only common knowledge")
@click.option("-p", "--project", "project_name", help="List specific project entries")
@click.option("-a", "--all", "list_all", is_flag=True, help="List from all projects")
@click.option("-n", "--limit", default=20, help="Number of entries (default: 20)")
def list_entries(
    is_global: bool,
    project_name: Optional[str],
    list_all: bool,
    limit: int,
) -> None:
    """List recent entries."""
    db = get_db()

    # Determine list scope
    if list_all:
        entries = db.list_entries(list_all=True, limit=limit)
    elif is_global:
        entries = db.list_entries(project=COMMON_PROJECT, include_common=False, limit=limit)
    elif project_name:
        entries = db.list_entries(project=project_name, include_common=True, limit=limit)
    else:
        current_project = detect_project()
        entries = db.list_entries(project=current_project, include_common=True, limit=limit)

    if not entries:
        click.echo(click.style("No entries found.", dim=True))
        return

    for entry in entries:
        click.echo(format_entry_list(entry))


@main.command()
@click.argument("entry_id", type=int)
def show(entry_id: int) -> None:
    """Show full content of a specific entry."""
    db = get_db()
    entry = db.get_entry(entry_id)

    if not entry:
        click.echo(click.style(f"Entry {entry_id} not found.", fg="red"), err=True)
        sys.exit(1)

    click.echo(format_entry_full(entry))


@main.command()
@click.argument("entry_id", type=int)
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
def delete(entry_id: int, force: bool) -> None:
    """Delete an entry by ID."""
    db = get_db()

    # Check if entry exists
    entry = db.get_entry(entry_id)
    if not entry:
        click.echo(click.style(f"Entry {entry_id} not found.", fg="red"), err=True)
        sys.exit(1)

    # Confirm deletion
    if not force:
        click.echo(f"Entry {entry_id}: {truncate_content(entry.content, 60)}")
        if not click.confirm(f"Delete entry {entry_id}?", default=False):
            click.echo("Cancelled.")
            return

    if db.delete_entry(entry_id):
        # Also delete from vector database
        vector_db = get_vector_db()
        vector_db.delete_entry(entry_id)
        click.echo(f"Deleted entry {entry_id}.")
    else:
        click.echo(click.style("Failed to delete entry.", fg="red"), err=True)
        sys.exit(1)


@main.command()
@click.argument("entry_id", type=int)
def promote(entry_id: int) -> None:
    """Move a project-specific entry to common knowledge."""
    db = get_db()

    # Check if entry exists
    entry = db.get_entry(entry_id)
    if not entry:
        click.echo(click.style(f"Entry {entry_id} not found.", fg="red"), err=True)
        sys.exit(1)

    if entry.project == COMMON_PROJECT:
        click.echo(f"Entry {entry_id} is already in common knowledge.")
        return

    if db.update_entry_project(entry_id, COMMON_PROJECT):
        # Also update in vector database
        vector_db = get_vector_db()
        vector_db.update_entry_project(entry_id, COMMON_PROJECT)
        click.echo(f"Promoted entry {entry_id} to common knowledge.")
    else:
        click.echo(click.style("Failed to promote entry.", fg="red"), err=True)
        sys.exit(1)


@main.command()
def projects() -> None:
    """List all projects with entry counts."""
    db = get_db()
    counts = db.get_project_counts()

    if not counts:
        click.echo(click.style("No entries yet.", dim=True))
        return

    for project, count in sorted(counts.items()):
        project_str = format_project_name(project)
        entry_word = "entry" if count == 1 else "entries"
        click.echo(f"{project_str}: {count} {entry_word}")


@main.command()
@click.option("-p", "--project", "project_name", help="Export only specific project")
@click.option("-o", "--output", "output_file", type=click.Path(), help="Output file")
def export(project_name: Optional[str], output_file: Optional[str]) -> None:
    """Export all entries to JSON."""
    db = get_db()
    json_data = db.export_json(project=project_name)

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(json_data)
        click.echo(f"Exported to {output_file}")
    else:
        click.echo(json_data)


@main.command()
@click.argument("args", nargs=-1, required=True)
@click.option("-g", "--global", "is_global", is_flag=True, help="Save to/search common knowledge")
@click.option("-p", "--project", "project_name", help="Explicitly set project name")
@click.option("-a", "--all", "search_all", is_flag=True, help="Search across all projects")
@click.option("-n", "--limit", default=0, help="Number of results (0=smart filtering, default)")
@click.option("--dry-run", is_flag=True, help="Preview import without saving")
@click.option("-f", "--file", "file_path", help="Import from custom file path")
def cmd(
    args: tuple[str, ...],
    is_global: bool,
    project_name: Optional[str],
    search_all: bool,
    limit: int,
    dry_run: bool,
    file_path: Optional[str],
) -> None:
    """Save, search, or import shell commands.

    \b
    SAVE MODE (2 arguments):
      brn cmd "description" "command"
      Example: brn cmd "list pods with node info" "kubectl get pods -o wide"

    \b
    SEARCH MODE (1 argument):
      brn cmd "search query"
      Example: brn cmd "kubectl pods"

    \b
    PLUGIN COMMANDS:
      brn cmd plugins              List available command plugins
      brn cmd import <plugin>      Import commands from a plugin
      brn cmd import -f <file>     Import from custom YAML file
      brn cmd import <plugin> --dry-run   Preview without saving
    """
    if not args:
        click.echo(click.style("Error: cmd requires at least 1 argument", fg="red"), err=True)
        sys.exit(1)

    first_arg = args[0]

    # Handle special subcommands
    if first_arg == "plugins":
        _cmd_plugins()
        return

    if first_arg == "import":
        plugin_name = args[1] if len(args) > 1 else None
        _cmd_import(
            plugin_name=plugin_name,
            file_path=file_path,
            is_global=is_global,
            project_name=project_name,
            dry_run=dry_run,
        )
        return

    # Original cmd behavior
    if len(args) == 2:
        # SAVE mode: description, command
        description, command = args

        # Determine project
        if is_global:
            project = COMMON_PROJECT
        elif project_name:
            project = project_name
        else:
            project = detect_project()

        # Save to database
        db = get_db()
        entry_id = db.add_entry(
            content=description,
            project=project,
            entry_type="cmd",
            artifact=command,
        )

        # Save to vector database for semantic search
        vector_db = get_vector_db()
        vector_db.add_entry(
            entry_id=entry_id,
            content=description,
            project=project,
            entry_type="cmd",
            artifact=command,
        )

        # Confirmation message
        project_str = format_project_name(project)
        click.echo(f'Saved command to {project_str}: "{description}" (id: {entry_id})')

    elif len(args) == 1:
        # SEARCH mode
        query = args[0]
        db = get_db()

        # Determine project scope
        if is_global:
            project = COMMON_PROJECT
            include_common = False
        elif project_name:
            project = project_name
            include_common = True
        else:
            project = detect_project()
            include_common = True

        # Perform hybrid search filtered to cmd entries
        vector_db = get_vector_db()
        searcher = HybridSearcher(db, vector_db)
        results = searcher.search_with_scores(
            query,
            project=project if not search_all else None,
            include_common=include_common,
            search_all=search_all,
            limit=limit,
            entry_type="cmd",
        )

        if not results:
            click.echo(click.style("No commands found.", dim=True))
            return

        for result in results:
            click.echo(format_cmd_result(result))

    else:
        click.echo(
            click.style("Error: cmd requires 1 argument (search) or 2 arguments (save)", fg="red"),
            err=True,
        )
        click.echo('Usage: brn cmd "description" "command"  (save)', err=True)
        click.echo('       brn cmd "search query"           (search)', err=True)
        click.echo("       brn cmd plugins                  (list plugins)", err=True)
        click.echo("       brn cmd import <plugin>          (import plugin)", err=True)
        sys.exit(1)


def _cmd_plugins() -> None:
    """List available command plugins."""
    plugins = list_plugins()

    if not plugins:
        click.echo(click.style("No plugins available.", dim=True))
        return

    click.echo(click.style("Available command plugins:", bold=True))
    click.echo()
    for name, description, source in plugins:
        source_str = click.style(f"[{source}]", dim=True)
        click.echo(f"  {click.style(name, fg='cyan')}  {source_str}")
        if description:
            click.echo(f"    {description}")
    click.echo()
    click.echo("Import a plugin: brn cmd import <plugin-name>")


def _cmd_import(
    plugin_name: Optional[str],
    file_path: Optional[str],
    is_global: bool,
    project_name: Optional[str],
    dry_run: bool,
) -> None:
    """Import commands from a plugin."""
    # Determine source
    source = file_path if file_path else plugin_name
    if not source:
        click.echo(click.style("Error: Specify a plugin name or use -f <file>", fg="red"), err=True)
        click.echo("Available plugins: brn cmd plugins", err=True)
        sys.exit(1)

    # Load plugin
    plugin = load_plugin(source)
    if not plugin:
        click.echo(click.style(f"Error: Plugin '{source}' not found.", fg="red"), err=True)
        click.echo("Available plugins: brn cmd plugins", err=True)
        sys.exit(1)

    # Determine project
    if is_global:
        project = COMMON_PROJECT
    elif project_name:
        project = project_name
    else:
        project = detect_project()

    click.echo(f"Importing plugin: {click.style(plugin.name, fg='cyan')}")
    click.echo(f"  {plugin.description}")
    click.echo(f"  Commands: {len(plugin.commands)}")
    click.echo(f"  Target: {format_project_name(project)}")
    click.echo()

    if dry_run:
        click.echo(click.style("Dry run - commands that would be imported:", bold=True))
        for cmd_entry in plugin.commands:
            tags = ", ".join(plugin.tags + cmd_entry.tags)
            click.echo(f"  [{tags}] {cmd_entry.description}")
            click.echo(f"    $ {click.style(cmd_entry.command, fg='green')}")
        return

    # Import commands
    db = get_db()
    vector_db = get_vector_db()

    imported = 0
    skipped = 0

    for cmd_entry in plugin.commands:
        # Check for duplicate (same command already exists)
        if db.command_exists(cmd_entry.command):
            skipped += 1
            continue

        # Combine plugin tags with command-specific tags
        all_tags = plugin.tags + cmd_entry.tags
        tags_str = ",".join(all_tags) if all_tags else None

        # Save to database
        entry_id = db.add_entry(
            content=cmd_entry.description,
            project=project,
            entry_type="cmd",
            artifact=cmd_entry.command,
            tags=tags_str,
        )

        # Save to vector database
        vector_db.add_entry(
            entry_id=entry_id,
            content=cmd_entry.description,
            project=project,
            entry_type="cmd",
            artifact=cmd_entry.command,
            tags=tags_str,
        )

        imported += 1

    click.echo(click.style(f"Imported {imported} commands.", fg="green"))
    if skipped > 0:
        click.echo(click.style(f"Skipped {skipped} duplicates.", dim=True))


@main.command()
@click.option("--force", "-f", is_flag=True, help="Re-embed all entries (not just missing)")
def sync(force: bool) -> None:
    """Sync entries to the vector database for semantic search.

    This generates embeddings for any entries that don't have them yet.
    Useful after upgrading from an older version or if the vector DB is corrupted.
    """
    db = get_db()
    vector_db = get_vector_db()

    # Get all entries from SQLite
    all_ids = db.get_all_entry_ids()
    total_count = len(all_ids)

    if total_count == 0:
        click.echo(click.style("No entries to sync.", dim=True))
        return

    if force:
        # Re-embed everything
        missing_ids = all_ids
        click.echo(f"Force sync: re-embedding all {total_count} entries...")
    else:
        # Find entries missing from vector DB
        missing_ids = vector_db.get_missing_entry_ids(all_ids)

    if not missing_ids:
        click.echo(click.style("All entries are already synced.", fg="green"))
        return

    click.echo(f"Found {len(missing_ids)} entries to sync (of {total_count} total)...")

    # Get entries to embed
    entries_data = db.get_all_entries_for_embedding()
    entries_to_embed = [e for e in entries_data if e[0] in set(missing_ids)]

    # Batch embed with progress
    bar: Any
    with click.progressbar(length=len(entries_to_embed), label="Generating embeddings") as bar:
        batch_size = 32
        for i in range(0, len(entries_to_embed), batch_size):
            batch = entries_to_embed[i : i + batch_size]
            vector_db.add_entries_batch(batch)
            bar.update(len(batch))

    click.echo(click.style(f"Synced {len(entries_to_embed)} entries.", fg="green"))


if __name__ == "__main__":
    main()
