"""Run configured source and inspection jobs in the foreground."""

import argparse
from functools import partial
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError

from seis_haber.collect import SOURCES, build_collector, collect_and_store
from seis_haber.inspect import inspect_records
from seis_haber.operations import open_repository
from seis_haber.scheduler import Job, Scheduler, load_config
from seishaber.http import HttpClient, HttpClientError


DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "scheduler.toml"


def _failure(name, error):
    print(f"{name} failed: {type(error).__name__}", file=sys.stderr, flush=True)


def _retryable_source_failure(error):
    while error is not None:
        if isinstance(error, HttpClientError):
            cause = error.__cause__
            if isinstance(cause, HTTPError):
                return cause.code in HttpClient.RETRYABLE_STATUS
            return isinstance(cause, (URLError, TimeoutError, OSError))
        error = error.__cause__
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    try:
        from sqlalchemy.exc import SQLAlchemyError

        config = load_config(args.config)
        if not config.jobs:
            raise ValueError("configure at least one job")
        with open_repository(exclusive=True) as (repository, check_lock):
            callbacks = {"inspect_pending": partial(inspect_records, repository)}
            jobs = []
            for name, (interval, retries) in config.jobs.items():
                source = name.removeprefix("collect_")
                if name.startswith("collect_") and source in SOURCES:
                    callback = partial(collect_and_store, build_collector(source), repository)
                elif name in callbacks:
                    callback = callbacks[name]
                else:
                    raise ValueError(f"unknown scheduler job {name!r}")
                jobs.append(Job(
                    name, interval, callback, max_retries=retries,
                    retry_if=_retryable_source_failure,
                ))

            def recover():
                count = repository.recover_interrupted_runs()
                print(f"Recovered interrupted source runs: {count}.", flush=True)

            database_failed = False

            def report_failure(name, error):
                nonlocal database_failed
                _failure(name, error)
                if isinstance(error, SQLAlchemyError) or isinstance(error.__cause__, SQLAlchemyError):
                    database_failed = True
                    scheduler.stop()

            scheduler = Scheduler(
                jobs, poll_interval_seconds=config.poll_interval_seconds,
                recover=recover, on_failure=report_failure,
            )
            scheduler.install_signal_handlers()
            try:
                scheduler.run_forever(before_dispatch=check_lock)
            finally:
                scheduler.stop()
                scheduler.wait()
            if database_failed:
                return 1
    except (ImportError, OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        print(f"Scheduler failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
