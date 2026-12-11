"""Database models for source-attributed raw records and collection runs."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    Computed,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.mysql import JSON, VARCHAR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for persistence models."""


class SourceRunModel(Base):
    """One source collection pass and its outcome."""

    __tablename__ = "source_runs"
    __table_args__ = (Index("ix_source_runs_source_started", "source_id", "started_at", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    collected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    invalid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class RawRecordModel(Base):
    """Versioned collection record; first retained payload is preserved."""

    __tablename__ = "raw_records"
    __table_args__ = (
        UniqueConstraint("source_id", "source_item_identity", name="uq_raw_source_item"),
        UniqueConstraint("source_id", "canonical_identity", name="uq_raw_source_url"),
        Index("ix_raw_records_source_collected", "source_id", "collected_at", "id"),
        Index("ix_raw_records_inspection", "inspection_status", "id"),
        Index("ix_raw_records_saved", "saved", "id"),
        Index("ix_raw_records_editorial", "editorial_status", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_item_id: Mapped[str | None] = mapped_column(
        String(512).with_variant(VARCHAR(512, collation="utf8mb4_bin"), "mysql"), nullable=True
    )
    canonical_url: Mapped[str | None] = mapped_column(
        String(600).with_variant(VARCHAR(600, collation="utf8mb4_bin"), "mysql"), nullable=True
    )
    source_item_identity: Mapped[str | None] = mapped_column(
        String(512).with_variant(VARCHAR(512, collation="utf8mb4_bin"), "mysql"),
        Computed("CASE WHEN source_item_id IS NOT NULL THEN source_item_id ELSE NULL END", persisted=True),
    )
    canonical_identity: Mapped[str | None] = mapped_column(
        String(600).with_variant(VARCHAR(600, collation="utf8mb4_bin"), "mysql"),
        Computed("CASE WHEN source_item_id IS NULL THEN canonical_url ELSE NULL END", persisted=True),
    )
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    collection_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="collected", server_default=text("'collected'")
    )
    collection_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    inspection_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", server_default=text("'pending'")
    )
    inspection_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    collection_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    saved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("0"))
    editorial_status: Mapped[str] = mapped_column(String(16), nullable=False, default="NEW", server_default="NEW")
    editorial_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    editorial_tags: Mapped[list | None] = mapped_column(JSON, nullable=True)


class InspectedArticleModel(Base):
    """Versioned normalized output linked to its immutable raw source record."""

    __tablename__ = "inspected_articles"
    __table_args__ = (
        UniqueConstraint("raw_record_id", "inspection_schema_version", name="uq_inspected_raw_version"),
        Index("ix_inspected_source_created", "source_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    raw_record_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=False
    )
    inspection_schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(String(600), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

class SummaryModel(Base):
    """Latest summary for a retained raw article."""

    __tablename__ = "summaries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), unique=True, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_version: Mapped[str] = mapped_column(String(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(16), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())


class SummaryFailureModel(Base):
    """Failed processing attempts, separate from original articles."""

    __tablename__ = "summary_failures"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=False)
    error: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())


class SourceSettingModel(Base):
    """Persistent enabled state shared by the CLI and API."""

    __tablename__ = "source_settings"
    source_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("0"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())


class CollectionJobModel(Base):
    """One API-triggered collection request."""

    __tablename__ = "collection_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    requested_source: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    results: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class EditorNoteModel(Base):
    __tablename__ = "editor_notes"
    __table_args__ = (Index("ix_editor_notes_article", "article_id", "id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=False)
    owner_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), nullable=False)


class ArticleGroupModel(Base):
    __tablename__ = "article_groups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    pair_key: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    primary_article_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.current_timestamp(), nullable=False)


class GroupArticleModel(Base):
    __tablename__ = "group_articles"
    __table_args__ = (Index("ix_group_articles_article", "article_id", "group_id"),)
    group_id: Mapped[int] = mapped_column(Integer, ForeignKey("article_groups.id", ondelete="CASCADE"), primary_key=True)
    article_id: Mapped[int] = mapped_column(Integer, ForeignKey("raw_records.id", ondelete="RESTRICT"), primary_key=True)
