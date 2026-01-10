from sqlite3 import Cursor

from fastbrn.migrations.base import Migration


class AddFtsSearchMigration(Migration):
    version = "002"
    name = "add_fts_search"

    def upgrade(self, cursor: Cursor) -> None:
        # Create FTS5 virtual table for full-text search
        cursor.execute("""
            CREATE VIRTUAL TABLE entries_fts USING fts5(
                content,
                source,
                tags,
                content='entries',
                content_rowid='id'
            )
        """)

        # Trigger to sync FTS on INSERT
        cursor.execute("""
            CREATE TRIGGER entries_ai AFTER INSERT ON entries BEGIN
                INSERT INTO entries_fts(rowid, content, source, tags)
                VALUES (new.id, new.content, new.source, new.tags);
            END
        """)

        # Trigger to sync FTS on DELETE
        cursor.execute("""
            CREATE TRIGGER entries_ad AFTER DELETE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags)
                VALUES('delete', old.id, old.content, old.source, old.tags);
            END
        """)

        # Trigger to sync FTS on UPDATE
        cursor.execute("""
            CREATE TRIGGER entries_au AFTER UPDATE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags)
                VALUES('delete', old.id, old.content, old.source, old.tags);
                INSERT INTO entries_fts(rowid, content, source, tags)
                VALUES (new.id, new.content, new.source, new.tags);
            END
        """)

    def downgrade(self, cursor: Cursor) -> None:
        cursor.execute("DROP TRIGGER IF EXISTS entries_ai")
        cursor.execute("DROP TRIGGER IF EXISTS entries_ad")
        cursor.execute("DROP TRIGGER IF EXISTS entries_au")
        cursor.execute("DROP TABLE IF EXISTS entries_fts")


migration = AddFtsSearchMigration()
