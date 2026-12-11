"""Collect enabled sources independently using the existing adapters."""

import json
import os
from pathlib import Path

from seishaber.collect import SOURCES, build_collector
from seishaber.operations import open_repository
from seishaber.database.repository import RawRecord

# Explicit registry. Existing modules remain independently maintained.
COLLECTORS = {source: (lambda source=source: build_collector(source)) for source in SOURCES}
CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "sources.json"


def enabled_sources():
    if os.environ.get("DATABASE_URL"):
        with open_repository() as repository:
            settings = repository.source_settings()
        return [source for source in COLLECTORS if settings.get(source, False)]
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
                stats = getattr(collector, "last_stats", {})
                repository.finish_run(run_id, status="partial" if invalid else "succeeded",
                                      collected_count=len(records), invalid_count=len(invalid))
                results.append({"source": source, "source_name": getattr(collector, "source_name", source),
                                "status": "succeeded", "run_id": run_id, "fetched": stats.get("fetched", len(result.articles)),
                                "accepted": len(records), "inserted": inserted,
                                "duplicates": len(records) - inserted, "excluded": stats.get("excluded", 0),
                                "exclusion_reasons": stats.get("exclusion_reasons", {}),
                                "invalid": len(invalid)})
            except Exception as exc:
                if run_id is not None:
                    repository.finish_run(run_id, status="failed", error=type(exc).__name__)
                results.append({"source": source, "source_name": getattr(collector, "source_name", source) if run_id is not None else source,
                                "status": "failed", "run_id": run_id, "fetched": 0, "accepted": 0,
                                "inserted": 0, "duplicates": 0, "excluded": 0, "error": str(exc)})
    return results
