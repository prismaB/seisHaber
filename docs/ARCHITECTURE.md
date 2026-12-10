# Architecture

Status: Draft, pending architecture review.

## Pipeline

External sources
    -> Source collectors
    -> Raw MySQL storage
    -> Independent inspection
    -> Normalized articles

## Requirements

- Independent source modules
- Source-specific configuration and tests
- Shared HTTP client
- Common versioned article contract
- Source-specific failure isolation
- MySQL persistence
- JSONL exports grouped by source
- Independent inspection and reprocessing
- Linux and Docker compatibility

## Technology

- Python: default implementation
- MySQL: authoritative database
- SQLAlchemy and Alembic: proposed persistence tools
- HTTPX and Feedparser: proposed collection tools
- TypeScript/Node.js: only when justified
- Docker Compose: deployment

The architect must finalize the module boundaries,
data contract and storage strategy before implementation.
