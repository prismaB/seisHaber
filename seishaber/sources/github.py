"""Metadata collectors for the GitHub Blog and public GitHub releases."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import re
from typing import cast
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
import xml.etree.ElementTree as ET

from seishaber import CollectedArticle, Collector, CollectorResult, HttpClient
from seishaber.contracts import parse_datetime
from seishaber.http import HttpClientError
from seishaber.parsing import clean_text, resolve_url

BLOG_FEED_URL = "https://blog.github.com/feed/"
API_ROOT = "https://api.github.com"
USER_AGENT = "seisHaber/0.1"
DEFAULT_REPOSITORY = "cli/cli"


class GitHubCollectionError(RuntimeError):
    """A source response could not be consumed."""


class GitHubRateLimitError(GitHubCollectionError):
    """A request must be deferred according to GitHub's response headers."""

    def __init__(self, retry_after: str | None, reset_at: str | None):
        self.retry_after = retry_after
        self.reset_at = reset_at
        details = []
        if retry_after and retry_after.isdecimal():
            details.append(f"retry-after={retry_after}s")
        if reset_at and reset_at.isdecimal():
            details.append(f"reset epoch={reset_at}")
        suffix = f" ({', '.join(details)})" if details else ""
        super().__init__(f"GitHub rate limit reached; defer another request{suffix}")


def _get(http, url, accept):
    try:
        return http.get(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    except HttpClientError as exc:
        response = exc.__cause__
        if isinstance(response, HTTPError):
            headers = {key.lower(): val for key, val in (response.headers or {}).items()}
            if response.code == 429 or (
                response.code == 403 and (
                    headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers
                )
            ):
                raise GitHubRateLimitError(
                    headers.get("retry-after"), headers.get("x-ratelimit-reset")
                ) from exc
            if response.code == 403:
                raise GitHubCollectionError(
                    "GitHub returned HTTP 403; check access and rate limits before retrying"
                ) from exc
        raise


def _limit(value: int, maximum: int) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"limit must be between 1 and {maximum}")
    return value


def _normalize_since(since: datetime | None) -> datetime | None:
    if since is not None:
        if since.tzinfo is None or since.utcoffset() is None:
            raise ValueError("since must include a timezone")
        return since.astimezone(timezone.utc)
    return None


def _metadata(source_id, item_id, url, title, published, parse_date, collected, since):
    """Preserve valid entries and send malformed fields to the shared validator."""
    date = None
    if published is not None:
        try:
            date = parse_date(published)
            if date.tzinfo is None or date.utcoffset() is None:
                raise ValueError("timestamp has no timezone")
            date = date.astimezone(timezone.utc)
        except OverflowError:
            date = False
        except (TypeError, ValueError):
            date = False
    if isinstance(date, datetime) and since is not None and date < since:
        return None

    fields = dict(
        source_id=source_id, source_item_id=item_id, canonical_url=url,
        title=title, published_at=date, collected_at=collected,
    )
    try:
        return CollectedArticle(**fields)
    except ValueError:
        return cast(CollectedArticle, {"schema_version": 1, **fields})


def _append(articles, seen, article):
    if article is None:
        return
    if isinstance(article, CollectedArticle):
        identity = (
            ("id", article.source_item_id) if article.source_item_id
            else ("url", article.canonical_url) if article.canonical_url else None
        )
        if identity in seen:
            return
        if identity is not None:
            seen.add(identity)
    articles.append(article)


class GitHubBlogCollector(Collector):
    """Read one bounded window of the official GitHub Blog RSS feed."""

    source_id = "github_blog"

    def __init__(self, *, limit: int = 30, http_client: HttpClient | None = None):
        self.limit = _limit(limit, 500)
        self.http = http_client if http_client is not None else HttpClient(max_retries=0)

    def collect(self, since=None, cursor=None) -> CollectorResult:
        if cursor is not None:
            raise ValueError("GitHub Blog RSS does not support pagination")
        since = _normalize_since(since)
        response = _get(self.http, BLOG_FEED_URL, "application/rss+xml, application/xml;q=0.9")
        try:
            root = ET.fromstring(response.content)
        except ET.ParseError as exc:
            raise GitHubCollectionError("GitHub Blog returned invalid XML") from exc
        channel = root.find("channel") if root.tag == "rss" else None
        if channel is None:
            raise GitHubCollectionError("GitHub Blog RSS response has no channel")
        articles, seen = [], set()
        collected = datetime.now(timezone.utc)
        for item in channel.findall("item")[:self.limit]:
            identifier = (item.findtext("guid") or "").strip()
            link = (item.findtext("link") or "").strip()
            if link:
                try:
                    link = resolve_url(BLOG_FEED_URL, link)
                except ValueError:
                    pass  # Let the shared validator report the malformed URL.
            _append(articles, seen, _metadata(
                self.source_id, identifier if 0 < len(identifier) <= 512 else None,
                link or None, clean_text(item.findtext("title")),
                item.findtext("pubDate"), parsedate_to_datetime, collected, since,
            ))
        return CollectorResult(tuple(articles))


class GitHubReleasesCollector(Collector):
    """Read a single releases page from a configured public repository."""

    source_id = "github_releases"

    def __init__(
        self, repository: str = DEFAULT_REPOSITORY, *, limit: int = 30,
        http_client: HttpClient | None = None,
    ):
        if (
            not isinstance(repository, str)
            or not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository)
            or len(repository) > 491
            or repository.split("/")[1] in {".", ".."}
        ):
            raise ValueError("repository must be a public GitHub owner/name")
        self.repository = repository.lower()
        self.limit = _limit(limit, 100)
        self.http = http_client if http_client is not None else HttpClient(max_retries=0)

    def collect(self, since=None, cursor=None) -> CollectorResult:
        since = _normalize_since(since)
        if cursor is not None and (not isinstance(cursor, str) or not re.fullmatch(r"[1-9][0-9]{0,8}", cursor)):
            raise ValueError("GitHub releases cursor must be a positive page number")
        page = int(cursor) if cursor is not None else 1
        endpoint = f"{API_ROOT}/repos/{self.repository}/releases"
        query = urlencode({"per_page": self.limit, "page": page})
        response = _get(self.http, f"{endpoint}?{query}", "application/vnd.github+json")
        try:
            items = json.loads(response.content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GitHubCollectionError("GitHub Releases returned invalid JSON") from exc
        if not isinstance(items, list):
            raise GitHubCollectionError("GitHub Releases response must contain a list")

        collected = datetime.now(timezone.utc)
        articles, seen = [], set()
        for item in items[:self.limit]:
            if not isinstance(item, dict):
                articles.append(cast(CollectedArticle, None))
                continue
            if item.get("draft") is True:
                continue
            release_id = item.get("id")
            identifier = (
                f"{self.repository}:{release_id}"
                if type(release_id) is int and 0 < release_id <= 2**64 - 1 else None
            )
            name, tag, url = (item.get(key) for key in ("name", "tag_name", "html_url"))
            title = (name.strip() if isinstance(name, str) else "") or (
                tag.strip() if isinstance(tag, str) else ""
            )
            if isinstance(url, str):
                url = url.strip() or None
            _append(articles, seen, _metadata(
                self.source_id, identifier, url, title or None, item.get("published_at"),
                parse_datetime, collected, since,
            ))

        next_page = _next_page(response.headers, endpoint, page)
        return CollectorResult(tuple(articles), next_page)


def _next_page(headers, endpoint, page):
    header = next((value for key, value in headers.items() if key.lower() == "link"), "")
    next_link = re.search(r'<([^>]+)>\s*;\s*rel="next"', header)
    if next_link:
        try:
            parts = urlsplit(next_link.group(1))
            valid_path = (
                parts.path == urlsplit(endpoint).path
                or re.fullmatch(r"/repositories/[0-9]+/releases", parts.path)
            )
            if (
                parts.scheme == "https" and parts.netloc == "api.github.com" and valid_path
                and parse_qs(parts.query).get("page") == [str(page + 1)]
            ):
                return str(page + 1) if page < 999_999_999 else None
        except ValueError:
            pass
        raise GitHubCollectionError("GitHub Releases returned an invalid next page link")
    return None
