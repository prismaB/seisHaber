from datetime import datetime, timezone

import pytest

from seis_haber.inspection import InspectionEngine, normalize_record
from seis_haber.inspection.engine import InspectionTransientError


def raw(**updates):
    row = {
        "id": 1,
        "source_id": "example",
        "source_item_id": "item-1",
        "canonical_url": "HTTPS://Example.com/story/#comments",
        "schema_version": 1,
        "title": "  A   <b>Useful</b> Story ",
        "published_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "raw_payload": {"source": "kept"},
    }
    row.update(updates)
    return row


class MemoryRepository:
    def __init__(self, rows):
        self.rows = rows
        self.outcomes = {}
        self.fail_once = False

    def pending_records(self, limit):
        return [row for row in self.rows if row["id"] not in self.outcomes][:limit]

    def records(self, limit):
        return self.rows[:limit]

    def persist_inspection(self, result):
        if self.fail_once:
            self.fail_once = False
            raise InspectionTransientError("temporary store failure")
        self.outcomes[result.raw_record_id] = result

    def has_fingerprint(self, source_id, fingerprint, exclude_raw_id):
        return any(
            raw_id != exclude_raw_id
            and result.source_id == source_id
            and result.fingerprint == fingerprint
            for raw_id, result in self.outcomes.items()
        )


def test_normalization_is_deterministic_and_preserves_attribution():
    first = normalize_record(raw())
    second = normalize_record(raw())
    assert first == second
    assert first.source_id == "example"
    assert first.title == "A Useful Story"
    assert first.canonical_url == "https://example.com/story"
    assert first.fingerprint == second.fingerprint
    assert first.payload["raw_payload"] == {"source": "kept"}


def test_duplicate_detection_is_source_scoped():
    rows = [
        raw(id=1, source_id="publisher_a", canonical_url="https://same.example/story"),
        raw(id=2, source_id="publisher_a", canonical_url="https://same.example/story/"),
        raw(id=3, source_id="publisher_b", canonical_url="https://same.example/story"),
    ]
    repository = MemoryRepository(rows)
    results = InspectionEngine(repository).run()
    assert [result.status for result in results] == ["inspected", "duplicate", "inspected"]


def test_duplicate_detection_covers_separate_batches():
    repository = MemoryRepository(
        [
            raw(id=1, canonical_url="https://same.example/story"),
            raw(id=2, canonical_url="https://same.example/story/"),
        ]
    )
    engine = InspectionEngine(repository)
    assert engine.run(limit=1)[0].status == "inspected"
    assert engine.run(limit=1)[0].status == "duplicate"


def test_invalid_record_does_not_drop_other_records():
    repository = MemoryRepository([raw(id=1, title="  "), raw(id=2, title="Valid")])
    results = InspectionEngine(repository).run()
    assert [result.status for result in results] == ["invalid", "inspected"]
    assert repository.outcomes[1].error


def test_reprocessing_uses_saved_rows_and_is_idempotent():
    repository = MemoryRepository([raw()])
    engine = InspectionEngine(repository)
    first = engine.run()
    second = engine.run(reprocess=True)
    assert first == second
    assert len(repository.outcomes) == 1


def test_same_url_different_publishers_get_different_fingerprints():
    first = normalize_record(raw(source_id="publisher_a"))
    second = normalize_record(raw(source_id="publisher_b"))
    assert first.fingerprint != second.fingerprint


def test_transient_persistence_failure_is_retried():
    repository = MemoryRepository([raw()])
    repository.fail_once = True
    results = InspectionEngine(repository, max_retries=1).run()
    assert results[0].status == "inspected"
    assert repository.outcomes[1] == results[0]


def test_timezone_naive_published_at_is_invalid():
    with pytest.raises(ValueError, match="published_at"):
        normalize_record(raw(published_at=datetime(2026, 1, 1)))
