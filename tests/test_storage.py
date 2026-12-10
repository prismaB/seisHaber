"""Storage validation, SQLite behavior tests and opt-in MySQL integration tests."""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError

from seis_haber.inspection import InspectionEngine
from seis_haber.storage.database import make_engine
from seis_haber.storage.models import Base, RawRecordModel
from seis_haber.storage.repository import RawRecord, RawRecordRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]

def record(**updates) -> RawRecord:
    values = {
        "source_id": "example",
        "source_item_id": "item-1",
        "canonical_url": "https://example.com/item-1",
        "title": "Example story",
        "published_at": datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
        "collected_at": datetime(2026, 1, 1, 13, tzinfo=timezone.utc),
        "raw_payload": {"id": 1},
    }
    values.update(updates)
    return RawRecord(**values)


@pytest.fixture
def repository():
    engine = create_engine("sqlite:///:memory:")
    @event.listens_for(engine, "connect")
    def disable_legacy_transaction_control(connection, _record):
        connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def emit_begin(connection):
        connection.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    yield RawRecordRepository(engine)
    engine.dispose()


def test_requires_mysql_url() -> None:
    with pytest.raises(ValueError, match="required"):
        make_engine("")
    with pytest.raises(ValueError, match="Only MySQL"):
        make_engine("sqlite:///not-supported.db")


def test_record_validation_and_article_contract_adapter() -> None:
    valid = record()
    row = valid.validated()
    assert row["source_id"] == "example"
    assert row["published_at"].tzinfo is None
    assert row["raw_payload"] == {"id": 1}

    class Article:
        source_id = "example"
        source_item_id = None
        canonical_url = "https://example.com/no-id"
        title = "No stable ID"
        published_at = None
        collected_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        raw_payload = None
        schema_version = 1

    assert RawRecord.from_article(Article()).source_item_id is None

    for invalid in (
        record(source_id=" "),
        record(source_id="Example"),
        record(source_item_id="x" * 513),
        record(canonical_url="javascript:alert(1)"),
        record(title=" "),
        record(collected_at=datetime(2026, 1, 1)),
        record(raw_payload={"bad": object()}),
        record(schema_version=2),
    ):
        with pytest.raises(ValueError):
            invalid.validated()


def test_mysql_identity_priority_duplicates_and_first_payload(repository) -> None:
    first = record(raw_payload={"version": 1})
    repeated_item = record(canonical_url="https://example.com/changed", raw_payload={"version": 2})
    fallback = record(source_item_id=None, canonical_url="https://example.com/no-id")
    fallback_duplicate = record(source_item_id=None, canonical_url="https://example.com/no-id", title="Changed")
    no_identity = record(source_item_id=None, canonical_url=None)

    assert repository.store_many([first, repeated_item, fallback, fallback_duplicate, no_identity, no_identity]) == 4
    rows = list(repository.iter_source("example"))
    assert len(rows) == 4
    assert rows[0]["canonical_url"] == "https://example.com/item-1"
    assert rows[0]["raw_payload"] == {"version": 1}
    with repository.engine.connect() as connection:
        count = connection.scalar(
            text("SELECT collection_count FROM raw_records WHERE source_item_id='item-1'")
        )
    assert count == 2


def test_identity_is_scoped_to_source(repository) -> None:
    assert repository.store_many([record(), record(source_id="other")]) == 2


def test_source_item_identity_is_case_sensitive(repository) -> None:
    assert repository.store_many([record(source_item_id="story-a"), record(source_item_id="Story-A")]) == 2


def test_store_many_rolls_back_batch_on_database_failure(repository) -> None:
    engine = repository.engine
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TRIGGER reject_bad_title BEFORE INSERT ON raw_records "
            "WHEN NEW.title = 'trigger failure' BEGIN SELECT RAISE(ABORT, 'rejected'); END"
        ))

    with pytest.raises(Exception, match="rejected"):
        repository.store_many([record(source_item_id="first"), record(source_item_id="second", title="trigger failure")])
    assert list(repository.iter_source("example")) == []


def test_source_run_records_empty_success_and_failure(repository) -> None:
    empty_run = repository.start_run("example")
    repository.finish_run(empty_run, status="succeeded")
    failed_run = repository.start_run("example")
    repository.finish_run(failed_run, status="failed", error="connection failed")

    with repository.engine.connect() as connection:
        outcomes = connection.execute(
            text("SELECT status, collected_count, error FROM source_runs ORDER BY id")
        ).all()
    assert outcomes == [("succeeded", 0, None), ("failed", 0, "connection failed")]


def test_source_run_cannot_be_finished_twice(repository) -> None:
    run_id = repository.start_run("example")
    repository.finish_run(run_id, status="succeeded")
    with pytest.raises(ValueError, match="already finished"):
        repository.finish_run(run_id, status="failed")


def test_jsonl_export_is_reproducible_from_database(repository, tmp_path: Path) -> None:
    repository.store_many([record(source_item_id="b"), record(source_item_id="a", title="A")])
    export = tmp_path / "example.jsonl"
    assert repository.export_jsonl("example", export) == 2
    content = export.read_text(encoding="utf-8")
    rows = [json.loads(line) for line in content.splitlines()]
    assert rows[0]["source_id"] == "example"
    assert rows[0]["schema_version"] == 1
    assert rows[0]["collected_at"] == "2026-01-01T13:00:00+00:00"
    assert repository.export_jsonl("example", export) == 2
    assert export.read_text(encoding="utf-8") == content


def test_inspection_reads_persisted_rows_and_can_reprocess(repository) -> None:
    repository.store_many([record(title="A <b>useful</b> story")])
    engine = InspectionEngine(repository)

    first = engine.run()
    assert [result.status for result in first] == ["inspected"]
    assert engine.run() == []
    assert engine.run(reprocess=True) == first

    with repository.engine.connect() as connection:
        assert connection.execute(text("SELECT title FROM inspected_articles")).all() == [
            ("A useful story",)
        ]
    assert next(repository.iter_source("example"))["title"] == "A <b>useful</b> story"


def test_migration_generates_mysql_ddl() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        check=True,
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
    )
    assert "CREATE TABLE raw_records" in result.stdout
    assert "CREATE TABLE inspected_articles" in result.stdout
    assert "uq_raw_source_item" in result.stdout
    assert "utf8mb4_bin" in result.stdout
    assert "CREATE TABLE source_runs" in result.stdout


MYSQL_URL = os.environ.get("MYSQL_TEST_URL")


@pytest.mark.skipif(not MYSQL_URL, reason="MYSQL_TEST_URL is not configured")
def test_mysql_migration_duplicates_transactions_and_export(tmp_path: Path) -> None:
    engine = make_engine(MYSQL_URL)
    try:
        env = dict(os.environ, DATABASE_URL=MYSQL_URL)
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, env=env, cwd=PROJECT_ROOT)
        assert {"raw_records", "source_runs", "inspected_articles"}.issubset(inspect(engine).get_table_names())

        repository = RawRecordRepository(engine)
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM raw_records"))
            connection.execute(text("DELETE FROM source_runs"))
        assert repository.store_many([record()]) == 1
        assert repository.store_many([record(raw_payload={"later": True})]) == 0
        assert next(repository.iter_source("example"))["raw_payload"] == {"id": 1}

        with engine.begin() as connection:
            raw = RawRecordModel.__table__
            with pytest.raises(IntegrityError) as duplicate:
                with connection.begin_nested():
                    connection.execute(raw.insert().values(record().validated()))
            assert duplicate.value.orig.args[0] == 1062
            connection.execute(raw.insert().values(record(source_id="other").validated()))

        export = tmp_path / "example.jsonl"
        assert repository.export_jsonl("example", export) == 1
        exported = json.loads(export.read_text(encoding="utf-8"))
        assert exported["source_item_id"] == "item-1"
        assert exported["source_id"] == "example"
        assert next(repository.iter_source("other"))["source_item_id"] == "item-1"
    finally:
        engine.dispose()
