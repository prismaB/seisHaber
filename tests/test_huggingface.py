"""Hugging Face Blog collector tests with synthetic RSS edge cases."""

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from seishaber.sources.huggingface import FEED_URL, HuggingFaceBlogCollector
from seishaber.http import HttpClient, HttpClientError, HttpResponse


RSS = b"""<rss version="2.0"><channel>
<item>
  <title>Example &amp; one</title>
  <link>/blog/example-one</link><guid>example-one</guid>
  <pubDate>Fri, 11 Dec 2026 11:00:00 +0300</pubDate>
</item>
<item><title>Example two</title><link>/blog/example-two</link></item>
<item><title> </title><guid>bad-title</guid></item>
<item><title>Example bad date</title><pubDate>invalid</pubDate></item>
<item><title>Example bad link</title><link>mailto:invalid</link></item>
</channel></rss>"""


def collector_for(content=RSS, **kwargs):
    http = Mock(spec=HttpClient)
    http.get.return_value = HttpResponse(200, {}, content)
    return HuggingFaceBlogCollector(http_client=http, **kwargs), http


def test_collect_metadata_and_isolate_invalid_items():
    collector, http = collector_for()
    result, invalid = collector.collect_validated()

    http.get.assert_called_once()
    assert http.get.call_args.args == (FEED_URL,)
    first, second = result.articles
    assert first.source_id == "huggingface_blog"
    assert first.source_item_id == "example-one"
    assert first.title == "Example & one"
    assert first.canonical_url == "https://huggingface.co/blog/example-one"
    assert first.published_at == datetime(2026, 12, 11, 8, tzinfo=timezone.utc)
    assert first.raw_payload is None
    assert second.published_at is None
    assert second.source_item_id is None
    assert second.canonical_url == "https://huggingface.co/blog/example-two"
    assert len(invalid) == 3
    assert result.next_cursor is None


def test_since_filters_known_old_dates_and_keeps_unknown_dates():
    collector, _ = collector_for(max_entries=2)
    since = datetime(2026, 12, 11, 9, tzinfo=timezone.utc)
    result, invalid = collector.collect_validated(since=since)
    assert [article.title for article in result.articles] == ["Example two"]
    assert not invalid


@pytest.mark.parametrize("date", ["Fri, 31 Dec 9999 23:59:59 -0100", "0001-01-01T00:00:00+01:00"])
def test_overflowing_publication_date_does_not_abort_feed(date):
    content = RSS.replace(b"Fri, 11 Dec 2026 11:00:00 +0300", date.encode())
    collector, _ = collector_for(content, max_entries=2)
    result, invalid = collector.collect_validated()
    assert [article.title for article in result.articles] == ["Example two"]
    assert len(invalid) == 1


def test_limit_and_repeated_collection_identity():
    collector, _ = collector_for(max_entries=1)
    first, invalid = collector.collect_validated()
    repeat, _ = collector.collect_validated()
    assert len(first.articles) == len(repeat.articles) == 1
    assert not invalid
    assert first.articles[0].source_item_id == repeat.articles[0].source_item_id


@pytest.mark.parametrize("document", [b"<rss>", b"<rss/>", b"<html/>"])
def test_malformed_response_is_not_an_empty_success(document):
    collector, _ = collector_for(document)
    with pytest.raises(ValueError, match="Hugging Face Blog"):
        collector.collect()


def test_http_failure_propagates_to_runner():
    collector, http = collector_for()
    http.get.side_effect = HttpClientError("timeout")
    with pytest.raises(HttpClientError, match="timeout"):
        collector.collect()


def test_invalid_cursor_and_naive_since_fail_before_network():
    collector, http = collector_for()
    with pytest.raises(ValueError, match="cursor"):
        collector.collect(cursor="1")
    with pytest.raises(ValueError, match="timezone"):
        collector.collect(since=datetime(2026, 12, 11))
    http.get.assert_not_called()


@pytest.mark.parametrize("limit", [0, 501, True])
def test_invalid_pass_limits(limit):
    with pytest.raises(ValueError, match="max_entries"):
        HuggingFaceBlogCollector(max_entries=limit)
