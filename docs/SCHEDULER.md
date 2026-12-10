# Scheduler

Run `python -m seis_haber.schedule` in the configured virtual environment
after migrating the database. Configure each supported source independently
in `config/scheduler.toml`. The scheduler marks unfinished source runs as
failed before dispatch and records the outcome of each new collection pass.

Jobs are due immediately at startup. Missed intervals are coalesced into one
run. The HTTP client retries transient requests, and scheduler job retries
apply only to transient source transport failures. Inspection retries
transient persistence failures in its own engine. Exhausted source failures
are reported on stderr while other sources continue. Database failures
reported by a job stop the scheduler.

SIGINT and SIGTERM stop dispatch and let active jobs finish. A MySQL named lock
allows one scheduler or manual writer per database. Read-only exports can
run concurrently. The scheduler checks lock ownership before dispatch.
If the lock connection drops during a running callback, that callback may
finish before shutdown. Keep one scheduler instance per database.

A source pass stores a bounded set of recent entries. No historical backfill
or persisted feed cursor is configured. Adjust the source limit and interval
to the expected volume. Set `CLOUDFLARE_USER_AGENT` to include an operator
contact URL or email before polling Cloudflare Status regularly.
