# FastBrn

Fast CLI tool for saving and retrieving knowledge snippets with project-based organization.

## Installation

### Option 1: Install from GitHub (Recommended)

```bash
# Using pipx (recommended for CLI tools)
pipx install git+https://github.com/YOUR_USERNAME/fastbrn.git

# Or using pip
pip install git+https://github.com/YOUR_USERNAME/fastbrn.git
```

### Option 2: Install from source

```bash
git clone https://github.com/YOUR_USERNAME/fastbrn.git
cd fastbrn
poetry build
pipx install dist/fastbrn-*.whl
```

### Option 3: Development install

```bash
git clone https://github.com/YOUR_USERNAME/fastbrn.git
cd fastbrn
poetry install
poetry run fastbrn --help
```

## Usage

### Save a snippet

```bash
# Auto-detect project from git repo
fastbrn add "Redis SCAN is safer than KEYS for large datasets"

# Save to global/common knowledge
fastbrn add -g "Use httpx for async HTTP requests"

# With source and tags
fastbrn add -s "slack" -t "postgres,performance" "Enable pg_stat_statements"

# Pipe content
cat snippet.txt | fastbrn add -t "bash"
```

### Search snippets

```bash
# Search current project + common
fastbrn search "redis memory"

# Search all projects
fastbrn search -a "docker networking"

# Search only common knowledge
fastbrn search -g "async http"
```

### List entries

```bash
# List current project + common
fastbrn list

# List all projects
fastbrn list -a

# Limit results
fastbrn list -n 5
```

### Other commands

```bash
# Show full entry
fastbrn show 42

# Delete entry
fastbrn delete 42

# Promote to common knowledge
fastbrn promote 42

# List projects with counts
fastbrn projects

# Export to JSON
fastbrn export -o backup.json
```

## Development

```bash
# Install dev dependencies
poetry install

# Run tests
poetry run pytest

# Run linting
poetry run ruff check . # linter, Finds bugs, bad patterns, unused imports, style issues. (replaces Flake8, isort, pylint)
poetry run ruff format . # Consistent style (replaces black)

# Type checking
poetry run mypy src # Catches type errors before runtime.

# Install pre-commit hooks
poetry run pre-commit install
```

### Local Development with pipx

When actively developing, you can test the CLI as an installed tool:

```bash
# Build and install locally
make install-local

# Now use it anywhere
fastbrn --help
```

The `--force` flag reinstalls even if the version hasn't changed, which is useful for quick iteration.

## Releasing & Versioning

### Version Management

The version is defined in `pyproject.toml`. Use Poetry's built-in commands to bump it:

```bash
poetry version patch   # 0.1.0 → 0.1.1 (bug fixes)
poetry version minor   # 0.1.0 → 0.2.0 (new features)
poetry version major   # 0.1.0 → 1.0.0 (breaking changes)
poetry version 1.2.3   # Set explicit version
```

### Release Workflow

When ready to release a new version:

```bash
# 1. Ensure tests pass
poetry run pytest

# 2. Bump version
poetry version patch  # or minor/major

# 3. Build distribution
poetry build

# 4. Commit the version change
git add pyproject.toml
git commit -m "Release v$(poetry version -s)"
git tag "v$(poetry version -s)"
git push && git push --tags
```

### Updating for Users

**Users who installed from GitHub:**
```bash
# Upgrade to latest
pipx upgrade fastbrn

# Or reinstall to force update
pipx install git+https://github.com/lukakap/fastbrn.git --force
```

## Data Storage

All data is stored locally in `~/.fastbrn/`:

| File | Purpose |
|------|---------|
| `brain.db` | SQLite database with FTS5 full-text search (BM25 ranking) |
| `chroma/` | ChromaDB vector database for semantic search (embeddings) |

The hybrid search combines both: FTS5 for keyword matching and ChromaDB for semantic similarity, merged using Reciprocal Rank Fusion (RRF).
