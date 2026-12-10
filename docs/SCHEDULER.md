# Scheduler

The scheduler is a single-process Linux component using standard-library
threads. Configure each source and inspection job independently in
config/scheduler.toml, then provide callbacks that invoke the existing
collection or inspection entry points.

On startup, wire the raw-record repository's
recover_interrupted_runs method as the scheduler recovery callback. Wire a
failure reporter as on_failure so exhausted retries are visible to the
operator. SIGINT and SIGTERM request graceful shutdown; active callbacks are
joined before the process exits.

Missed intervals are coalesced: after restart, each job becomes due immediately
and runs once. Retries use bounded exponential delays. Overlap protection is
within one scheduler process; deployment must run one scheduler instance until
a shared cross-process lock is introduced and verified.
