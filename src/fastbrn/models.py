"""Data models for FastBrn."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class Entry:
    """A knowledge snippet entry."""

    id: int
    content: str
    project: str
    source: Optional[str]
    tags: Optional[str]
    created_at: datetime
    type: str = "note"
    artifact: Optional[str] = None

    @classmethod
    def from_row(cls, row: tuple[Any, ...]) -> "Entry":
        """Create an Entry from a database row."""
        return cls(
            id=row[0],
            content=row[1],
            project=row[2],
            source=row[3],
            tags=row[4],
            created_at=datetime.fromisoformat(row[5]) if isinstance(row[5], str) else row[5],
            type=row[6] if len(row) > 6 and row[6] else "note",
            artifact=row[7] if len(row) > 7 else None,
        )

    def tags_list(self) -> list[str]:
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(",")]


@dataclass
class SearchResult:
    """A search result with scores from hybrid search."""

    entry: Entry
    fts_score: Optional[float] = None
    semantic_score: Optional[float] = None
    rrf_score: Optional[float] = None
