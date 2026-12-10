from datetime import datetime, timezone
from email.message import Message
from urllib.error import HTTPError, URLError

import pytest

from seishaber.contracts import (
    ArticleValidationError,
    CollectedArticle,
    Collector,
    CollectorResult,
    parse_datetime,
    validate_articles,
)
from seishaber.http import HttpClient, HttpClientError
from seishaber.parsing import clean_text, resolve_url


def article_data(**updates):
    data = {
        "schema_version": 1,
        "source_id": "example",
        "source_item_id": "item-1",
        "canonical_url": "https://example.com/news/1",
        "title": "A title",
        "published_at": "2026-01-01T12:00:00Z",
        "collected_at": "2026-01-01T15:00:00+03:00",
        "raw_payload": {"id": 1},
    }
    data.update(updates)
    return data


def test_contract_parses_schema_and_normalizes_timestamps_to_utc():
    article = CollectedArticle.from_mapping(article_data())
    assert article.source_id == "example"
    assert article.published_at == datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    assert article.collected_at == datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    assert CollectedArticle.SCHEMA_VERSION == 1


@pytest.mark.parametrize("changes", [
    {"schema_version": None},
    {"schema_version": 2},
    {"source_id": "Example"},
    {"source_id": ""},
    {"title": " "},
    {"canonical_url": "javascript:alert(1)"},
    {"published_at": "2026-01-01T12:00:00"},
    {"published_at": "not a date"},
    {"collected_at": "2026-01-01"},
    {"unexpected": "field"},
])
def test_invalid_records_are_rejected(changes):
    with pytest.raises(ArticleValidationError):
        CollectedArticle.from_mapping(article_data(**changes))


def test_schema_version_is_required():
    data = article_data()
    del data["schema_version"]
    with pytest.raises(ArticleValidationError, match="required"):
        CollectedArticle.from_mapping(data)


def test_nullable_source_fields_are_supported():
    article = CollectedArticle.from_mapping(
        article_data(source_item_id=None, canonical_url=None, published_at=None, raw_payload=None)
    )
    assert article.source_item_id is None
    assert article.canonical_url is None
    assert article.published_at is None
    assert article.raw_payload is None


def test_validation_keeps_valid_records_and_reports_invalid_ones():
    accepted, rejected = validate_articles([article_data(), {"title": "missing fields"}, 3])
    assert len(accepted) == 1
    assert len(rejected) == 2
    assert all(reason for _, reason in rejected)


def test_collector_contract_passes_since_and_cursor_and_isolates_invalid_items():
    class ExampleCollector(Collector):
        source_id = "example"

        def collect(self, since, cursor):
            assert since is None
            assert cursor == "page-2"
            return CollectorResult((CollectedArticle.from_mapping(article_data()), {"bad": True}), "page-3")

    result, rejected = ExampleCollector().collect_validated(cursor="page-2")
    assert len(result.articles) == 1
    assert result.next_cursor == "page-3"
    assert len(rejected) == 1


def test_collector_rejects_records_from_a_different_source():
    class ExampleCollector(Collector):
        source_id = "example"

        def collect(self, since, cursor):
            mismatched = article_data(source_id="other-source")
            return CollectorResult((CollectedArticle.from_mapping(mismatched),))

    result, rejected = ExampleCollector().collect_validated()
    assert result.articles == ()
    assert len(rejected) == 1
    assert "must match collector source_id 'example'" in rejected[0][1]


def test_parsing_utilities():
    assert clean_text(" <b>Hello</b> &amp;  world ") == "Hello & world"
    assert clean_text(" <p> </p>") is None
    assert resolve_url("https://example.com/a/", "../story") == "https://example.com/story"
    assert parse_datetime("2026-01-01T12:00:00+03:00").hour == 9


class FakeResponse:
    status = 200
    headers = Message()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return b"ok"


def test_http_client_passes_timeout_and_returns_response():
    calls = []

    def opener(request, *, timeout):
        calls.append((request.full_url, timeout))
        return FakeResponse()

    response = HttpClient(timeout=3.5, opener=opener).get("https://example.com")
    assert response.text == "ok"
    assert calls == [("https://example.com", 3.5)]


def test_http_client_retries_transient_failures_with_bound():
    calls, delays = [], []

    def opener(request, *, timeout):
        calls.append(request.full_url)
        if len(calls) < 3:
            raise URLError("temporary")
        return FakeResponse()

    response = HttpClient(max_retries=2, opener=opener, sleep=delays.append, jitter=lambda: 0).get(
        "https://example.com"
    )
    assert response.status_code == 200
    assert len(calls) == 3
    assert delays == [0.25, 0.5]


def test_http_client_stops_after_retry_budget():
    calls = []

    def opener(request, *, timeout):
        calls.append(1)
        raise URLError("temporary")

    with pytest.raises(HttpClientError):
        HttpClient(max_retries=1, opener=opener, sleep=lambda _: None).get("https://example.com")
    assert len(calls) == 2


def test_http_client_does_not_retry_permanent_http_errors():
    calls = []

    def opener(request, *, timeout):
        calls.append(1)
        raise HTTPError(request.full_url, 404, "missing", Message(), None)

    with pytest.raises(HttpClientError, match="HTTP 404"):
        HttpClient(max_retries=3, opener=opener, sleep=lambda _: None).get("https://example.com")
    assert len(calls) == 1


@pytest.mark.parametrize("kwargs", [
    {"max_retries": 11},
    {"max_retries": True},
    {"timeout": float("inf")},
    {"timeout": 0},
    {"backoff_factor": float("nan")},
])
def test_http_client_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        HttpClient(**kwargs)


def test_http_client_rejects_non_http_urls():
    with pytest.raises(ValueError, match="HTTP"):
        HttpClient().get("file:///etc/passwd")
