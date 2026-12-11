"""Transactional raw record persistence and reproducible JSONL export."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import Engine, delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError, OperationalError

from seishaber.inspection.engine import InspectionTransientError
from .models import InspectedArticleModel, RawRecordModel, SourceRunModel, SummaryModel, SummaryFailureModel


@dataclass(frozen=True, slots=True)
class RawRecord:
    """One versioned source record ready for persistence."""

    source_id: str
    source_item_id: str | None
    canonical_url: str | None
    title: str
    published_at: datetime | None
    collected_at: datetime
    raw_payload: Mapping[str, Any] | None = None
    schema_version: int = 1

    @classmethod
    def from_article(cls, article: object) -> RawRecord:
        """Adapt a shared CollectedArticle without importing the core package."""
        try:
            return cls(
                source_id=article.source_id,
                source_item_id=article.source_item_id,
                canonical_url=article.canonical_url,
                title=article.title,
                published_at=article.published_at,
                collected_at=article.collected_at,
                raw_payload=article.raw_payload,
                schema_version=article.schema_version,
            )
        except AttributeError as exc:
            raise ValueError("article does not implement the collection contract") from exc

    def validated(self) -> dict[str, Any]:
        if not isinstance(self.source_id, str) or not self.source_id.strip() or self.source_id != self.source_id.strip():
            raise ValueError("source_id must be a non-empty string without surrounding whitespace")
        if self.source_id.lower() != self.source_id or len(self.source_id) > 128:
            raise ValueError("source_id must be lowercase and at most 128 characters")
        if self.source_item_id is not None:
            if not isinstance(self.source_item_id, str) or not self.source_item_id.strip():
                raise ValueError("source_item_id must be a non-empty string or None")
            if len(self.source_item_id) > 512:
                raise ValueError("source_item_id must be at most 512 characters")
        if self.canonical_url is not None:
            if not isinstance(self.canonical_url, str) or not self.canonical_url.strip():
                raise ValueError("canonical_url must be a non-empty string or None")
            parts = urlsplit(self.canonical_url)
            if parts.scheme not in {"http", "https"} or not parts.netloc or len(self.canonical_url) > 600:
                raise ValueError("canonical_url must be an HTTP(S) URL of at most 600 characters")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title must be a non-empty string")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("only schema_version 1 is supported")
        collected_at = _naive_utc(self.collected_at, "collected_at")
        published_at = _naive_utc(self.published_at, "published_at") if self.published_at is not None else None
        if self.raw_payload is not None:
            if not isinstance(self.raw_payload, Mapping):
                raise ValueError("raw_payload must be a mapping or None")
            try:
                payload = json.loads(json.dumps(dict(self.raw_payload), ensure_ascii=False, allow_nan=False))
            except (TypeError, ValueError) as exc:
                raise ValueError("raw_payload must contain only finite JSON-compatible values") from exc
        else:
            payload = None
        return {
            "source_id": self.source_id,
            "source_item_id": self.source_item_id,
            "canonical_url": self.canonical_url,
            "schema_version": self.schema_version,
            "title": self.title,
            "published_at": published_at,
            "collected_at": collected_at,
            "raw_payload": payload,
        }


class RawRecordRepository:
    """Persist raw records and source run outcomes using a SQLAlchemy engine."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def start_run(self, source_id: str) -> int:
        """Persist a running source pass; unfinished runs remain visible after interruption."""
        if not isinstance(source_id, str) or not source_id.strip() or source_id.lower() != source_id:
            raise ValueError("source_id must be a non-empty lowercase string")
        with self.engine.begin() as connection:
            result = connection.execute(
                SourceRunModel.__table__.insert().values(source_id=source_id, status="running")
            )
            return int(result.inserted_primary_key[0])

    def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        collected_count: int = 0,
        invalid_count: int = 0,
        error: str | None = None,
    ) -> None:
        """Record a completed, failed or partially successful source pass."""
        if status not in {"succeeded", "partial", "failed"}:
            raise ValueError("status must be succeeded, partial or failed")
        if collected_count < 0 or invalid_count < 0:
            raise ValueError("run counts cannot be negative")
        with self.engine.begin() as connection:
            result = connection.execute(
                update(SourceRunModel)
                .where(SourceRunModel.id == run_id, SourceRunModel.status == "running")
                .values(
                    status=status,
                    collected_count=collected_count,
                    invalid_count=invalid_count,
                    error=error,
                    finished_at=func.current_timestamp(),
                )
            )
            if result.rowcount != 1:
                raise ValueError(f"run {run_id} does not exist or is already finished")

    def recover_interrupted_runs(self) -> int:
        """Mark persisted running passes failed after a single scheduler restarts."""
        with self.engine.begin() as connection:
            result = connection.execute(
                update(SourceRunModel)
                .where(SourceRunModel.status == "running")
                .values(
                    status="failed",
                    error="interrupted by process shutdown",
                    finished_at=func.current_timestamp(),
                )
            )
            return max(result.rowcount, 0)

    def store_many(self, records: Iterable[RawRecord | object]) -> int:
        """Store a batch atomically, skipping duplicates and preserving first payloads.

        Invalid input is rejected before the transaction begins. Database errors
        roll back the whole batch. Returns the number of newly inserted records.
        """
        rows = [self._to_row(record) for record in records]
        if not rows:
            return 0
        inserted = 0
        with self.engine.begin() as connection:
            for row in rows:
                try:
                    with connection.begin_nested():
                        result = connection.execute(insert(RawRecordModel).values(row))
                    inserted += max(result.rowcount, 0)
                except IntegrityError:
                    condition = self._identity_condition(row)
                    if condition is not None:
                        updated = connection.execute(
                            update(RawRecordModel)
                            .where(condition)
                            .values(last_seen_at=func.current_timestamp(), collection_count=RawRecordModel.collection_count + 1)
                        )
                        if updated.rowcount != 1:
                            raise
                    else:
                        raise
        return inserted

    def iter_source(self, source_id: str) -> Iterator[dict[str, Any]]:
        """Yield schema-v1 records in insertion order for deterministic export."""
        statement = (
            select(
                RawRecordModel.schema_version,
                RawRecordModel.source_id,
                RawRecordModel.source_item_id,
                RawRecordModel.canonical_url,
                RawRecordModel.title,
                RawRecordModel.published_at,
                RawRecordModel.collected_at,
                RawRecordModel.raw_payload,
            )
            .where(RawRecordModel.source_id.like("cloudflare_%") if source_id == "cloudflare"
                   else RawRecordModel.source_id == source_id)
            .order_by(RawRecordModel.id)
        )
        with self.engine.connect() as connection:
            for row in connection.execute(statement).mappings():
                record = dict(row)
                for field in ("published_at", "collected_at"):
                    value = record[field]
                    record[field] = value.replace(tzinfo=timezone.utc).isoformat() if value else None
                yield record

    def pending_records(self, limit: int) -> Iterator[dict[str, Any]]:
        """Read pending raw rows in stable order for inspection."""
        return self._iter_inspection_records(limit, pending_only=True)

    def records(self, limit: int) -> Iterator[dict[str, Any]]:
        """Read raw rows for explicit reprocessing without contacting sources."""
        return self._iter_inspection_records(limit, pending_only=False)

    def _iter_inspection_records(self, limit: int, *, pending_only: bool) -> Iterator[dict[str, Any]]:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        statement = select(
            RawRecordModel.id,
            RawRecordModel.source_id,
            RawRecordModel.source_item_id,
            RawRecordModel.canonical_url,
            RawRecordModel.schema_version,
            RawRecordModel.title,
            RawRecordModel.published_at,
            RawRecordModel.collected_at,
            RawRecordModel.raw_payload,
        ).order_by(RawRecordModel.id).limit(limit)
        if pending_only:
            statement = statement.where(RawRecordModel.inspection_status == "pending")
        with self.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()
        for row in rows:
            record = dict(row)
            for field in ("published_at", "collected_at"):
                if record[field] is not None:
                    record[field] = record[field].replace(tzinfo=timezone.utc)
            yield record

    def persist_inspection(self, result: Any) -> None:
        """Persist a row outcome idempotently for the inspection schema version."""
        try:
            self._persist_inspection(result)
        except OperationalError as exc:
            raise InspectionTransientError("transient database error during inspection") from exc

    def _persist_inspection(self, result: Any) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                update(RawRecordModel)
                .where(RawRecordModel.id == result.raw_record_id)
                .values(inspection_status=result.status, inspection_error=result.error)
            )
            if result.status != "inspected":
                connection.execute(
                    delete(InspectedArticleModel).where(
                        InspectedArticleModel.raw_record_id == result.raw_record_id,
                        InspectedArticleModel.inspection_schema_version == 1,
                    )
                )
                return
            existing = connection.execute(
                select(InspectedArticleModel.id).where(
                    InspectedArticleModel.raw_record_id == result.raw_record_id,
                    InspectedArticleModel.inspection_schema_version == 1,
                )
            ).scalar_one_or_none()
            payload = dict(result.payload or {})
            values = {
                "source_id": result.source_id,
                "canonical_url": result.canonical_url,
                "title": result.title,
                "normalized_payload": payload,
            }
            if existing is None:
                connection.execute(
                    InspectedArticleModel.__table__.insert().values(
                        raw_record_id=result.raw_record_id,
                        inspection_schema_version=1,
                        **values,
                    )
                )
            else:
                connection.execute(
                    update(InspectedArticleModel)
                    .where(InspectedArticleModel.id == existing)
                    .values(**values)
                )

    def has_fingerprint(self, source_id: str, fingerprint: str, exclude_raw_id: int) -> bool:
        """Check previously inspected records within the same source only."""
        statement = select(InspectedArticleModel.id).where(
            InspectedArticleModel.source_id == source_id,
            InspectedArticleModel.raw_record_id != exclude_raw_id,
            InspectedArticleModel.normalized_payload["fingerprint"].as_string() == fingerprint,
        ).limit(1)
        with self.engine.connect() as connection:
            return connection.execute(statement).first() is not None

    def list_articles(self, *, source_id=None, limit=20):
        statement = select(RawRecordModel.id, RawRecordModel.source_id, RawRecordModel.title,
                           RawRecordModel.canonical_url, RawRecordModel.published_at,
                           RawRecordModel.collected_at).order_by(RawRecordModel.id.desc()).limit(limit)
        if source_id:
            statement = statement.where(RawRecordModel.source_id.like("cloudflare_%") if source_id == "cloudflare"
                                        else RawRecordModel.source_id == source_id)
        with self.engine.connect() as connection:
            return [self._serialize_article(dict(row)) for row in connection.execute(statement).mappings()]

    def get_article(self, article_id):
        with self.engine.connect() as connection:
            row = connection.execute(select(RawRecordModel.__table__).where(RawRecordModel.id == article_id)).mappings().one_or_none()
            if row is None:
                return None
            return self._serialize_article({key: value for key, value in dict(row).items()
                                            if key not in {"source_item_identity", "canonical_identity"}})

    @staticmethod
    def _serialize_article(record):
        for key, value in list(record.items()):
            if isinstance(value, datetime):
                record[key] = value.replace(tzinfo=timezone.utc).isoformat()
        return record

    def get_summary(self, article_id):
        with self.engine.connect() as connection:
            row = connection.execute(select(SummaryModel.__table__).where(SummaryModel.article_id == article_id)).mappings().one_or_none()
            if row is None:
                return None
            return {**row.payload, "provider_name": row.provider_name,
                    "provider_version": row.provider_version,
                    "processing_status": row.processing_status,
                    "generated_at": row.generated_at.replace(tzinfo=timezone.utc).isoformat()}

    def save_summary(self, article_id, payload, provider_name, provider_version):
        with self.engine.begin() as connection:
            existing = connection.execute(select(SummaryModel.id).where(SummaryModel.article_id == article_id)).scalar_one_or_none()
            values = dict(payload=payload, provider_name=provider_name, provider_version=provider_version,
                          processing_status="succeeded", generated_at=func.current_timestamp())
            if existing is None:
                connection.execute(insert(SummaryModel).values(article_id=article_id, **values))
            else:
                connection.execute(update(SummaryModel).where(SummaryModel.id == existing).values(**values))

    def record_summary_failure(self, article_id, error):
        with self.engine.begin() as connection:
            connection.execute(insert(SummaryFailureModel).values(article_id=article_id, error=error[:2000]))

    def pending_summary_ids(self, limit):
        statement = (select(RawRecordModel.id).outerjoin(SummaryModel, SummaryModel.article_id == RawRecordModel.id)
                     .where(SummaryModel.id.is_(None)).order_by(RawRecordModel.id).limit(limit))
        with self.engine.connect() as connection:
            return list(connection.scalars(statement))

    def status(self):
        with self.engine.connect() as connection:
            return {"database": connection.exec_driver_sql("SELECT DATABASE()").scalar_one(),
                    "articles": connection.execute(select(func.count()).select_from(RawRecordModel)).scalar_one(),
                    "summaries": connection.execute(select(func.count()).select_from(SummaryModel)).scalar_one()}

    def export_jsonl(self, source_id: str, destination: str | Path) -> int:
        """Export a source's stored schema-v1 records as stable UTF-8 JSONL."""
        count = 0
        with Path(destination).open("w", encoding="utf-8", newline="\n") as output:
            for record in self.iter_source(source_id):
                output.write(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
                output.write("\n")
                count += 1
        return count

    @staticmethod
    def _to_row(record: RawRecord | object) -> dict[str, Any]:
        if not isinstance(record, RawRecord):
            record = RawRecord.from_article(record)
        return record.validated()

    @staticmethod
    def _identity_condition(row: Mapping[str, Any]):
        if row["source_item_id"] is not None:
            return (RawRecordModel.source_id == row["source_id"]) & (
                RawRecordModel.source_item_id == row["source_item_id"]
            )
        if row["canonical_url"] is not None:
            return (RawRecordModel.source_id == row["source_id"]) & (
                RawRecordModel.source_item_id.is_(None)
            ) & (RawRecordModel.canonical_url == row["canonical_url"])
        return None


def _naive_utc(value: datetime, field: str) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be a timezone-aware datetime")
    return value.astimezone(timezone.utc).replace(tzinfo=None)
