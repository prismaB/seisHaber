import threading
import time
from pathlib import Path

import pytest

from seishaber.scheduler import Job, Scheduler, load_config


def test_config_loads_source_specific_intervals():
    config = load_config(Path(__file__).parents[1] / "config" / "scheduler.toml")
    assert config.jobs["collect_donanimhaber"] == (900.0, 1)
    assert "collect_hackernews" not in config.jobs
    assert not any("cloudflare" in job for job in config.jobs)
    assert config.jobs["inspect_pending"] == (60.0, 2)


def test_due_jobs_run_independently_and_source_jobs_do_not_overlap():
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def slow():
        calls.append("source")
        entered.set()
        release.wait(2)

    scheduler = Scheduler([Job("source", 10, slow), Job("other", 10, lambda: calls.append("other"))])
    assert set(scheduler.run_pending(now=1)) == {"source", "other"}
    assert entered.wait(1)
    assert scheduler.run_pending(now=2) == []
    release.set()
    scheduler.wait()
    assert calls.count("source") == 1
    assert calls.count("other") == 1


def test_failures_are_isolated_and_transient_job_errors_are_retried():
    calls = {"flaky": 0, "healthy": 0}

    def flaky():
        calls["flaky"] += 1
        if calls["flaky"] < 3:
            raise RuntimeError("temporary")

    scheduler = Scheduler(
        [
            Job("flaky", 10, flaky, max_retries=2, retry_delay_seconds=0),
            Job("healthy", 10, lambda: calls.__setitem__("healthy", calls["healthy"] + 1)),
        ]
    )
    scheduler.run_pending(now=1)
    scheduler.wait()
    assert calls == {"flaky": 3, "healthy": 1}


def test_exhausted_job_reports_failure():
    failures = []
    scheduler = Scheduler(
        [Job("broken", 10, lambda: (_ for _ in ()).throw(RuntimeError("failed")), max_retries=1, retry_delay_seconds=0)],
        on_failure=lambda name, error: failures.append((name, str(error))),
    )
    scheduler.run_pending(now=1)
    scheduler.wait()
    assert failures == [("broken", "failed")]


def test_permanent_failure_is_not_retried():
    attempts = []
    failures = []

    def fail():
        attempts.append(1)
        raise ValueError("permanent")

    scheduler = Scheduler(
        [Job("source", 10, fail, retry_if=lambda error: isinstance(error, OSError))],
        on_failure=lambda name, error: failures.append(name),
    )
    scheduler.run_pending(now=1)
    scheduler.wait()
    assert attempts == [1]
    assert failures == ["source"]


def test_recovery_callback_runs_once_and_missed_jobs_run_after_restart():
    recovered = []
    calls = []
    scheduler = Scheduler(
        [Job("source", 100, lambda: calls.append("run"))],
        recover=lambda: recovered.append("recovered"),
    )
    assert scheduler.run_pending(now=1000) == ["source"]
    scheduler.wait()
    scheduler.run_pending(now=1001)
    scheduler.wait()
    assert recovered == ["recovered"]
    assert calls == ["run"]


def test_graceful_stop_waits_for_current_callback():
    entered = threading.Event()
    release = threading.Event()
    scheduler = Scheduler([Job("source", 10, lambda: (entered.set(), release.wait(2)))])
    scheduler.run_pending(now=1)
    assert entered.wait(1)
    stopper = threading.Thread(target=lambda: (scheduler.stop(), scheduler.wait()))
    stopper.start()
    time.sleep(0.02)
    assert stopper.is_alive()
    release.set()
    stopper.join(1)
    assert not stopper.is_alive()


def test_invalid_job_configuration_is_rejected():
    with pytest.raises(ValueError):
        Job("source", 0, lambda: None)
    with pytest.raises(ValueError):
        Scheduler([Job("same", 1, lambda: None), Job("same", 2, lambda: None)])
