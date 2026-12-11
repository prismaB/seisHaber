"""Collect enabled sources independently using the existing adapters."""

import json
from pathlib import Path

from seishaber.collect import SOURCES, build_collector
from seishaber.operations import open_repository
from seishaber.database.repository import RawRecord

# Explicit registry. Existing modules remain independently maintained.
COLLECTORS = {source: (lambda source=source: build_collector(source)) for source in SOURCES}
CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "sources.json"


def enabled_sources():
    enabled = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["enabled"]
    if not isinstance(enabled, list) or any(source not in COLLECTORS for source in enabled):
        raise ValueError("Invalid enabled source configuration")
    return enabled


def collect_sources(sources=None):
    """Return serializable per-source results; continue after source failures."""
    results = []
    with open_repository(exclusive=True) as (repository, check_lock):
        for source in enabled_sources() if sources is None else sources:
            run_id = None
            try:
                check_lock()
                collector = COLLECTORS[source]()
                run_id = repository.start_run(source)
                result, invalid = collector.collect_validated()
                records = []
                for article in result.articles:
                    record = RawRecord.from_article(article)
                    try:
                        record.validated()
                    except ValueError:
                        invalid = [*invalid, article]
                    else:
                        records.append(record)
                inserted = repository.store_many(records)
                repository.finish_run(run_id, status="partial" if invalid else "succeeded",
                                      collected_count=len(records), invalid_count=len(invalid))
                results.append({"source": source, "inserted": inserted,
                                "collected": len(records), "invalid": len(invalid), "status": "succeeded"})
            except Exception as exc:
                if run_id is not None:
                    repository.finish_run(run_id, status="failed", error=type(exc).__name__)
                results.append({"source": source, "status": "failed", "error": str(exc)})
    return results
