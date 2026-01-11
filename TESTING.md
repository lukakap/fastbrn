# Manual Testing Guide

Quick reference commands for manually testing fastbrn CLI.

## Setup

```bash
# Ensure you're in a git repo for project detection
cd /path/to/some-project

# Or use explicit project flags
```

---

## 1. Adding Notes

### Basic add
```bash
fastbrn add "Redis uses single-threaded event loop for performance"
fastbrn add "PostgreSQL JSONB is faster than JSON for queries"
fastbrn add "Use connection pooling to avoid TCP overhead"
```

### Global (common) knowledge
```bash
fastbrn add -g "Always use parameterized queries to prevent SQL injection"
fastbrn add -g "REST APIs should be stateless"
fastbrn add -g "Use environment variables for secrets, never hardcode"
```

### With explicit project
```bash
fastbrn add -p kubernetes "Use resource limits to prevent OOM kills"
fastbrn add -p kubernetes "Liveness probes should not depend on external services"
fastbrn add -p docker "Multi-stage builds reduce image size"
fastbrn add -p docker "Use .dockerignore to exclude unnecessary files"
```

### With source
```bash
fastbrn add -s "slack" "The deploy bug was caused by stale cache"
fastbrn add -s "meeting" "Q1 priority: migrate to new auth service"
fastbrn add -g -s "docs" "OAuth2 refresh tokens expire after 30 days"
```

### With tags
```bash
fastbrn add -t "performance,database" "Index columns used in WHERE clauses"
fastbrn add -t "security" -g "Rotate API keys every 90 days"
fastbrn add -t "debugging,logs" "Use structured logging with correlation IDs"
```

### Combined options
```bash
fastbrn add -g -s "postmortem" -t "incident,database" "Connection pool exhaustion caused by leaked connections"
```

### From stdin (piping)
```bash
echo "Piped content from script" | fastbrn add -g
cat error.log | fastbrn add -t "debug" -s "logs"
```

---

## 2. Adding Commands (brn cmd)

### Basic command save
```bash
fastbrn cmd "list all pods with node info" "kubectl get pods -o wide"
fastbrn cmd "check pod resource usage" "kubectl top pods"
fastbrn cmd "view pod logs with follow" "kubectl logs -f <pod-name>"
```

### Global commands
```bash
fastbrn cmd -g "find large files" "find . -type f -size +100M"
fastbrn cmd -g "check disk usage" "df -h"
fastbrn cmd -g "list listening ports" "lsof -i -P -n | grep LISTEN"
fastbrn cmd -g "kill process on port" "kill -9 \$(lsof -t -i:8080)"
```

### Project-specific commands
```bash
fastbrn cmd -p kubernetes "get all resources in namespace" "kubectl get all -n <namespace>"
fastbrn cmd -p kubernetes "describe failing pod" "kubectl describe pod <pod-name>"
fastbrn cmd -p docker "remove all stopped containers" "docker container prune -f"
fastbrn cmd -p docker "remove dangling images" "docker image prune -f"
fastbrn cmd -p git-ops "interactive rebase last 5" "git rebase -i HEAD~5"
```

---

## 3. Searching

### Search notes (hybrid search - default)
```bash
fastbrn search "database performance"
fastbrn search "redis caching"
fastbrn search "security best practices"
```

### Search modes
```bash
fastbrn search -m fts "SQL injection"       # Full-text only
fastbrn search -m semantic "fast queries"   # Vector/semantic only
fastbrn search -m hybrid "connection pool"  # Both combined (default)
```

### Search scopes
```bash
fastbrn search -g "API security"            # Global/common only
fastbrn search -p kubernetes "pod restart"  # Specific project + common
fastbrn search -a "docker build"            # All projects
```

### Search with limit
```bash
fastbrn search -n 5 "performance"           # Top 5 results
fastbrn search -n 20 -a "database"          # Top 20 from all
```

---

## 4. Importing Command Plugins

### List available plugins
```bash
fastbrn cmd plugins
```

### Preview import (dry-run)
```bash
fastbrn cmd import kubectl --dry-run
fastbrn cmd import docker --dry-run
fastbrn cmd import git --dry-run
```

### Import plugins
```bash
fastbrn cmd import -g kubectl              # Import to common knowledge
fastbrn cmd import -p k8s-project kubectl  # Import to specific project
fastbrn cmd import docker                  # Import to current project
```

### Import from custom file
```bash
fastbrn cmd import -f ~/my-commands.yaml
```

---

## 5. Searching Commands (brn cmd)

### Basic command search
```bash
fastbrn cmd "kubectl pods"
fastbrn cmd "docker cleanup"
fastbrn cmd "find files"
fastbrn cmd "port"
```

### Command search with scopes
```bash
fastbrn cmd -g "disk"                       # Global commands only
fastbrn cmd -p kubernetes "logs"            # K8s project + common
fastbrn cmd -a "docker"                     # All projects
```

### Command search with limit
```bash
fastbrn cmd -n 5 "kubectl"                  # Top 5 kubectl commands
```

---

## 6. Listing Entries

### List recent
```bash
fastbrn list                                # Current project + common
fastbrn list -g                             # Global only
fastbrn list -p kubernetes                  # Specific project + common
fastbrn list -a                             # All projects
```

### With limit
```bash
fastbrn list -n 5                           # Last 5 entries
fastbrn list -a -n 50                       # Last 50 from all
```

---

## 7. Show, Delete, Promote

### Show full entry
```bash
fastbrn show 1
fastbrn show 42
```

### Delete entry
```bash
fastbrn delete 1                            # With confirmation
fastbrn delete -f 1                         # Force (no confirmation)
```

### Promote to global
```bash
fastbrn promote 5                           # Move entry 5 to common
```

---

## 8. Other Commands

### View projects
```bash
fastbrn projects                            # List all projects with counts
```

### Export
```bash
fastbrn export                              # Export all as JSON
fastbrn export -p kubernetes                # Export specific project
fastbrn export -o backup.json               # Export to file
```

### Sync vector DB
```bash
fastbrn sync                                # Sync missing entries
fastbrn sync -f                             # Force re-sync all
```

---

## 9. Complete Test Scenario

```bash
# Setup test data across projects
fastbrn add -g "Global note 1"
fastbrn add -g "Global note 2 about databases"
fastbrn add -p proj-a "Project A note"
fastbrn add -p proj-b "Project B note about APIs"

fastbrn cmd -g "global command" "echo global"
fastbrn cmd -p proj-a "proj-a command" "echo proj-a"
fastbrn cmd -p proj-b "proj-b command" "echo proj-b"

# Verify counts
fastbrn projects

# Test searches
fastbrn search -g "global"
fastbrn search -a "note"
fastbrn cmd -a "echo"

# Test show
fastbrn show 1

# Test promote
fastbrn promote 3

# Verify
fastbrn projects

# Cleanup (optional)
fastbrn delete -f 1
fastbrn delete -f 2
# ... etc
```

---

## 10. Edge Cases

```bash
# Empty search
fastbrn search "xyznonexistent123"
fastbrn cmd "xyznonexistent123"

# Long content
fastbrn add "$(python3 -c 'print("x" * 1000)')"

# Special characters
fastbrn add "Content with 'quotes' and \"double quotes\""
fastbrn cmd "pipe command" "cat file.txt | grep 'pattern' | wc -l"

# Unicode
fastbrn add "Unicode test: emoji test, Chinese characters"
```

---

## Quick Reset (Development)

```bash
# Remove local data (careful!)
rm -rf ~/.fastbrn

# Re-run to create fresh DB
fastbrn projects
```
