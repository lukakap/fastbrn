"""Vector database operations using ChromaDB for semantic search."""

import contextlib
import os
from pathlib import Path
from typing import TYPE_CHECKING, Optional

# Disable ChromaDB telemetry before import to suppress noisy error messages
os.environ.setdefault("ANONYMIZED_TELEMETRY", "false")

from fastbrn.embeddings import generate_embedding, generate_embeddings

if TYPE_CHECKING:
    import chromadb

# Default vector database location (alongside SQLite database)
DEFAULT_VECTOR_DB_DIR = Path.home() / ".fastbrn" / "chroma"

# Collection name for knowledge entries
COLLECTION_NAME = "entries"


class VectorDatabase:
    """ChromaDB wrapper for vector storage and semantic search."""

    def __init__(self, db_path: Optional[Path] = None, ephemeral: bool = False) -> None:
        self.db_path = db_path or DEFAULT_VECTOR_DB_DIR
        self.ephemeral = ephemeral
        self._client: Optional[chromadb.ClientAPI] = None
        self._collection: Optional[chromadb.Collection] = None

    def _ensure_client(self) -> "chromadb.ClientAPI":
        """Lazy initialization of ChromaDB client."""
        if self._client is None:
            import chromadb

            if self.ephemeral:
                self._client = chromadb.EphemeralClient()
            else:
                self.db_path.mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(path=str(self.db_path))
        return self._client

    def _get_collection(self) -> "chromadb.Collection":
        """Get or create the entries collection."""
        if self._collection is None:
            client = self._ensure_client()
            self._collection = client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},  # Use cosine similarity
            )
        return self._collection

    def add_entry(
        self,
        entry_id: int,
        content: str,
        project: str,
        tags: Optional[str] = None,
        entry_type: str = "note",
        artifact: Optional[str] = None,
    ) -> None:
        """Add an entry to the vector database.

        Args:
            entry_id: The SQLite entry ID (used as document ID)
            content: The text content to embed
            project: Project name for metadata filtering
            tags: Optional tags for metadata
            entry_type: Entry type ('note' or 'cmd')
            artifact: For cmd entries, the exact command
        """
        collection = self._get_collection()

        # For cmd entries, combine description and artifact for better semantic matching
        embed_text = content
        if entry_type == "cmd" and artifact:
            embed_text = f"{content}\n{artifact}"

        embedding = generate_embedding(embed_text)

        metadata: dict[str, str] = {"project": project, "type": entry_type}
        if tags:
            metadata["tags"] = tags

        collection.add(
            ids=[str(entry_id)],
            embeddings=[embedding],
            documents=[embed_text],
            metadatas=[metadata],
        )

    def add_entries_batch(
        self,
        entries: list[tuple[int, str, str, Optional[str], str, Optional[str]]],
    ) -> None:
        """Add multiple entries in batch for efficiency.

        Args:
            entries: List of (entry_id, content, project, tags, type, artifact) tuples
        """
        if not entries:
            return

        collection = self._get_collection()

        ids = [str(e[0]) for e in entries]
        # For cmd entries, combine content and artifact for embedding
        contents = []
        for e in entries:
            content = e[1]
            entry_type = e[4] if len(e) > 4 else "note"
            artifact = e[5] if len(e) > 5 else None
            if entry_type == "cmd" and artifact:
                content = f"{content}\n{artifact}"
            contents.append(content)

        metadatas = [
            {
                "project": e[2],
                "type": e[4] if len(e) > 4 else "note",
                **({"tags": e[3]} if e[3] else {}),
            }
            for e in entries
        ]

        embeddings = generate_embeddings(contents)

        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=contents,
            metadatas=metadatas,
        )

    def delete_entry(self, entry_id: int) -> None:
        """Delete an entry from the vector database.

        Args:
            entry_id: The SQLite entry ID to delete
        """
        collection = self._get_collection()
        collection.delete(ids=[str(entry_id)])

    def update_entry_project(self, entry_id: int, project: str) -> None:
        """Update the project metadata for an entry.

        Args:
            entry_id: The entry ID to update
            project: New project name
        """
        collection = self._get_collection()
        collection.update(
            ids=[str(entry_id)],
            metadatas=[{"project": project}],
        )

    def search(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 10,
        entry_type: Optional[str] = None,
    ) -> list[tuple[int, float]]:
        """Search for similar entries using vector similarity.

        Args:
            query: Search query text
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Maximum number of results
            entry_type: Filter by entry type ('note', 'cmd', or None for all)

        Returns:
            List of (entry_id, similarity_score) tuples, sorted by similarity
        """
        collection = self._get_collection()
        query_embedding = generate_embedding(query)

        # Build where filter for project and type filtering
        conditions: list[dict] = []  # type: ignore[type-arg]

        if not search_all:
            if include_common and project and project != "common":
                conditions.append({"$or": [{"project": project}, {"project": "common"}]})
            elif project:
                conditions.append({"project": project})
            else:
                conditions.append({"project": "common"})

        if entry_type:
            conditions.append({"type": entry_type})

        where_filter: Optional[dict] = None  # type: ignore[type-arg]
        if len(conditions) == 1:
            where_filter = conditions[0]
        elif len(conditions) > 1:
            where_filter = {"$and": conditions}

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=limit,
            where=where_filter,
            include=["distances"],
        )

        # Convert results to (entry_id, score) tuples
        # ChromaDB returns distances, lower is better for cosine
        # Convert to similarity score (1 - distance for cosine)
        entry_scores: list[tuple[int, float]] = []
        if results["ids"] and results["distances"]:
            for entry_id_str, distance in zip(results["ids"][0], results["distances"][0]):
                entry_id = int(entry_id_str)
                # Convert cosine distance to similarity (1 - distance)
                similarity = 1 - distance
                entry_scores.append((entry_id, similarity))

        return entry_scores

    def get_entry_count(self) -> int:
        """Get the number of entries in the vector database."""
        collection = self._get_collection()
        return int(collection.count())

    def has_entry(self, entry_id: int) -> bool:
        """Check if an entry exists in the vector database.

        Args:
            entry_id: The entry ID to check

        Returns:
            True if the entry exists
        """
        collection = self._get_collection()
        result = collection.get(ids=[str(entry_id)])
        return len(result["ids"]) > 0

    def get_missing_entry_ids(self, all_ids: list[int]) -> list[int]:
        """Find entry IDs that exist in SQLite but not in ChromaDB.

        Args:
            all_ids: List of all entry IDs from SQLite

        Returns:
            List of entry IDs missing from the vector database
        """
        collection = self._get_collection()

        # ChromaDB's get with non-existent IDs just returns empty
        # So we need to check each ID - but we can batch this
        existing_result = collection.get(ids=[str(i) for i in all_ids])
        existing_ids = {int(id_str) for id_str in existing_result["ids"]}

        return [id_ for id_ in all_ids if id_ not in existing_ids]

    def reset(self) -> None:
        """Delete and recreate the collection. Used for testing."""
        import chromadb.errors

        client = self._ensure_client()
        with contextlib.suppress(ValueError, chromadb.errors.NotFoundError):
            client.delete_collection(COLLECTION_NAME)
        self._collection = None
