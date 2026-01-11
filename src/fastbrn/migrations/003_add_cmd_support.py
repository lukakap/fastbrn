from sqlite3 import Cursor

from fastbrn.migrations.base import Migration


class AddCmdSupportMigration(Migration):
    version = "003"
    name = "add_cmd_support"

    def upgrade(self, cursor: Cursor) -> None:
        # Add type column (default 'note' for existing entries)
        cursor.execute("""
            ALTER TABLE entries ADD COLUMN type TEXT DEFAULT 'note'
        """)

        # Add artifact column (for storing exact commands)
        cursor.execute("""
            ALTER TABLE entries ADD COLUMN artifact TEXT
        """)

        # Drop existing FTS triggers
        cursor.execute("DROP TRIGGER IF EXISTS entries_ai")
        cursor.execute("DROP TRIGGER IF EXISTS entries_ad")
        cursor.execute("DROP TRIGGER IF EXISTS entries_au")

        # Drop and recreate FTS table to include artifact
        cursor.execute("DROP TABLE IF EXISTS entries_fts")

        cursor.execute("""
            CREATE VIRTUAL TABLE entries_fts USING fts5(
                content,
                source,
                tags,
                artifact,
                content='entries',
                content_rowid='id'
            )
        """)

        # Repopulate FTS with existing entries
        cursor.execute("""
            INSERT INTO entries_fts(rowid, content, source, tags, artifact)
            SELECT id, content, source, tags, artifact FROM entries
        """)

        # Recreate triggers with artifact field
        cursor.execute("""
            CREATE TRIGGER entries_ai AFTER INSERT ON entries BEGIN
                INSERT INTO entries_fts(rowid, content, source, tags, artifact)
                VALUES (new.id, new.content, new.source, new.tags, new.artifact);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER entries_ad AFTER DELETE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags, artifact)
                VALUES('delete', old.id, old.content, old.source, old.tags, old.artifact);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER entries_au AFTER UPDATE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags, artifact)
                VALUES('delete', old.id, old.content, old.source, old.tags, old.artifact);
                INSERT INTO entries_fts(rowid, content, source, tags, artifact)
                VALUES (new.id, new.content, new.source, new.tags, new.artifact);
            END
        """)

    def downgrade(self, cursor: Cursor) -> None:
        # Drop triggers
        cursor.execute("DROP TRIGGER IF EXISTS entries_ai")
        cursor.execute("DROP TRIGGER IF EXISTS entries_ad")
        cursor.execute("DROP TRIGGER IF EXISTS entries_au")

        # Recreate FTS without artifact
        cursor.execute("DROP TABLE IF EXISTS entries_fts")
        cursor.execute("""
            CREATE VIRTUAL TABLE entries_fts USING fts5(
                content,
                source,
                tags,
                content='entries',
                content_rowid='id'
            )
        """)

        # Repopulate
        cursor.execute("""
            INSERT INTO entries_fts(rowid, content, source, tags)
            SELECT id, content, source, tags FROM entries
        """)

        # Recreate original triggers
        cursor.execute("""
            CREATE TRIGGER entries_ai AFTER INSERT ON entries BEGIN
                INSERT INTO entries_fts(rowid, content, source, tags)
                VALUES (new.id, new.content, new.source, new.tags);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER entries_ad AFTER DELETE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags)
                VALUES('delete', old.id, old.content, old.source, old.tags);
            END
        """)

        cursor.execute("""
            CREATE TRIGGER entries_au AFTER UPDATE ON entries BEGIN
                INSERT INTO entries_fts(entries_fts, rowid, content, source, tags)
                VALUES('delete', old.id, old.content, old.source, old.tags);
                INSERT INTO entries_fts(rowid, content, source, tags)
                VALUES (new.id, new.content, new.source, new.tags);
            END
        """)

        # Note: SQLite doesn't support DROP COLUMN easily
        # The type and artifact columns will remain but unused


migration = AddCmdSupportMigration()
