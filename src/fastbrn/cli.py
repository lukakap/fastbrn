"""CLI interface for FastBrn."""

import sys
from typing import Any, Optional

import click

from fastbrn.db import Database
from fastbrn.search import HybridSearcher
from fastbrn.utils import (
    COMMON_PROJECT,
    detect_project,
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
@click.option("-n", "--limit", default=10, help="Number of results (default: 10)")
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
    if mode == "fts":
        # Full-text search only (original behavior)
        if search_all:
            entries = db.search(query, search_all=True, limit=limit)
        else:
            entries = db.search(query, project=project, include_common=include_common, limit=limit)
    elif mode == "semantic":
        # Semantic search only
        vector_db = get_vector_db()
        searcher = HybridSearcher(db, vector_db)
        entries = searcher.semantic_search(
            query,
            project=project if not search_all else None,
            include_common=include_common,
            search_all=search_all,
            limit=limit,
        )
    else:
        # Hybrid search (default)
        vector_db = get_vector_db()
        searcher = HybridSearcher(db, vector_db)
        entries = searcher.search(
            query,
            project=project if not search_all else None,
            include_common=include_common,
            search_all=search_all,
            limit=limit,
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
