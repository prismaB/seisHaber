Implement only the Cloudflare source module.

Read AGENTS.md, docs/ARCHITECTURE.md and docs/SOURCES.md.
Use feature/source-cloudflare.

Implement cloudflare.py, its source configuration,
fixtures and dedicated tests.

Verify official Blog, Changelog and Status feeds.
Use existing shared contracts and HTTP utilities.

Collect permitted metadata and persist it through the
existing storage interface.

Do not modify other collectors or database schemas.

Verify malformed feeds, missing fields, timeouts,
repeated collection and failure isolation.

Record actual live verification and test results.
