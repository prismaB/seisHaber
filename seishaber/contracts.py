"""Versioned collection records and the source collector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import ClassVar, Iterable, Mapping
from urllib.parse import urlsplit


class ArticleValidationError(ValueError):
    """Raised when an untrusted article record violates schema version 1."""


@dataclass(frozen=True, slots=True)
class CollectedArticle:
    """One source item in collection schema v1."""

    source_id: str
    source_item_id: str | None
    canonical_url: str | None
    title: str
    published_at: datetime | None
    collected_at: datetime
    raw_payload: Mapping[str, object] | None = None
    schema_version: int = 1

    SCHEMA_VERSION: ClassVar[int] = 1

    def __post_init__(self) -> None:
        for name in ("source_id", "title"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ArticleValidationError(f"{name} must be a non-empty string")
        if self.source_id != self.source_id.strip() or self.source_id.lower() != self.source_id:
            raise ArticleValidationError("source_id must be lowercase and have no surrounding whitespace")
        if self.source_item_id is not None and (
            not isinstance(self.source_item_id, str) or not self.source_item_id.strip()
        ):
            raise ArticleValidationError("source_item_id must be a non-empty string or None")
        if self.canonical_url is not None:
            if not isinstance(self.canonical_url, str) or not self.canonical_url.strip():
                raise ArticleValidationError("canonical_url must be a non-empty string or None")
            parsed = urlsplit(self.canonical_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ArticleValidationError("canonical_url must be an absolute HTTP(S) URL")
        if self.published_at is not None:
            object.__setattr__(self, "published_at", _as_utc(self.published_at, "published_at"))
        object.__setattr__(self, "collected_at", _as_utc(self.collected_at, "collected_at"))
        if self.raw_payload is not None and not isinstance(self.raw_payload, Mapping):
            raise ArticleValidationError("raw_payload must be a mapping or None")
        if type(self.schema_version) is not int or self.schema_version != self.SCHEMA_VERSION:
            raise ArticleValidationError(f"unsupported schema_version: {self.schema_version!r}")

    @classmethod
    def from_mapping(cls, record: Mapping[str, object]) -> CollectedArticle:
        """Parse and validate an untrusted mapping; reject unknown fields."""
        if not isinstance(record, Mapping):
            raise ArticleValidationError("record must be a mapping")
        allowed = {
            "schema_version", "source_id", "source_item_id", "canonical_url",
            "title", "published_at", "collected_at", "raw_payload",
        }
        if any(not isinstance(key, str) for key in record):
            raise ArticleValidationError("article field names must be strings")
        unknown = set(record) - allowed
        if unknown:
            raise ArticleValidationError(f"unknown article fields: {', '.join(sorted(unknown))}")
        if "schema_version" not in record:
            raise ArticleValidationError("schema_version is required")
        version = record["schema_version"]
        if type(version) is not int or version != cls.SCHEMA_VERSION:
            raise ArticleValidationError(f"unsupported schema_version: {version!r}")
        values = dict(record)
        for name in ("published_at", "collected_at"):
            value = values.get(name)
            if isinstance(value, str):
                try:
                    values[name] = parse_datetime(value)
                except ValueError as exc:
                    raise ArticleValidationError(f"{name} must be a timezone-aware ISO 8601 timestamp") from exc
        try:
            return cls(**values)  # type: ignore[arg-type]
        except TypeError as exc:
            raise ArticleValidationError(f"invalid article fields: {exc}") from exc


@dataclass(frozen=True, slots=True)
class CollectorResult:
    """Result of one bounded pass, including a source-owned continuation cursor."""

    articles: tuple[CollectedArticle, ...]
    next_cursor: str | None = None


def validate_articles(
    records: Iterable[object],
) -> tuple[list[CollectedArticle], list[tuple[object, str]]]:
    """Validate records independently so one malformed item does not drop others."""
    valid: list[CollectedArticle] = []
    invalid: list[tuple[object, str]] = []
    for record in records:
        try:
            if isinstance(record, CollectedArticle):
                valid.append(record)
            elif isinstance(record, Mapping):
                valid.append(CollectedArticle.from_mapping(record))
            else:
                raise ArticleValidationError("record must be a CollectedArticle or mapping")
        except (ArticleValidationError, TypeError, ValueError) as exc:
            invalid.append((record, str(exc)))
    return valid, invalid


def _as_utc(value: datetime, field: str) -> datetime:
    if not isinstance(value, datetime):
        raise ArticleValidationError(f"{field} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ArticleValidationError(f"{field} must include a timezone")
    return value.astimezone(timezone.utc)


def parse_datetime(value: str) -> datetime:
    """Parse an ISO 8601 timestamp and normalize it to UTC."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a timezone")
    return parsed.astimezone(timezone.utc)


class Collector(ABC):
    """Source adapter contract. Implementations perform one bounded pass."""

    source_id: ClassVar[str]

    @abstractmethod
    def collect(self, since: datetime | None, cursor: str | None) -> CollectorResult:
        """Return collected records and an optional cursor for the next pass."""

    def collect_validated(
        self, since: datetime | None = None, cursor: str | None = None
    ) -> tuple[CollectorResult, list[tuple[object, str]]]:
        """Validate a pass, preserving valid records and reporting invalid ones."""
        result = self.collect(since, cursor)
        valid, invalid = validate_articles(result.articles)
        source_id = self.source_id
        matching: list[CollectedArticle] = []
        for article in valid:
            if article.source_id != source_id:
                invalid.append((article, f"source_id must match collector source_id {source_id!r}"))
            else:
                matching.append(article)
        return CollectorResult(tuple(matching), result.next_cursor), invalid
