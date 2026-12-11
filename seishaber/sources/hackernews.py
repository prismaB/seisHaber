"""Collector for Hacker News stories through its documented Firebase API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Any, cast

from seishaber.contracts import CollectedArticle, Collector, CollectorResult
from seishaber.http import HttpClient, HttpClientError


API_BASE_URL = "https://hacker-news.firebaseio.com/v0"
_SUPPORTED_FEEDS = frozenset(
    {"topstories", "newstories", "beststories", "askstories", "showstories"}
)


@dataclass(frozen=True, slots=True)
class HackerNewsConfig:
    """Configuration for one bounded Hacker News feed pass."""

    base_url: str = API_BASE_URL
    feed: str = "topstories"
    limit: int = 30
    timeout_seconds: float = 10.0
    max_retries: int = 2

    def __post_init__(self) -> None:
        if self.feed not in _SUPPORTED_FEEDS:
            raise ValueError(f"unsupported Hacker News feed: {self.feed!r}")
        if type(self.limit) is not int or not 1 <= self.limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        if not self.base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must be an absolute HTTP(S) URL")


class HackerNewsAPIError(RuntimeError):
    """Raised when the Hacker News API response cannot be consumed."""


class HackerNewsCollector(Collector):
    """Fetch a bounded page of story IDs and their item records."""

    source_id = "hackernews"

    def __init__(
        self,
        config: HackerNewsConfig | None = None,
        *,
        http: HttpClient | None = None,
    ) -> None:
        self.config = config or HackerNewsConfig()
        self.http = http or HttpClient(
            timeout=self.config.timeout_seconds,
            max_retries=self.config.max_retries,
        )

    def collect(
        self, since: datetime | None = None, cursor: str | None = None
    ) -> CollectorResult:
        offset = _parse_cursor(cursor)
        since_utc = _utc(since) if since is not None else None
        base = self.config.base_url.rstrip("/")
        feed_url = f"{base}/{self.config.feed}.json"
        story_ids = _decode_json(self.http, feed_url)
        if not isinstance(story_ids, list) or any(
            type(story_id) is not int or story_id < 0 for story_id in story_ids
        ):
            raise HackerNewsAPIError("story feed must be a list of non-negative integer IDs")

        page = story_ids[offset : offset + self.config.limit]
        articles: list[CollectedArticle] = []
        collected_at = datetime.now(timezone.utc)
        for story_id in dict.fromkeys(page):
            item = _decode_json(self.http, f"{base}/item/{story_id}.json")
            if item is None:
                continue
            if not isinstance(item, dict):
                articles.append(cast(CollectedArticle, _invalid_api_item(item, story_id, collected_at)))
                continue
            if item.get("deleted") is True or item.get("dead") is True:
                continue
            item_type = item.get("type")
            if isinstance(item_type, str) and item_type in {
                "job", "comment", "poll", "pollopt"
            }:
                continue
            try:
                if item_type != "story":
                    raise HackerNewsAPIError(
                        f"story item {story_id} has a missing or unknown type"
                    )
                if item.get("id") != story_id:
                    raise HackerNewsAPIError(
                        f"story item id does not match feed id {story_id}"
                    )
                article = _article_from_item(item, collected_at)
            except (HackerNewsAPIError, ValueError, OverflowError) as exc:
                # The shared validator reports this item while retaining
                # valid stories from the same feed pass.
                articles.append(
                    cast(
                        CollectedArticle,
                        _invalid_article(item, story_id, collected_at, str(exc)),
                    )
                )
                continue
            if since_utc is None or article.published_at is None or article.published_at >= since_utc:
                articles.append(article)

        next_offset = offset + len(page)
        next_cursor = str(next_offset) if next_offset < len(story_ids) else None
        return CollectorResult(tuple(articles), next_cursor)


def _decode_json(http: HttpClient, url: str) -> Any:
    try:
        response = http.get(url, headers={"Accept": "application/json"})
    except HttpClientError as exc:
        raise HackerNewsAPIError(f"Hacker News request failed: {exc}") from exc
    try:
        return json.loads(response.content)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HackerNewsAPIError("Hacker News API returned invalid JSON") from exc


def _article_from_item(item: dict[str, Any], collected_at: datetime) -> CollectedArticle:
    story_id = item.get("id")
    title = item.get("title")
    if type(story_id) is not int or story_id < 0:
        raise HackerNewsAPIError("story item is missing a valid integer id")
    if not isinstance(title, str) or not title.strip():
        raise HackerNewsAPIError(f"story item {story_id} is missing a title")

    timestamp = item.get("time")
    published_at = None
    if timestamp is not None:
        if type(timestamp) is not int or timestamp < 0:
            raise HackerNewsAPIError(f"story item {story_id} has an invalid time")
        published_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)

    url = item.get("url")
    if url is not None and (not isinstance(url, str) or not url.strip()):
        url = None
    metadata = {
        key: item[key]
        for key in ("score", "descendants")
        if type(item.get(key)) is int and item[key] >= 0
    }
    return CollectedArticle(
        source_id=HackerNewsCollector.source_id,
        source_item_id=str(story_id),
        canonical_url=url,
        title=title.strip(),
        published_at=published_at,
        collected_at=collected_at,
        raw_payload=metadata or None,
    )


def _invalid_article(
    item: dict[str, Any],
    requested_id: int,
    collected_at: datetime,
    reason: str,
) -> dict[str, object]:
    """Build an untrusted mapping so collect_validated can quarantine this item."""
    item_id = item.get("id")
    timestamp = item.get("time")
    published_at: object = None
    if type(timestamp) is int and timestamp >= 0:
        try:
            published_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            published_at = timestamp
    elif timestamp is not None:
        published_at = timestamp
    mismatch = {"api_id": item_id} if item_id != requested_id else {}
    metadata = {key: item[key] for key in ("score", "descendants") if key in item}
    return {
        "schema_version": 1,
        "source_id": HackerNewsCollector.source_id,
        "source_item_id": str(requested_id),
        "canonical_url": item.get("url"),
        "title": item.get("title"),
        "published_at": published_at,
        "collected_at": collected_at,
        "raw_payload": metadata or None,
        "api_error": reason,
        **mismatch,
    }


def _invalid_api_item(
    item: object, requested_id: int, collected_at: datetime
) -> dict[str, object]:
    """Represent a malformed item response for the common validator."""
    return {
        "schema_version": 1,
        "source_id": HackerNewsCollector.source_id,
        "source_item_id": str(requested_id),
        "canonical_url": None,
        "title": None,
        "published_at": None,
        "collected_at": collected_at,
        "raw_payload": None,
    }


def _parse_cursor(cursor: str | None) -> int:
    if cursor is None:
        return 0
    try:
        offset = int(cursor)
    except (TypeError, ValueError) as exc:
        raise ValueError("cursor must be a non-negative feed offset") from exc
    if offset < 0 or str(offset) != cursor:
        raise ValueError("cursor must be a non-negative feed offset")
    return offset


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("since must include a timezone")
    return value.astimezone(timezone.utc)
