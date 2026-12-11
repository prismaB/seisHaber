"""Dependency-free interval scheduler with per-job isolation and bounded retries."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import signal
import threading
import time
import tomllib
from typing import Callable, Mapping

JobCallback = Callable[[], None]


@dataclass(frozen=True, slots=True)
class Job:
    name: str
    interval_seconds: float
    callback: JobCallback
    max_retries: int = 2
    retry_delay_seconds: float = 1.0
    retry_if: Callable[[Exception], bool] | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("job name must be non-empty")
        if self.interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if type(self.max_retries) is not int or not 0 <= self.max_retries <= 10:
            raise ValueError("max_retries must be between 0 and 10")
        if self.retry_delay_seconds < 0:
            raise ValueError("retry_delay_seconds must be non-negative")


@dataclass(frozen=True, slots=True)
class SchedulerConfig:
    poll_interval_seconds: float
    jobs: Mapping[str, tuple[float, int]]

    def __post_init__(self) -> None:
        if self.poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be positive")
        for name, (interval, retries) in self.jobs.items():
            if not name.strip() or interval <= 0 or type(retries) is not int or not 0 <= retries <= 10:
                raise ValueError(f"invalid schedule for {name!r}")


def load_config(path: str | Path) -> SchedulerConfig:
    """Load interval and retry settings from a TOML schedule file."""
    with Path(path).open("rb") as stream:
        raw = tomllib.load(stream)
    polling = raw.get("scheduler", {})
    schedules = raw.get("jobs", {})
    jobs = {
        name: (float(values["interval_seconds"]), int(values.get("max_retries", 2)))
        for name, values in schedules.items()
    }
    return SchedulerConfig(float(polling.get("poll_interval_seconds", 1)), jobs)


class Scheduler:
    """Run due callbacks concurrently and prevent same-job overlap.

    Missed intervals are coalesced into one run after restart. The optional
    recovery callback can mark persisted running jobs as interrupted.
    """

    def __init__(
        self,
        jobs: list[Job],
        *,
        poll_interval_seconds: float = 1.0,
        recover: Callable[[], None] | None = None,
        on_failure: Callable[[str, Exception], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be positive")
        names = [job.name for job in jobs]
        if len(names) != len(set(names)):
            raise ValueError("job names must be unique")
        self.jobs = {job.name: job for job in jobs}
        self.poll_interval_seconds = poll_interval_seconds
        self.recover = recover
        self.on_failure = on_failure
        self.clock = clock
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._active: set[str] = set()
        self._last_started: dict[str, float] = {}
        self._threads: set[threading.Thread] = set()
        self._started = False

    def start(self) -> None:
        """Recover interrupted persisted runs once before scheduling."""
        if self._started:
            return
        self._started = True
        if self.recover is not None:
            self.recover()

    def run_pending(self, *, now: float | None = None) -> list[str]:
        """Start due independent jobs and return their names."""
        self.start()
        current = self.clock() if now is None else now
        started: list[str] = []
        with self._lock:
            for name, job in self.jobs.items():
                if self._stop.is_set():
                    break
                last = self._last_started.get(name)
                if name in self._active or (last is not None and current - last < job.interval_seconds):
                    continue
                self._active.add(name)
                self._last_started[name] = current
                thread = threading.Thread(target=self._run_job, args=(job,), name=f"seishaber-{name}")
                self._threads.add(thread)
                thread.start()
                started.append(name)
        return started

    def _run_job(self, job: Job) -> None:
        try:
            for attempt in range(job.max_retries + 1):
                if self._stop.is_set():
                    return
                try:
                    job.callback()
                    return
                except Exception as exc:
                    if (
                        attempt >= job.max_retries
                        or self._stop.is_set()
                        or (job.retry_if is not None and not job.retry_if(exc))
                    ):
                        if self.on_failure is not None:
                            try:
                                self.on_failure(job.name, exc)
                            except Exception:
                                pass
                        return
                    if self._stop.wait(job.retry_delay_seconds * (2**attempt)):
                        return
        finally:
            with self._lock:
                self._active.discard(job.name)
                self._threads.discard(threading.current_thread())

    def run_forever(self, *, before_dispatch: Callable[[], None] | None = None) -> None:
        self.start()
        while not self._stop.is_set():
            if before_dispatch is not None:
                before_dispatch()
            self.run_pending()
            self._stop.wait(self.poll_interval_seconds)
        self.wait()

    def stop(self) -> None:
        """Request graceful stop and prevent further retries or dispatch."""
        self._stop.set()

    def wait(self) -> None:
        """Join running jobs after a stop request."""
        current = threading.current_thread()
        with self._lock:
            threads = tuple(self._threads)
        for thread in threads:
            if thread is not current:
                thread.join()

    def install_signal_handlers(self) -> None:
        """Map Linux SIGINT and SIGTERM to graceful scheduler shutdown."""
        signal.signal(signal.SIGINT, lambda _signum, _frame: self.stop())
        signal.signal(signal.SIGTERM, lambda _signum, _frame: self.stop())
