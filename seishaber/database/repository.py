"""Transactional raw record persistence and reproducible JSONL export."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import Engine, and_, delete, func, insert, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError

from seishaber.inspection.engine import InspectionTransientError
from .models import InspectedArticleModel, RawRecordModel, SourceRunModel, SourceSettingModel, CollectionJobModel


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
            .where(RawRecordModel.source_id == "cloudflare_blog" if source_id == "cloudflare"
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

    def source_settings(self):
        with self.engine.connect() as connection:
            return {row.source_id: bool(row.enabled) for row in
                    connection.execute(select(SourceSettingModel.source_id, SourceSettingModel.enabled))}

    def set_source_enabled(self, source_id, enabled):
        with self.engine.begin() as connection:
            result = connection.execute(update(SourceSettingModel)
                .where(SourceSettingModel.source_id == source_id)
                .values(enabled=enabled, updated_at=func.current_timestamp()))
            return result.rowcount == 1

    def set_saved(self, article_id, saved):
        with self.engine.begin() as connection:
            result = connection.execute(update(RawRecordModel)
                .where(RawRecordModel.id == article_id).values(saved=saved))
            return result.rowcount == 1

    def query_articles(self, *, page=1, page_size=20, search=None, source=None, source_ids=None,
                       editorial_status=None, category=None, tag=None,
                       published_from=None, published_to=None, saved=None,
                       sort_by="published_at", sort_order="desc"):
        conditions = []
        if source:
            conditions.append(RawRecordModel.source_id == source)
        if source_ids is not None:
            conditions.append(RawRecordModel.source_id.in_(source_ids))
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            conditions.append(or_(RawRecordModel.title.ilike(pattern, escape="\\"),
                                  RawRecordModel.raw_payload["description"].as_string().ilike(pattern, escape="\\")))
        if published_from:
            conditions.append(RawRecordModel.published_at >= published_from)
        if published_to:
            conditions.append(RawRecordModel.published_at <= published_to)
        if saved is not None:
            conditions.append(RawRecordModel.saved == saved)
        if editorial_status:
            conditions.append(RawRecordModel.editorial_status == editorial_status)
        if category:
            conditions.append(RawRecordModel.editorial_category == category)
        if tag:
            conditions.append(func.json_contains(RawRecordModel.editorial_tags, json.dumps(tag, ensure_ascii=False)) == 1)
        where = and_(*conditions) if conditions else True
        field = RawRecordModel.published_at if sort_by == "published_at" else RawRecordModel.collected_at
        order = field.asc() if sort_order == "asc" else field.desc()
        query = (select(RawRecordModel.id, RawRecordModel.source_id, RawRecordModel.title,
                        RawRecordModel.canonical_url, RawRecordModel.published_at,
                        RawRecordModel.collected_at, RawRecordModel.raw_payload,
                        RawRecordModel.saved, RawRecordModel.editorial_status,
                        RawRecordModel.editorial_category, RawRecordModel.editorial_tags)
                 .where(where).order_by(order, RawRecordModel.id.desc())
                 .offset((page - 1) * page_size).limit(page_size))
        with self.engine.connect() as connection:
            total = connection.execute(select(func.count()).select_from(RawRecordModel).where(where)).scalar_one()
            items = [self._serialize_article(dict(row)) for row in connection.execute(query).mappings()]
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    def recover_interrupted_jobs(self):
        with self.engine.begin() as connection:
            result = connection.execute(update(CollectionJobModel)
                .where(CollectionJobModel.status.in_(("queued", "running")))
                .values(status="failed", results=[{"error": "API process stopped before completion"}],
                        finished_at=func.current_timestamp()))
            return result.rowcount

    def create_job(self, requested_source):
        with self.engine.begin() as connection:
            result = connection.execute(insert(CollectionJobModel).values(
                requested_source=requested_source, status="queued"))
            return int(result.inserted_primary_key[0])

    def update_job(self, job_id, status, results=None):
        with self.engine.begin() as connection:
            connection.execute(update(CollectionJobModel).where(CollectionJobModel.id == job_id)
                .values(status=status, results=results,
                        finished_at=func.current_timestamp() if status in {"succeeded", "failed", "partial"} else None))

    @staticmethod
    def _serialize_job(row):
        record = dict(row)
        for key in ("created_at", "finished_at"):
            if record.get(key):
                record[key] = record[key].replace(tzinfo=timezone.utc).isoformat()
        return record

    def get_job(self, job_id):
        with self.engine.connect() as connection:
            row = connection.execute(select(CollectionJobModel.__table__)
                                     .where(CollectionJobModel.id == job_id)).mappings().one_or_none()
            return self._serialize_job(row) if row else None

    def list_jobs(self, limit=50):
        with self.engine.connect() as connection:
            rows = connection.execute(select(CollectionJobModel.__table__)
                .order_by(CollectionJobModel.id.desc()).limit(limit)).mappings()
            return [self._serialize_job(row) for row in rows]

    def list_source_runs(self, limit=50):
        with self.engine.connect() as connection:
            rows = connection.execute(select(SourceRunModel.__table__)
                .order_by(SourceRunModel.id.desc()).limit(limit)).mappings()
            runs = []
            for row in rows:
                record = dict(row)
                for key in ("started_at", "finished_at"):
                    if record.get(key):
                        record[key] = record[key].replace(tzinfo=timezone.utc).isoformat()
                runs.append(record)
            return runs

    def list_articles(self, *, source_id=None, source_ids=None, limit=20):
        statement = select(RawRecordModel.id, RawRecordModel.source_id, RawRecordModel.title,
                           RawRecordModel.canonical_url, RawRecordModel.published_at,
                           RawRecordModel.collected_at, RawRecordModel.raw_payload,
                           RawRecordModel.collection_status, RawRecordModel.saved,
                           RawRecordModel.editorial_status, RawRecordModel.editorial_category,
                           RawRecordModel.editorial_tags).order_by(RawRecordModel.id.desc()).limit(limit)
        if source_ids is not None:
            statement = statement.where(RawRecordModel.source_id.in_(source_ids))
        if source_id:
            statement = statement.where(RawRecordModel.source_id == "cloudflare_blog" if source_id == "cloudflare"
                                        else RawRecordModel.source_id == source_id)
        with self.engine.connect() as connection:
            return [self._serialize_article(dict(row)) for row in connection.execute(statement).mappings()]

    def get_article(self, article_id, *, editorial_status=None, source_ids=None):
        statement = select(RawRecordModel.__table__).where(RawRecordModel.id == article_id)
        if editorial_status is not None:
            statement = statement.where(RawRecordModel.editorial_status == editorial_status)
        if source_ids is not None:
            statement = statement.where(RawRecordModel.source_id.in_(source_ids))
        with self.engine.connect() as connection:
            row = connection.execute(statement).mappings().one_or_none()
            if row is None:
                return None
            return self._serialize_article({key: value for key, value in dict(row).items()
                                            if key not in {"source_item_identity", "canonical_identity"}})

    @staticmethod
    def _serialize_article(record):
        for key, value in list(record.items()):
            if isinstance(value, datetime):
                record[key] = value.replace(tzinfo=timezone.utc).isoformat()
        metadata = record.pop("raw_payload", None) or {}
        if isinstance(metadata, dict):
            record.setdefault("source_name", metadata.get("source_name", record.get("source_id")))
            for key in ("author", "category", "tags", "language"):
                record.setdefault(key, metadata.get(key))
        if "inspection_status" in record:
            record["processing_status"] = record["inspection_status"]
        elif "collection_status" in record:
            record["processing_status"] = record["collection_status"]
        record.setdefault("description", None)
        record["original_url"] = record.get("canonical_url")
        return record

    def status(self):
        with self.engine.connect() as connection:
            return {"database": connection.exec_driver_sql("SELECT DATABASE()").scalar_one(),
                    "articles": connection.execute(select(func.count()).select_from(RawRecordModel)).scalar_one()}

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
