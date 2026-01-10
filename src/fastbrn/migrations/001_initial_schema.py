from sqlite3 import Cursor

from fastbrn.migrations.base import Migration


class InitialSchemaMigration(Migration):
    version = "001"
    name = "initial_schema"

    def upgrade(self, cursor: Cursor) -> None:
        cursor.execute("""
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                project TEXT DEFAULT 'common',
                source TEXT,
                tags TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

    def downgrade(self, cursor: Cursor) -> None:
        cursor.execute("""
            DROP TABLE IF EXISTS entries
        """)


migration = InitialSchemaMigration()
