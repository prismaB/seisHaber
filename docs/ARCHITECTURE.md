# Architecture

Status: Approved by project owner on 2026-12-10.

## System shape

The system is a single Python application with independently runnable
collection and inspection commands. MySQL is the authoritative store. Sources
are integrated as isolated modules in the same process; this does not require
services, a dashboard, or a message broker.

```text
Collection command -> source collector -> shared validation -> MySQL raw records
Inspection command -> pending raw records -> normalize/validate -> MySQL article records
MySQL records -> per-source JSONL export
```

Collection never performs inspection implicitly. Inspection never makes source
network requests. Both may be scheduled independently on Linux or run in Docker.

## Collector contract

Each source module implements the same small contract:

- It has a stable, lowercase `source_id` and source-specific configuration.
- `collect(since, cursor)` performs one bounded collection pass and returns
  zero or more `CollectedArticle` records plus an optional next cursor.
- A record carries the common article fields, the source's stable item ID when
  available, and the original source payload when retention is permitted.
- Collectors do not write to the database, normalize records, or call another
  source module. The runner owns persistence and per-source execution.
- Network access uses shared HTTP utilities with explicit timeouts and bounded
  retry behavior. Source adapters document verified endpoints and access and
  retention restrictions in `docs/SOURCES.md` before activation.

The runner validates each result against the schema version. Invalid records
are recorded as source-scoped collection errors and do not discard valid
records from that pass. A collector failure is recorded for that source and
does not stop other sources. The runner continues with the next source; no
unbounded automatic retry is performed. Retry scheduling and operator recovery
remain deployment policy.

## Versioned article schema

The first contract version is `schema_version = 1`. Fields are encoded in
English and timestamps use UTC ISO 8601. Required fields:

| Field | Meaning |
|---|---|
| `schema_version` | Integer contract version (`1`) |
| `source_id` | Stable identifier for the originating integration |
| `source_item_id` | Stable source item identifier, nullable if unavailable |
| `canonical_url` | Original publisher's canonical item URL, nullable if unavailable |
| `title` | Source-provided title |
| `published_at` | Source publication time in UTC, nullable if unavailable |
| `collected_at` | Time the collector observed the item in UTC |
| `raw_payload` | Original source record, nullable or omitted when retention is not permitted |

No summary, inferred author, or normalized content is required in this
collection contract. Inspection produces a separately versioned normalized
article record linked to its raw record; it must preserve source attribution
and original values. A schema change that alters field meaning or requiredness
increments the schema version. Readers explicitly support versions rather than
silently reinterpreting old records.

## Module boundaries

- `core`: contract definitions, schema validation, shared HTTP and parsing
  utilities, configuration primitives. It has no source-specific behavior.
- `collectors/<source_id>`: one source adapter and its configuration/tests per
  source. It converts verified source responses to the common contract.
- `storage`: MySQL connection/session management, migrations and repositories.
  It does not fetch or parse source responses.
- `inspection`: reads stored raw records, validates and normalizes them,
  persists inspection outcomes, and supports reprocessing. It does not fetch
  external sources.
- `cli` / `runner`: explicit collection and inspection entry points, source
  selection, run reporting and isolation. Scheduling is an external invocation
  of these commands, not part of collector modules.
- `exports`: deterministic source-specific JSONL generation from MySQL records.

These are logical Python package boundaries; avoid introducing extra services
or abstractions until a concrete requirement needs them.

## MySQL storage strategy

MySQL is the system of record. Persist each fetched item as an append-preserved
raw record with `source_id`, nullable `source_item_id`, nullable
`canonical_url`, `schema_version`, `collected_at`, payload (when permitted),
and collection/inspection status and error metadata. Keep inspected articles in
a separate table linked to the raw record, with normalized fields and an
inspection schema version. Preserve each source's original attribution.

Use a surrogate primary key and a unique source identity where identity is
available: `(source_id, source_item_id)` when the source provides a stable ID.
For records without one, use `(source_id, canonical_url)` only when a canonical
URL is present. Do not merge across sources or infer identity from title
similarity. Repeated collection updates last-seen/collection metadata without
overwriting the first retained raw payload; preserve subsequent payload
variants only if source retention rules and a concrete audit need justify it.
Records lacking both identifiers remain insertable and are not deduplicated by
title.

Persist each source pass and its outcome so a failed pass is distinguishable
from an empty successful pass. Use transactions around each source pass (or
bounded batches for large feeds), not one transaction for all sources. Database
uniqueness constraints provide idempotency under retries. Migrations define
the schema. Source JSONL exports are reproducible read-only projections from
MySQL and are grouped by `source_id`; they are not a second source of truth.

Raw payload retention is conditional on documented source permissions. If raw
retention is disallowed, store only permitted fields and record that policy in
the source integration documentation.

## Failure isolation and recovery

The runner handles sources independently: a source configuration, network,
parse, or persistence failure is recorded with source and run context, then
the next configured source is attempted. A malformed item is quarantined or
marked invalid individually; it does not invalidate its entire feed. Errors
must not be silently converted into successful empty results. Database-wide
unavailability is a shared infrastructure failure: stop the current command
and return a nonzero result rather than claiming successful collection.

Retries are bounded and limited to transient HTTP failures. Do not retry
permanent client errors or validation failures. Re-running collection is safe
through database uniqueness constraints. Inspection can be re-run against
retained raw records without contacting sources; inspection status and errors
are tracked separately from collection status.

## Collection and inspection separation

Collection fetches and stores source records only. Inspection reads those
records later, validates and normalizes them, and stores a linked result. This
allows inspection changes and recovery to run against already collected data.
Each process has its own command and can be scheduled or operated independently.

## Compatibility and deployment

Use Python by default, MySQL, and Docker Compose for a portable Linux
deployment. Dependency versions and scheduling mechanism are implementation
decisions to be set when the corresponding work begins; this document does
not prescribe speculative version pins or a scheduler dependency.

## Current entry point

Run `python main.py` from the project root. The root entry point parses
arguments and calls the collection service or MySQL repository. The FastAPI backend calls services without parsing terminal output. The React
dashboard uses the API and never connects directly to MySQL. Historical summary tables remain untouched in MySQL but
are outside the current application scope.

## Turkish-first source policy

`config/sources.json` enables verified Turkish technology RSS sources for direct
collection. International collectors remain available only when selected.
Cloudflare collection is limited to the official Blog; Status and Changelog
feeds are not registered. Historical MySQL records are retained.

## Editorial management

Editorial state, manual category/tags, notes and article groups are stored in
MySQL without changing source records. Similarity produces reviewable candidate
groups only; confirmation, rejection and primary selection are explicit editor
actions. Collection leaves editorial fields unchanged on repeat fetches.
