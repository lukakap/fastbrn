"""Database operations for FastBrn."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from fastbrn.migrations import run_migrations
from fastbrn.models import Entry
from fastbrn.utils import COMMON_PROJECT

# Default database location
DEFAULT_DB_DIR = Path.home() / ".fastbrn"
DEFAULT_DB_PATH = DEFAULT_DB_DIR / "brain.db"


class Database:
    """SQLite database wrapper for FastBrn."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or DEFAULT_DB_PATH
        self._ensure_db_dir()
        self._init_db()

    def _ensure_db_dir(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            run_migrations(conn)

    def add_entry(
        self,
        content: str,
        project: str = COMMON_PROJECT,
        source: Optional[str] = None,
        tags: Optional[str] = None,
    ) -> int:
        """Add a new entry and return its ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO entries (content, project, source, tags) VALUES (?, ?, ?, ?)",
                (content, project, source, tags),
            )
            conn.commit()
            return cursor.lastrowid or 0

    def get_entry(self, entry_id: int) -> Optional[Entry]:
        """Get an entry by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, content, project, source, tags, created_at FROM entries WHERE id = ?",
                (entry_id,),
            )
            row = cursor.fetchone()
            if row:
                return Entry.from_row(row)
            return None

    def delete_entry(self, entry_id: int) -> bool:
        """Delete an entry by ID. Returns True if deleted."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
            conn.commit()
            return cursor.rowcount > 0

    def update_entry_project(self, entry_id: int, project: str) -> bool:
        """Update an entry's project. Returns True if updated."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE entries SET project = ? WHERE id = ?",
                (project, entry_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def search(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 10,
    ) -> list[Entry]:
        """
        Search entries using FTS5.

        Args:
            query: Search query
            project: Specific project to search (None = current project)
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Maximum number of results
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Build the WHERE clause for project filtering
            if search_all:
                project_clause = ""
                params: list[Any] = []
            elif include_common and project:
                project_clause = "AND (e.project = ? OR e.project = ?)"
                params = [project, COMMON_PROJECT]
            elif project:
                project_clause = "AND e.project = ?"
                params = [project]
            else:
                project_clause = "AND e.project = ?"
                params = [COMMON_PROJECT]

            # FTS5 search with ranking
            sql = f"""
                SELECT e.id, e.content, e.project, e.source, e.tags, e.created_at
                FROM entries e
                JOIN entries_fts fts ON e.id = fts.rowid
                WHERE entries_fts MATCH ?
                {project_clause}
                ORDER BY rank
                LIMIT ?
            """

            cursor.execute(sql, [query] + params + [limit])
            return [Entry.from_row(row) for row in cursor.fetchall()]

    def list_entries(
        self,
        project: Optional[str] = None,
        include_common: bool = True,
        list_all: bool = False,
        limit: int = 20,
    ) -> list[Entry]:
        """
        List entries sorted by created_at descending.

        Args:
            project: Specific project to list
            include_common: Include common entries
            list_all: List from all projects
            limit: Maximum number of results
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if list_all:
                where_clause = ""
                params: list[Any] = []
            elif include_common and project:
                where_clause = "WHERE project = ? OR project = ?"
                params = [project, COMMON_PROJECT]
            elif project:
                where_clause = "WHERE project = ?"
                params = [project]
            else:
                where_clause = "WHERE project = ?"
                params = [COMMON_PROJECT]

            sql = f"""
                SELECT id, content, project, source, tags, created_at
                FROM entries
                {where_clause}
                ORDER BY created_at DESC
                LIMIT ?
            """

            cursor.execute(sql, params + [limit])
            return [Entry.from_row(row) for row in cursor.fetchall()]

    def get_project_counts(self) -> dict[str, int]:
        """Get entry counts grouped by project."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT project, COUNT(*) FROM entries GROUP BY project ORDER BY project"
            )
            return dict(cursor.fetchall())

    def export_entries(self, project: Optional[str] = None) -> list[dict[str, Any]]:
        """Export entries as a list of dictionaries."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if project:
                cursor.execute(
                    """
                    SELECT id, content, project, source, tags, created_at
                    FROM entries WHERE project = ?
                    ORDER BY created_at DESC
                    """,
                    (project,),
                )
            else:
                cursor.execute(
                    """
                    SELECT id, content, project, source, tags, created_at
                    FROM entries
                    ORDER BY created_at DESC
                    """
                )

            entries = []
            for row in cursor.fetchall():
                entry = Entry.from_row(row)
                entries.append(
                    {
                        "id": entry.id,
                        "content": entry.content,
                        "project": entry.project,
                        "source": entry.source,
                        "tags": entry.tags,
                        "created_at": entry.created_at.isoformat(),
                    }
                )
            return entries

    def export_json(self, project: Optional[str] = None) -> str:
        """Export entries as JSON string."""
        return json.dumps(self.export_entries(project), indent=2, ensure_ascii=False)

    def get_all_entry_ids(self) -> list[int]:
        """Get all entry IDs in the database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM entries ORDER BY id")
            return [row[0] for row in cursor.fetchall()]

    def get_entries_by_ids(self, entry_ids: list[int]) -> list[Entry]:
        """Get entries by a list of IDs.

        Args:
            entry_ids: List of entry IDs to fetch

        Returns:
            List of Entry objects (order not guaranteed)
        """
        if not entry_ids:
            return []

        with self._get_connection() as conn:
            cursor = conn.cursor()
            placeholders = ",".join("?" * len(entry_ids))
            cursor.execute(
                f"""
                SELECT id, content, project, source, tags, created_at
                FROM entries WHERE id IN ({placeholders})
                """,
                entry_ids,
            )
            return [Entry.from_row(row) for row in cursor.fetchall()]

    def get_all_entries_for_embedding(self) -> list[tuple[int, str, str, Optional[str]]]:
        """Get all entries in format suitable for batch embedding.

        Returns:
            List of (id, content, project, tags) tuples
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, content, project, tags FROM entries ORDER BY id")
            return cursor.fetchall()
