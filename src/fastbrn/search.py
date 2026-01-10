"""Hybrid search combining FTS5 and vector search with Reciprocal Rank Fusion."""

from typing import TYPE_CHECKING, Optional

from fastbrn.models import Entry

if TYPE_CHECKING:
    from fastbrn.db import Database
    from fastbrn.vector_db import VectorDatabase


def reciprocal_rank_fusion(
    fts_results: list[tuple[int, int]],
    vector_results: list[tuple[int, float]],
    k: int = 60,
) -> list[tuple[int, float]]:
    """Combine FTS5 and vector search results using Reciprocal Rank Fusion.

    RRF is a simple but effective method for combining ranked lists from
    different retrieval systems. Score = sum(1 / (k + rank)) for each list.

    Args:
        fts_results: List of (entry_id, rank) from FTS5 search (rank starts at 1)
        vector_results: List of (entry_id, similarity_score) from vector search
        k: RRF constant (default 60, standard value from literature)

    Returns:
        List of (entry_id, rrf_score) tuples sorted by score descending
    """
    scores: dict[int, float] = {}

    # Add FTS5 contribution (rank-based)
    for rank, (entry_id, _) in enumerate(fts_results, start=1):
        scores[entry_id] = scores.get(entry_id, 0.0) + 1.0 / (k + rank)

    # Add vector search contribution (convert similarity to rank)
    # Vector results are already sorted by similarity descending
    for rank, (entry_id, _) in enumerate(vector_results, start=1):
        scores[entry_id] = scores.get(entry_id, 0.0) + 1.0 / (k + rank)

    # Sort by score descending
    sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_results


class HybridSearcher:
    """Combines full-text search and vector search for hybrid retrieval."""

    def __init__(
        self,
        db: "Database",
        vector_db: "VectorDatabase",
    ) -> None:
        self.db = db
        self.vector_db = vector_db

    def search(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 10,
        _fts_weight: float = 0.5,
        _vector_weight: float = 0.5,
    ) -> list[Entry]:
        """Perform hybrid search combining FTS5 and vector similarity.

        Args:
            query: Search query
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Maximum number of results
            fts_weight: Weight for FTS5 results (0-1)
            vector_weight: Weight for vector results (0-1)

        Returns:
            List of Entry objects sorted by combined relevance
        """
        # Get more results from each method to allow for good fusion
        fetch_limit = limit * 3

        # FTS5 search
        fts_entries = self.db.search(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=fetch_limit,
        )
        fts_results = [(entry.id, i) for i, entry in enumerate(fts_entries, start=1)]

        # Vector search
        vector_results = self.vector_db.search(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=fetch_limit,
        )

        # Combine using RRF
        combined = reciprocal_rank_fusion(fts_results, vector_results)

        # Get top entries
        top_ids = [entry_id for entry_id, _ in combined[:limit]]

        # Fetch full entries and maintain order
        entries_map = {entry.id: entry for entry in fts_entries}
        for entry_id in top_ids:
            if entry_id not in entries_map:
                entry = self.db.get_entry(entry_id)
                if entry:
                    entries_map[entry_id] = entry

        return [entries_map[entry_id] for entry_id in top_ids if entry_id in entries_map]

    def semantic_search(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 10,
    ) -> list[Entry]:
        """Perform pure semantic (vector) search.

        Args:
            query: Search query
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Maximum number of results

        Returns:
            List of Entry objects sorted by semantic similarity
        """
        vector_results = self.vector_db.search(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=limit,
        )

        entries = []
        for entry_id, _ in vector_results:
            entry = self.db.get_entry(entry_id)
            if entry:
                entries.append(entry)

        return entries
