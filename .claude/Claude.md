# fastbrn - Personal Knowledge Management CLI

## What
CLI tool for software engineers to save and retrieve work-related knowledge across projects.

## Problem
Knowledge scattered across Notion, Slack, docs, code repos. Hard to recall past solutions.

## Core Commands
- `brn save` - Save notes/solutions while working
- `brn search` - Query past knowledge with hybrid search
- `brn list` - Browse entries

## Tech Stack
- Python + Click + Rich
- SQLite FTS5 (full-text search with BM25)
- ChromaDB (vector search with HNSW)
- OpenAI embeddings (text-embedding-3-small)
- Local storage: `~/.brn/`

## Search Architecture
1. Full-text search (BM25) + Vector search (cosine similarity)
2. Reciprocal Rank Fusion (RRF) to combine results
3. Auto-detect git repo/project context

## Data Model
```
KnowledgeEntry: id, content, title, project, tags, timestamps, embedding
```

## Phases
1. MVP: SQLite FTS5 + manual tagging
2. Add ChromaDB + embeddings + hybrid search
3. Auto-context detection, smart features
4. Advanced ingestion (Slack, meetings, git)

## Philosophy
Local-first, CLI-native, context-aware, simple but powerful.

---

## Scratchpad (Task Context)

**At session start**: Check if `.claude/scratchpad.md` exists. If yes, read it to restore task context.

### Files
- `.claude/scratchpad.example.md` - Template (don't edit)
- `.claude/scratchpad.md` - Active task (created when needed)
- `.claude/archive/` - Completed tasks
