"""Hybrid search combining FTS5 and vector search with Reciprocal Rank Fusion."""

from typing import TYPE_CHECKING, Optional

from fastbrn.models import Entry, SearchResult

if TYPE_CHECKING:
    from fastbrn.db import Database
    from fastbrn.vector_db import VectorDatabase

# Smart filtering defaults
DEFAULT_MAX_SMART_RESULTS = 7
MIN_RRF_RATIO = 0.6  # Filter results below 60% of best RRF score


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


def normalize_bm25_score(bm25_score: float) -> float:
    """Convert BM25 score to a 0-1 range for display.

    BM25 scores are negative, with values closer to 0 being more relevant.
    This converts them to a 0-1 scale where 1 is most relevant.
    """
    # BM25 typically ranges from around -30 to 0 for good matches
    # We'll use a simple sigmoid-like transformation
    return 1.0 / (1.0 + abs(bm25_score) / 10.0)


def filter_by_relevance(
    results: list[SearchResult],
    max_results: int = DEFAULT_MAX_SMART_RESULTS,
    min_rrf_ratio: float = MIN_RRF_RATIO,
) -> list[SearchResult]:
    """Filter search results to return only relevant ones.

    Uses RRF ratio threshold: filters out results where
    result_rrf / best_rrf < min_rrf_ratio.

    Args:
        results: List of SearchResult objects sorted by RRF score descending
        max_results: Maximum number of results to return
        min_rrf_ratio: Minimum ratio of result RRF to best RRF (0-1)

    Returns:
        Filtered list of SearchResult objects
    """
    if not results:
        return []

    best_rrf = results[0].rrf_score
    if best_rrf is None or best_rrf <= 0:
        return results[:max_results]

    filtered = []
    for result in results:
        # Check RRF ratio threshold
        if result.rrf_score is None:
            continue
        rrf_ratio = result.rrf_score / best_rrf
        if rrf_ratio < min_rrf_ratio:
            break  # Results are sorted, so all subsequent will also fail

        filtered.append(result)
        if len(filtered) >= max_results:
            break

    return filtered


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
        limit: int = 0,
        _fts_weight: float = 0.5,
        _vector_weight: float = 0.5,
        entry_type: Optional[str] = None,
    ) -> list[Entry]:
        """Perform hybrid search combining FTS5 and vector similarity.

        Args:
            query: Search query
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Result limit behavior:
                   0 = smart filtering (default, returns up to DEFAULT_MAX_SMART_RESULTS)
                   N > 0 = return exactly N results, no smart filtering
            fts_weight: Weight for FTS5 results (0-1)
            vector_weight: Weight for vector results (0-1)
            entry_type: Filter by entry type ('note', 'cmd', or None for all)

        Returns:
            List of Entry objects sorted by combined relevance
        """
        results = self.search_with_scores(
            query, project, include_common, search_all, limit, entry_type
        )
        return [r.entry for r in results]

    def search_with_scores(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 0,
        entry_type: Optional[str] = None,
    ) -> list[SearchResult]:
        """Perform hybrid search and return results with all scores.

        Args:
            query: Search query
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Result limit behavior:
                   0 = smart filtering (default, returns up to DEFAULT_MAX_SMART_RESULTS)
                   N > 0 = return exactly N results, no smart filtering
            entry_type: Filter by entry type ('note', 'cmd', or None for all)

        Returns:
            List of SearchResult objects with FTS, semantic, and RRF scores
        """
        smart_filter = limit == 0
        effective_limit = DEFAULT_MAX_SMART_RESULTS if smart_filter else limit
        # Get more results from each method to allow for good fusion
        fetch_limit = effective_limit * 3

        # FTS5 search with scores
        fts_entries_with_scores = self.db.search_with_scores(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=fetch_limit,
            entry_type=entry_type,
        )

        # Build maps for FTS results
        fts_entries_map = {entry.id: entry for entry, _ in fts_entries_with_scores}
        fts_scores_map = {
            entry.id: normalize_bm25_score(score) for entry, score in fts_entries_with_scores
        }
        fts_results = [
            (entry.id, i) for i, (entry, _) in enumerate(fts_entries_with_scores, start=1)
        ]

        # Vector search
        vector_results = self.vector_db.search(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=fetch_limit,
            entry_type=entry_type,
        )

        # Build map for semantic scores
        semantic_scores_map = dict(vector_results)

        # Combine using RRF
        combined = reciprocal_rank_fusion(fts_results, vector_results)

        # Build SearchResult objects for top results
        # Fetch more than needed if smart filtering, to allow filtering to work
        fetch_count = fetch_limit if smart_filter else effective_limit
        results: list[SearchResult] = []
        for entry_id, rrf_score in combined[:fetch_count]:
            # Get entry
            if entry_id in fts_entries_map:
                entry = fts_entries_map[entry_id]
            else:
                maybe_entry = self.db.get_entry(entry_id)
                if not maybe_entry:
                    continue
                entry = maybe_entry

            results.append(
                SearchResult(
                    entry=entry,
                    fts_score=fts_scores_map.get(entry_id),
                    semantic_score=semantic_scores_map.get(entry_id),
                    rrf_score=rrf_score,
                )
            )

        # Apply smart filtering if enabled
        if smart_filter:
            return filter_by_relevance(results, max_results=effective_limit)

        return results

    def semantic_search(
        self,
        query: str,
        project: Optional[str] = None,
        include_common: bool = True,
        search_all: bool = False,
        limit: int = 10,
        entry_type: Optional[str] = None,
    ) -> list[Entry]:
        """Perform pure semantic (vector) search.

        Args:
            query: Search query
            project: Specific project to search
            include_common: Include common entries in results
            search_all: Search all projects
            limit: Maximum number of results
            entry_type: Filter by entry type ('note', 'cmd', or None for all)

        Returns:
            List of Entry objects sorted by semantic similarity
        """
        vector_results = self.vector_db.search(
            query=query,
            project=project,
            include_common=include_common,
            search_all=search_all,
            limit=limit,
            entry_type=entry_type,
        )

        entries = []
        for entry_id, _ in vector_results:
            entry = self.db.get_entry(entry_id)
            if entry:
                entries.append(entry)

        return entries
