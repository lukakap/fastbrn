"""Utility functions for FastBrn."""

from datetime import datetime
from pathlib import Path
from typing import Optional

import click

from fastbrn.models import Entry, SearchResult

# Constants
COMMON_PROJECT = "common"
DEFAULT_TRUNCATE_LENGTH = 100


def detect_project() -> str:
    """
    Walk up from current directory looking for .git folder.
    If found, return the directory name as project name.
    If not found, return 'common'.
    """
    path = Path.cwd()
    while path != path.parent:
        if (path / ".git").exists():
            return path.name
        path = path.parent
    return COMMON_PROJECT


def truncate_content(content: str, max_length: int = DEFAULT_TRUNCATE_LENGTH) -> str:
    """Truncate content to max_length characters with ellipsis."""
    content = content.replace("\n", " ").strip()
    if len(content) <= max_length:
        return content
    return content[: max_length - 3] + "..."


def format_relative_date(dt: datetime) -> str:
    """Format datetime as relative time for recent, absolute for older."""
    now = datetime.now()
    diff = now - dt

    seconds = diff.total_seconds()
    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    elif seconds < 172800:
        return "yesterday"
    elif seconds < 604800:
        days = int(seconds / 86400)
        return f"{days} days ago"
    else:
        return dt.strftime("%Y-%m-%d")


def format_project_name(project: str) -> str:
    """Format project name with color."""
    if project == COMMON_PROJECT:
        return click.style(project, fg="green")
    return click.style(project, fg="cyan")


def format_entry_list(entry: Entry) -> str:
    """Format an entry for list/search display."""
    lines = []

    # Header line: [id] project (date)
    id_str = click.style(f"[{entry.id}]", dim=True)
    project_str = format_project_name(entry.project)
    date_str = click.style(f"({format_relative_date(entry.created_at)})", dim=True)
    lines.append(f"{id_str} {project_str} {date_str}")

    # Content (truncated)
    lines.append(truncate_content(entry.content))

    # Source and tags (if present)
    meta_parts = []
    if entry.source:
        meta_parts.append(f"source: {entry.source}")
    if entry.tags:
        tags_formatted = click.style(entry.tags, fg="yellow")
        meta_parts.append(f"tags: {tags_formatted}")
    if meta_parts:
        lines.append(" | ".join(meta_parts))

    lines.append("---")
    return "\n".join(lines)


def format_entry_full(entry: Entry) -> str:
    """Format an entry for full display (show command)."""
    lines = [
        f"ID: {entry.id}",
        f"Project: {format_project_name(entry.project)}",
        f"Created: {entry.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Type: {entry.type}",
    ]

    if entry.source:
        lines.append(f"Source: {entry.source}")
    if entry.tags:
        lines.append(f"Tags: {click.style(entry.tags, fg='yellow')}")

    lines.append("")
    if entry.type == "cmd" and entry.artifact:
        lines.append("Description:")
        lines.append("---")
        lines.append(entry.content)
        lines.append("---")
        lines.append("")
        lines.append("Command:")
        lines.append("---")
        lines.append(click.style(entry.artifact, fg="cyan", bold=True))
        lines.append("---")
    else:
        lines.append("Content:")
        lines.append("---")
        lines.append(entry.content)
        lines.append("---")

    return "\n".join(lines)


def format_cmd_entry(entry: Entry) -> str:
    """Format a cmd entry for search results display.

    Output format:
    [42] list pods with node info
       $ kubectl get pods -o wide
    """
    lines = []

    # Header line: [id] description
    id_str = click.style(f"[{entry.id}]", fg="blue")
    lines.append(f"{id_str} {entry.content}")

    # Command (indented with $ prompt, green for visibility)
    if entry.artifact:
        prompt = click.style("$", dim=True)
        cmd_str = click.style(entry.artifact, fg="green")
        lines.append(f"   {prompt} {cmd_str}")

    lines.append("")
    return "\n".join(lines)


def format_score_bar(score: Optional[float], label: str, color: str) -> str:
    """Format a score as a mini progress bar."""
    if score is None:
        return click.style(f"{label}: ---", dim=True)

    # Score is 0-1, show as percentage
    pct = int(score * 100)
    bar_width = 10
    filled = int(score * bar_width)
    bar = "█" * filled + "░" * (bar_width - filled)
    return click.style(f"{label}:", dim=True) + click.style(f" {bar} {pct:3d}%", fg=color)


def format_cmd_result(result: SearchResult) -> str:
    """Format a cmd SearchResult with scores for display.

    Output format:
    [42] list pods with node info
       $ kubectl get pods -o wide
       FTS: ████░░░░░░  40%  Sem: ████████░░  85%  RRF: ██████░░░░  62%
    """
    entry = result.entry
    lines = []

    # Header line: [id] description
    id_str = click.style(f"[{entry.id}]", fg="blue")
    lines.append(f"{id_str} {entry.content}")

    # Command (indented with $ prompt, green for visibility)
    if entry.artifact:
        prompt = click.style("$", dim=True)
        cmd_str = click.style(entry.artifact, fg="green")
        lines.append(f"   {prompt} {cmd_str}")

    # Scores line
    score_parts = []
    score_parts.append(format_score_bar(result.fts_score, "FTS", "yellow"))
    score_parts.append(format_score_bar(result.semantic_score, "Sem", "magenta"))

    # Normalize RRF score for display (it's typically small, ~0.03)
    # Max theoretical RRF score with k=60 is 1/61 + 1/61 = 0.0328
    rrf_normalized = None
    if result.rrf_score is not None:
        rrf_normalized = min(result.rrf_score / 0.033, 1.0)
    score_parts.append(format_score_bar(rrf_normalized, "RRF", "cyan"))

    lines.append("   " + "  ".join(score_parts))
    lines.append("")
    return "\n".join(lines)
