# Architecture Decisions

## Accepted

- Project name: seisHaber.
- MySQL is the authoritative data store.
- Each news source has an independent collector module.
- Source-specific Git feature branches are used.
- Collection and inspection are independent operations; inspection uses
  stored records and does not fetch sources.
- Raw records are retained only where source rules permit.
- Source-specific JSONL exports are generated from MySQL.
- Linux and Docker compatibility are required.
- Python is the default; another language needs concrete justification.
- The web dashboard is a future phase. AI and social publishing are out of scope.

## Accepted architecture decisions

- Collector contract: each source module exposes a stable `source_id` and a
  bounded `collect(since, cursor)` operation returning common versioned
  `CollectedArticle` records and an optional cursor. Collectors do not persist
  records; the runner validates and writes them.
- Article contract v1: `schema_version`, `source_id`, nullable
  `source_item_id`, nullable `canonical_url`, `title`, nullable UTC
  `published_at`, UTC `collected_at`, and optional/nullable `raw_payload`.
  Inspection output is a separately versioned record linked to the raw record.
- Package boundaries: `core`, `collectors/<source_id>`, `storage`,
  `inspection`, `cli`/`runner`, and `exports`, as defined in
  `docs/ARCHITECTURE.md`.
- MySQL identity: unique source-scoped stable item ID when available; otherwise
  source plus canonical URL when present. Do not deduplicate by title or merge
  across publishers. Items without either identifier are retained without
  deduplication. Keep first retained raw payload unchanged on a repeat fetch.
- Failure isolation: record each source/run outcome and continue after
  source-scoped failures; mark malformed items individually. Treat database
  unavailability as a command-level failure. Retry only transient HTTP errors
  with bounded attempts; use idempotent persistence for recovery.
- Store raw collection records and normalized inspection results separately;
  export JSONL as a reproducible projection from MySQL.

## Still open

- Exact dependencies and supported version ranges.
- Concrete SQL column types, indexing and migration tooling details.
- Scheduler implementation and deployment cadence.
- Per-source endpoint verification, authentication, access limits and
  retention permissions (tracked in `docs/SOURCES.md`).
- Operational retention duration and backup policy.

## Superseding decision: direct execution

The current application entry point is root-level `main.py` with standard-library
`argparse`. Collection is a callable service. Historical summary tables are
retained in MySQL, but summarization is outside the current product scope.

## Turkish-first source policy

Default collection uses verified Turkish technology RSS feeds. International
collectors are disabled by default. Cloudflare only supports its Blog feed;
previous Status and Changelog records remain in MySQL.

## Public article visibility

- The public feed and direct article URLs include only `APPROVED` articles
  from enabled sources. Publication eligibility is evaluated on each request.
- Newly collected records remain `NEW`. Source toggles and editorial changes
  affect publication without deleting historical records.
- Authenticated editors can read records in every editorial state. Public
  responses do not include saved state, editorial fields, notes or groups.
