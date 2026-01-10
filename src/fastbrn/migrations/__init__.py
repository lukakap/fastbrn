import importlib
import re
import sqlite3
from pathlib import Path

from fastbrn.migrations.base import Migration

# table to track applied migrations
MIGRATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
"""


def get_applied_versions(cursor: sqlite3.Cursor) -> set[str]:
    cursor.execute("SELECT version FROM schema_migrations")
    return {row[0] for row in cursor.fetchall()}


def get_migration_files() -> list[Path]:
    migrations_dir = Path(__file__).parent
    pattern = re.compile(r"^\d{3}_.*\.py$")  # Matches 001_something.py

    files = [f for f in migrations_dir.iterdir() if f.is_file() and pattern.match(f.name)]
    return sorted(files)  # Alphabetical = version order due to numeric prefix


def load_migration(file_path: Path) -> Migration:
    module_name = f"fastbrn.migrations.{file_path.stem}"
    module = importlib.import_module(module_name)
    migration: Migration = module.migration
    return migration


def run_migrations(conn: sqlite3.Connection) -> list[str]:
    """
    Run all pending migrations.

    Returns list of applied migration versions.
    """

    cursor = conn.cursor()

    cursor.execute(MIGRATIONS_TABLE)
    conn.commit()

    applied = get_applied_versions(cursor)
    newly_applied = []

    for file_path in get_migration_files():
        migration = load_migration(file_path)

        if migration.version in applied:
            continue

        try:
            migration.upgrade(cursor)
            cursor.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                (migration.version, migration.name),
            )
            conn.commit()
            newly_applied.append(migration.version)
        except Exception as e:
            conn.rollback()
            raise RuntimeError(
                f"Migration {migration.version} ({migration.name}) failed: {e}"
            ) from e

    return newly_applied
