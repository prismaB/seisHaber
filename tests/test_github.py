from datetime import datetime, timezone
from email.message import Message
import json
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from seishaber.sources.github import (
    API_ROOT,
    BLOG_FEED_URL,
    GitHubBlogCollector,
    GitHubCollectionError,
    GitHubRateLimitError,
    GitHubReleasesCollector,
)
from seishaber import HttpClient, HttpResponse


def _response(content, headers=None):
    return Mock(get=Mock(return_value=HttpResponse(200, headers or {}, content)))


def _releases():
    fixture = Path(__file__).parent / "fixtures" / "github" / "releases.json"
    return json.loads(fixture.read_bytes())


def test_blog_deduplicates_and_validates_each_entry():
    # Synthetic XML isolates missing optional fields and malformed required fields.
    payload = b"""<rss><channel>
    <item><guid>one</guid><title>A &amp; B</title><link>/news/one/</link>
    <pubDate>Tue, 01 Dec 2026 12:00:00 GMT</pubDate><description>Excluded</description></item>
    <item><guid>one</guid><title>Duplicate</title></item>
    <item><guid>two</guid><title>Optional metadata missing</title></item>
    <item><guid>three</guid></item>
    <item><title>Malformed URL</title><link>mailto:bad</link></item>
    </channel></rss>"""
    http = _response(payload)
    result, invalid = GitHubBlogCollector(http_client=http).collect_validated()
    assert len(invalid) == 2
    assert [item.source_item_id for item in result.articles] == ["one", "two"]
    first, second = result.articles
    assert first.canonical_url == "https://blog.github.com/news/one/"
    assert first.title == "A & B"
    assert first.published_at == datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    assert first.source_id == "github_blog"
    assert first.raw_payload is None
    assert second.canonical_url is None
    assert second.published_at is None
    assert result.next_cursor is None
    assert http.get.call_args.args == (BLOG_FEED_URL,)


def test_releases_use_stable_ids_and_numeric_page_cursor():
    records = _releases()
    headers = {
        "LiNk": '<https://api.github.com/repositories/212613049/releases?per_page=2&page=2>; rel="next"',
    }
    http = _response(json.dumps(records).encode(), headers)
    collector = GitHubReleasesCollector("CLI/CLI", limit=2, http_client=http)
    first, invalid = collector.collect_validated()
    assert not invalid
    assert first.next_cursor == "2"
    assert first.articles[0].source_item_id == f"cli/cli:{records[0]['id']}"
    assert first.articles[0].raw_payload is None
    assert first.articles[0].source_id == "github_releases"
    assert http.get.call_args.args == (f"{API_ROOT}/repos/cli/cli/releases?per_page=2&page=1",)
    http.get.return_value = HttpResponse(200, {}, json.dumps(records).encode())
    again, _ = collector.collect_validated(cursor=first.next_cursor)
    assert again.articles[0].source_item_id == first.articles[0].source_item_id
    assert http.get.call_args.args == (f"{API_ROOT}/repos/cli/cli/releases?per_page=2&page=2",)


def test_releases_filter_since_and_preserve_optional_missing_metadata():
    recent, older = _releases()
    recent = {**recent, "name": "", "published_at": None, "html_url": None}
    malformed = {**older, "published_at": "bad timestamp"}
    draft = {**older, "draft": True}
    payload = json.dumps([recent, older, malformed, draft, recent]).encode()
    collector = GitHubReleasesCollector(http_client=_response(payload))
    result, invalid = collector.collect_validated(
        since=datetime(2026, 12, 1, tzinfo=timezone.utc)
    )
    assert len(result.articles) == len(invalid) == 1
    assert result.articles[0].title == recent["tag_name"]
    assert result.articles[0].published_at is None
    assert result.articles[0].canonical_url is None


def test_release_limit_and_hostile_link():
    http = _response(b"[]", {"Link": '<https://example.invalid/releases?page=2>; rel="next"'})
    with pytest.raises(GitHubCollectionError, match="invalid next page"):
        GitHubReleasesCollector(http_client=http).collect_validated()
    assert http.get.call_count == 1
    with pytest.raises(ValueError, match="page number"):
        GitHubReleasesCollector(http_client=http).collect_validated(cursor="https://example.invalid")
    assert http.get.call_count == 1
    with pytest.raises(ValueError, match="owner/name"):
        GitHubReleasesCollector("not/a/repository")
    with pytest.raises(ValueError, match="between 1 and 100"):
        GitHubReleasesCollector(limit=101)


@pytest.mark.parametrize("status", [403, 429])
def test_rate_limit_is_reported_without_retry(status):
    headers = Message()
    headers["X-RateLimit-Remaining"] = "0"
    headers["X-RateLimit-Reset"] = "1700000000"
    headers["Retry-After"] = "60"
    opener = Mock(side_effect=HTTPError(API_ROOT, status, "rate limited", headers, None))
    client = HttpClient(max_retries=0, opener=opener)
    with pytest.raises(GitHubRateLimitError) as exc:
        GitHubReleasesCollector(http_client=client).collect_validated()
    assert exc.value.retry_after == "60"
    assert exc.value.reset_at == "1700000000"
    assert opener.call_count == 1


@pytest.mark.parametrize(
    ("collector", "content"), [(GitHubBlogCollector, b"<html/>"), (GitHubReleasesCollector, b"{}")]
)
def test_response_shape_failure_is_distinct_from_empty_feed(collector, content):
    with pytest.raises(GitHubCollectionError):
        collector(http_client=_response(content)).collect_validated()
