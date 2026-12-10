# Changelog

## 0.1.0 (release candidate)

- Collect metadata from Hacker News, Cloudflare, GitHub Blog and Releases, and Hugging Face Blog.
- Store source records in MySQL with Alembic migrations and source-scoped duplicate prevention.
- Inspect and reprocess stored records, and export per-source JSONL.
- Provide manual CLI commands, an optional foreground scheduler and a minimal Docker Compose setup.
- Document installation, source configuration and test database requirements.

Automatic backfill, persisted checkpoints and production deployment verification remain future work.
