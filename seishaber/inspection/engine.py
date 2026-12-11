"""Deterministic, source-scoped normalization for stored collection records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Protocol, Any
from urllib.parse import urlsplit, urlunsplit

from seishaber.parsing import clean_text


INSPECTION_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class InspectionResult:
    raw_record_id: int
    status: str
    source_id: str
    title: str | None = None
    canonical_url: str | None = None
    fingerprint: str | None = None
    payload: Mapping[str, Any] | None = None
    error: str | None = None


class InspectionTransientError(RuntimeError):
    """Retryable failure raised by an inspection repository."""


class InspectionRepository(Protocol):
    def pending_records(self, limit: int) -> Iterable[Mapping[str, Any]]: ...
    def records(self, limit: int) -> Iterable[Mapping[str, Any]]: ...
    def has_fingerprint(self, source_id: str, fingerprint: str, exclude_raw_id: int) -> bool: ...
    def persist_inspection(self, result: InspectionResult) -> None: ...


class InspectionEngine:
    """Read pending rows from a repository and persist per-row outcomes."""

    def __init__(self, repository: InspectionRepository, *, max_retries: int = 2) -> None:
        if type(max_retries) is not int or max_retries < 0 or max_retries > 10:
            raise ValueError("max_retries must be between 0 and 10")
        self.repository = repository
        self.max_retries = max_retries

    def run(self, *, limit: int = 100, reprocess: bool = False) -> list[InspectionResult]:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        records = self.repository.pending_records(limit) if not reprocess else self.repository.records(limit)
        results: list[InspectionResult] = []
        fingerprints: set[tuple[str, str]] = set()
        for record in records:
            try:
                result = normalize_record(record)
                key = (result.source_id, result.fingerprint or "")
                already_seen = key in fingerprints
                if result.fingerprint and not already_seen:
                    already_seen = self.repository.has_fingerprint(
                        result.source_id, result.fingerprint, result.raw_record_id
                    )
                if result.fingerprint and already_seen:
                    result = InspectionResult(
                        raw_record_id=result.raw_record_id,
                        status="duplicate",
                        source_id=result.source_id,
                        title=result.title,
                        canonical_url=result.canonical_url,
                        fingerprint=result.fingerprint,
                        error="duplicate fingerprint in this inspection batch",
                    )
                elif result.fingerprint:
                    fingerprints.add(key)
            except (KeyError, TypeError, ValueError) as exc:
                raw_id = record.get("id")
                result = InspectionResult(
                    raw_record_id=raw_id if type(raw_id) is int and raw_id > 0 else 0,
                    status="invalid",
                    source_id=str(record.get("source_id", "unknown")),
                    error=str(exc),
                )
            for attempt in range(self.max_retries + 1):
                try:
                    self.repository.persist_inspection(result)
                    break
                except InspectionTransientError:
                    if attempt == self.max_retries:
                        raise
            results.append(result)
        return results


def normalize_record(record: Mapping[str, Any]) -> InspectionResult:
    """Validate v1 raw fields and produce a stable normalized representation."""
    raw_id = record.get("id")
    if type(raw_id) is not int or raw_id < 1:
        raise ValueError("raw record id must be a positive integer")
    source_id = record.get("source_id")
    if not isinstance(source_id, str) or not source_id or source_id.lower() != source_id:
        raise ValueError("source_id must be a non-empty lowercase string")
    version = record.get("schema_version")
    if type(version) is not int or version != 1:
        raise ValueError(f"unsupported source schema version: {version!r}")
    title = clean_text(record.get("title") if isinstance(record.get("title"), str) else None)
    if title is None:
        raise ValueError("title is empty after normalization")
    url = record.get("canonical_url")
    normalized_url = _normalize_url(url) if url is not None else None
    item_id = record.get("source_item_id")
    identity = normalized_url or (f"item:{item_id}" if item_id else f"raw:{raw_id}")
    fingerprint = hashlib.sha256(f"{source_id}\0{identity}".encode("utf-8")).hexdigest()
    payload = {
        "source_item_id": item_id,
        "published_at": _timestamp(record.get("published_at")),
        "raw_payload": record.get("raw_payload"),
        "fingerprint": fingerprint,
    }
    json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return InspectionResult(
        raw_record_id=raw_id,
        status="inspected",
        source_id=source_id,
        title=title,
        canonical_url=normalized_url,
        fingerprint=fingerprint,
        payload=payload,
    )


def _normalize_url(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("canonical_url must be a string or null")
    parts = urlsplit(value.strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("canonical_url must be an absolute HTTP(S) URL")
    host = parts.hostname.lower() if parts.hostname else ""
    if not host:
        raise ValueError("canonical_url has no host")
    port = parts.port
    netloc = host if port is None or (parts.scheme == "http" and port == 80) or (parts.scheme == "https" and port == 443) else f"{host}:{port}"
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, parts.query, ""))


def _timestamp(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("published_at must be a datetime or null")
    return value.astimezone(timezone.utc).isoformat()
