"""Collect metadata from the public Hugging Face Blog RSS feed."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from itertools import islice
from typing import cast
import xml.etree.ElementTree as ET

from seishaber.contracts import Collector, CollectorResult, CollectedArticle
from seishaber.http import HttpClient
from seishaber.parsing import clean_text, resolve_url


FEED_URL = "https://huggingface.co/blog/feed.xml"


class HuggingFaceBlogCollector(Collector):
    """Read one bounded pass over the feed. The feed has no continuation cursor."""

    source_id = "huggingface_blog"

    def __init__(self, *, http_client: HttpClient | None = None, max_entries: int = 30) -> None:
        if type(max_entries) is not int or not 1 <= max_entries <= 500:
            raise ValueError("max_entries must be between 1 and 500")
        self.http_client = http_client if http_client is not None else HttpClient()
        self.max_entries = max_entries

    def collect(
        self, since: datetime | None = None, cursor: str | None = None,
    ) -> CollectorResult:
        if cursor is not None:
            raise ValueError("Hugging Face Blog does not support a cursor")
        if since is not None and since.utcoffset() is None:
            raise ValueError("since must include a timezone")
        response = self.http_client.get(
            FEED_URL,
            headers={"Accept": "application/rss+xml", "User-Agent": "seisHaber/0.1"},
        )
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise ValueError("Invalid Hugging Face Blog RSS XML") from exc
        channel = root.find("channel")
        if root.tag != "rss" or channel is None:
            raise ValueError("Hugging Face Blog response has no RSS channel")

        articles: list[CollectedArticle] = []
        collected_at = datetime.now(timezone.utc)
        for item in islice(channel.iterfind("item"), self.max_entries):
            guid = (item.findtext("guid") or "").strip()
            link = (item.findtext("link") or "").strip() or None
            if link is not None:
                try:
                    link = resolve_url(FEED_URL, link)
                except ValueError:
                    pass  # Preserve the invalid URL for shared validation.
            record = {
                "schema_version": 1,
                "source_id": self.source_id,
                "source_item_id": guid if 0 < len(guid) <= 512 else None,
                "canonical_url": link,
                "title": clean_text(item.findtext("title")),
                "published_at": _publication_time(item.findtext("pubDate")),
                "collected_at": collected_at,
            }
            try:
                article = CollectedArticle.from_mapping(record)
            except OverflowError:
                record["published_at"] = False
                articles.append(cast(CollectedArticle, record))
                continue
            except ValueError:
                # Report malformed items through the same validation as other sources.
                articles.append(cast(CollectedArticle, record))
                continue
            if since is None or article.published_at is None or article.published_at >= since:
                articles.append(article)
        return CollectorResult(tuple(articles))


def _publication_time(value: str | None) -> datetime | str | None:
    if not value or not value.strip():
        return None
    try:
        return parsedate_to_datetime(value)
    except (ValueError, OverflowError, TypeError):
        return value  # The shared validator accepts ISO 8601 or reports the malformed value.
