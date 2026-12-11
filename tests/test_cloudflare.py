from datetime import datetime, timezone
from pathlib import Path

import pytest

from seishaber.sources.cloudflare import (
    CloudflareFeedError,
    CloudflareRSSCollector,
    default_cloudflare_collectors,
)
from seishaber.sources.cloudflare_config import CloudflareFeedConfig, DEFAULT_CLOUDFLARE_FEEDS
from seishaber.http import HttpClientError, HttpResponse


FIXTURES = Path(__file__).parent / "fixtures" / "cloudflare"


class FixtureHttpClient:
    def __init__(self, responses=None, errors=None):
        self.responses = responses or {}
        self.errors = errors or {}
        self.calls = []

    def get(self, url, *, headers=None):
        self.calls.append((url, headers))
        if url in self.errors:
            raise self.errors[url]
        return HttpResponse(200, {"Content-Type": "application/rss+xml"}, self.responses[url])


def fixture_bytes(name):
    return (FIXTURES / name).read_bytes()


@pytest.mark.parametrize(
    ("index", "fixture", "expected_source", "expected_url"),
    [
        (0, "blog.xml", "cloudflare_blog", "https://blog.cloudflare.com/scaling-artifacts-to-40-million-repos/"),
        (1, "changelog.xml", "cloudflare_changelog", "https://developers.cloudflare.com/changelog/post/2026-12-10-policy-spend-alerts/"),
        (2, "status_incidents.xml", "cloudflare_status_incidents", "https://www.cloudflarestatus.com/incidents/elh0a0nqx1s3"),
        (3, "status_maintenance.xml", "cloudflare_status_maintenance", "https://www.cloudflarestatus.com/incidents/i9658dwv8lvf"),
    ],
)
def test_parses_each_official_cloudflare_feed(index, fixture, expected_source, expected_url):
    config = DEFAULT_CLOUDFLARE_FEEDS[index]
    http = FixtureHttpClient({config.feed_url: fixture_bytes(fixture)})
    collector = CloudflareRSSCollector(config, http_client=http)

    result = collector.collect(since=None, cursor=None)

    assert len(result.articles) == 1
    article = result.articles[0]
    assert article.source_id == expected_source
    assert article.canonical_url == expected_url
    assert article.source_item_id
    assert article.published_at is not None
    assert article.collected_at.utcoffset().total_seconds() == 0
    assert article.raw_payload is None
    assert http.calls[0][1]["User-Agent"] == "seisHaber/0.1"


def test_missing_optional_metadata_is_nullable_and_missing_title_is_skipped():
    xml = b"""<rss version='2.0'><channel>
      <item><title>Metadata without optional fields</title></item>
      <item><link>https://example.test/no-title</link><guid>no-title</guid></item>
    </channel></rss>"""
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    collector = CloudflareRSSCollector(config, http_client=FixtureHttpClient({config.feed_url: xml}))

    result, invalid = collector.collect_validated(since=None, cursor=None)

    assert len(result.articles) == 1
    assert len(invalid) == 1
    assert "title" in invalid[0][1]
    assert result.articles[0].source_item_id is None
    assert result.articles[0].canonical_url is None
    assert result.articles[0].published_at is None


def test_malformed_publication_date_is_reported_as_invalid_item():
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    xml = b"""<rss version='2.0'><channel><item>
      <title>Entry with malformed date</title><pubDate>not a date</pubDate>
    </item></channel></rss>"""
    collector = CloudflareRSSCollector(config, http_client=FixtureHttpClient({config.feed_url: xml}))

    result, invalid = collector.collect_validated(since=None, cursor=None)

    assert result.articles == ()
    assert len(invalid) == 1
    assert "published_at" in invalid[0][1]


def test_since_filters_old_entries():
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    http = FixtureHttpClient({config.feed_url: fixture_bytes("blog.xml")})
    collector = CloudflareRSSCollector(config, http_client=http)

    result = collector.collect(datetime(2026, 12, 11, tzinfo=timezone.utc), cursor="unused")

    assert result.articles == ()
    assert result.next_cursor is None


def test_collection_pass_obeys_entry_limit():
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    xml = b"""<rss version='2.0'><channel>
      <item><title>First</title></item><item><title>Second</title></item>
    </channel></rss>"""
    collector = CloudflareRSSCollector(
        config, http_client=FixtureHttpClient({config.feed_url: xml}), max_entries=1
    )

    result = collector.collect(since=None, cursor=None)

    assert len(result.articles) == 1
    assert result.articles[0].title == "First"


def test_malformed_feed_fails_source_pass():
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    collector = CloudflareRSSCollector(config, http_client=FixtureHttpClient({config.feed_url: b"<rss"}))

    with pytest.raises(CloudflareFeedError, match="invalid XML"):
        collector.collect(since=None, cursor=None)


def test_http_timeout_is_reported_without_becoming_an_empty_feed():
    config = DEFAULT_CLOUDFLARE_FEEDS[0]
    http = FixtureHttpClient(errors={config.feed_url: HttpClientError("request timed out")})
    collector = CloudflareRSSCollector(config, http_client=http)

    with pytest.raises(HttpClientError, match="timed out"):
        collector.collect(since=None, cursor=None)


def test_each_feed_is_an_independent_collector_for_failure_isolation():
    failed_config = DEFAULT_CLOUDFLARE_FEEDS[0]
    healthy_config = DEFAULT_CLOUDFLARE_FEEDS[1]
    http = FixtureHttpClient(
        {healthy_config.feed_url: fixture_bytes("changelog.xml")},
        {failed_config.feed_url: HttpClientError("temporary failure")},
    )
    collectors = default_cloudflare_collectors(http_client=http)

    with pytest.raises(HttpClientError):
        collectors[0].collect(since=None, cursor=None)
    healthy_result = collectors[1].collect(since=None, cursor=None)

    assert len(healthy_result.articles) == 1
    assert healthy_result.articles[0].source_id == "cloudflare_changelog"


def test_repeated_collection_returns_stable_source_identity():
    config = DEFAULT_CLOUDFLARE_FEEDS[2]
    collector = CloudflareRSSCollector(
        config, http_client=FixtureHttpClient({config.feed_url: fixture_bytes("status_incidents.xml")})
    )

    first = collector.collect(since=None, cursor=None).articles[0]
    second = collector.collect(since=None, cursor=None).articles[0]

    assert (first.source_item_id, first.canonical_url) == (second.source_item_id, second.canonical_url)


def test_feed_config_rejects_insecure_and_unrecognized_urls():
    with pytest.raises(ValueError, match="HTTPS"):
        CloudflareFeedConfig("cloudflare_blog", "http://blog.cloudflare.com/rss/")
    with pytest.raises(ValueError, match="lowercase"):
        CloudflareFeedConfig("Cloudflare Blog", "https://blog.cloudflare.com/rss/")
