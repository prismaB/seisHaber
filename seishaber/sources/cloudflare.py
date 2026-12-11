"""Cloudflare Blog, Changelog and Status RSS seishaber.sources."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from typing import cast

from seishaber import CollectedArticle, Collector, CollectorResult, HttpClient
from seishaber.parsing import clean_text, resolve_url

from .cloudflare_config import (
    DEFAULT_CLOUDFLARE_FEEDS,
    DEFAULT_USER_AGENT,
    MAX_FEED_ENTRIES,
    CloudflareFeedConfig,
)


class CloudflareFeedError(ValueError):
    """Raised when a Cloudflare feed is malformed or cannot be interpreted."""


class CloudflareRSSCollector(Collector):
    """Collect metadata from one Cloudflare RSS feed in an isolated pass."""

    def __init__(
        self,
        config: CloudflareFeedConfig,
        *,
        http_client: HttpClient | None = None,
        user_agent: str = DEFAULT_USER_AGENT,
        max_entries: int = MAX_FEED_ENTRIES,
    ) -> None:
        if not user_agent or not user_agent.strip():
            raise ValueError("user_agent must be a non-empty string")
        if type(max_entries) is not int or not 1 <= max_entries <= MAX_FEED_ENTRIES:
            raise ValueError(f"max_entries must be between 1 and {MAX_FEED_ENTRIES}")
        self.config = config
        self.source_id = config.source_id
        self.http_client = http_client or HttpClient()
        self.user_agent = user_agent
        self.max_entries = max_entries

    def collect(self, since: datetime | None, cursor: str | None) -> CollectorResult:
        """Fetch and parse one bounded RSS response; RSS feeds have no page cursor."""
        if since is not None:
            since = _utc(since)
        response = self.http_client.get(
            self.config.feed_url,
            headers={"User-Agent": self.user_agent, "Accept": "application/rss+xml, application/xml;q=0.9"},
        )
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise CloudflareFeedError(f"invalid XML from {self.config.source_id}") from exc

        entries = _entries(root)
        articles: list[CollectedArticle] = []
        for entry in entries[: self.max_entries]:
            title = clean_text(_child_text(entry, "title"))
            link = _link(entry)
            canonical_url = _safe_url(self.config.feed_url, link)
            guid = clean_text(_child_text(entry, "guid") or _child_text(entry, "id"))
            if canonical_url is None and guid is not None:
                canonical_url = _safe_url(self.config.feed_url, guid)
            source_item_id = guid if guid is not None and len(guid) <= 512 else None
            published_value = _published_value(entry)
            published_at = _parse_published_at(published_value)
            if since is not None and published_at is not None and published_at < since:
                continue
            collected_at = datetime.now(timezone.utc)
            if title is None or (published_value is not None and published_at is None):
                # The shared validator accepts mappings at runtime and records
                # malformed items individually while preserving valid items.
                articles.append(
                    cast(
                        CollectedArticle,
                        {
                            "schema_version": 1,
                            "source_id": self.source_id,
                            "source_item_id": source_item_id,
                            "canonical_url": canonical_url,
                            "title": title,
                            "published_at": published_value if published_at is None else published_at,
                            "collected_at": collected_at,
                            "raw_payload": None,
                        },
                    )
                )
                continue
            articles.append(
                CollectedArticle(
                    schema_version=1,
                    source_id=self.source_id,
                    source_item_id=source_item_id,
                    canonical_url=canonical_url,
                    title=title,
                    published_at=published_at,
                    collected_at=collected_at,
                    raw_payload=None,
                )
            )
        return CollectorResult(tuple(articles), next_cursor=None)


def default_cloudflare_collectors(
    *, http_client: HttpClient | None = None, user_agent: str = DEFAULT_USER_AGENT
) -> tuple[CloudflareRSSCollector, ...]:
    """Build one collector per feed so runner-level failures remain isolated."""
    return tuple(
        CloudflareRSSCollector(config, http_client=http_client, user_agent=user_agent)
        for config in DEFAULT_CLOUDFLARE_FEEDS
    )


def _entries(root: ET.Element) -> list[ET.Element]:
    root_name = _local_name(root.tag)
    if root_name == "rss":
        channel = next((child for child in root if _local_name(child.tag) == "channel"), None)
        if channel is None:
            raise CloudflareFeedError("RSS document has no channel")
        return [child for child in channel if _local_name(child.tag) == "item"]
    if root_name == "feed":
        return [child for child in root if _local_name(child.tag) == "entry"]
    raise CloudflareFeedError(f"unsupported feed root element: {root_name}")


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(parent: ET.Element, name: str) -> str | None:
    child = next((element for element in parent if _local_name(element.tag) == name.lower()), None)
    if child is None:
        return None
    if name.lower() == "link" and child.attrib.get("href"):
        return child.attrib["href"]
    return child.text


def _link(entry: ET.Element) -> str | None:
    link = next((element for element in entry if _local_name(element.tag) == "link"), None)
    if link is None:
        return None
    return link.attrib.get("href") or link.text


def _published_value(entry: ET.Element) -> str | None:
    return clean_text(
        _child_text(entry, "pubDate")
        or _child_text(entry, "published")
        or _child_text(entry, "updated")
        or _child_text(entry, "date")
    )


def _parse_published_at(value: str | None) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _safe_url(base_url: str, value: str | None) -> str | None:
    if value is None:
        return None
    try:
        resolved = resolve_url(base_url, value)
        return resolved if len(resolved) <= 600 else None
    except (TypeError, ValueError):
        return None


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("since must include a timezone")
    return value.astimezone(timezone.utc)
