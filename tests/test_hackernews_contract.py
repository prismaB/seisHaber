import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from seishaber.contracts import CollectedArticle, Collector
from seishaber.http import HttpClient
from seishaber.sources.hackernews import HackerNewsAPIError, HackerNewsCollector, HackerNewsConfig


FIXTURES = Path(__file__).parent / "fixtures" / "hackernews"


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.content = json.dumps(payload).encode()
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.content


def fake_http(payload_by_path, calls=None):
    def opener(request, timeout):
        path = urlsplit(request.full_url).path
        if calls is not None:
            calls.append(path)
        return FakeResponse(payload_by_path[path])

    return HttpClient(opener=opener, max_retries=0)


def test_collector_obeys_shared_contract_and_preserves_metadata():
    story = json.loads((FIXTURES / "official_story.json").read_text())
    calls = []
    http = fake_http({"/v0/topstories.json": [8863], "/v0/item/8863.json": story}, calls)
    collector = HackerNewsCollector(http=http)

    result = collector.collect()

    assert isinstance(collector, Collector)
    assert result.next_cursor is None
    assert len(result.articles) == 1
    article = result.articles[0]
    assert isinstance(article, CollectedArticle)
    assert article.source_id == "hackernews"
    assert article.source_item_id == "8863"
    assert article.canonical_url == story["url"]
    assert article.published_at == datetime.fromtimestamp(1175714200, timezone.utc)
    assert article.raw_payload == {"score": 111, "descendants": 71}
    assert len(calls) == 2


def test_missing_url_is_nullable_and_never_invented():
    story = {"id": 12, "title": "Ask HN", "time": 120, "type": "story"}
    result = HackerNewsCollector(http=fake_http({"/v0/topstories.json": [12], "/v0/item/12.json": story})).collect()
    assert result.articles[0].canonical_url is None


@pytest.mark.parametrize("payload", [None, {"id": 1, "deleted": True}, {"id": 1, "dead": True}])
def test_deleted_or_missing_items_are_skipped(payload):
    result = HackerNewsCollector(http=fake_http({"/v0/topstories.json": [1], "/v0/item/1.json": payload})).collect()
    assert result.articles == ()


def test_feed_page_and_cursor_are_bounded():
    ids = [10, 11, 12, 13, 14]
    payloads = {"/v0/topstories.json": ids}
    payloads.update({
        f"/v0/item/{item_id}.json": {"id": item_id, "type": "story", "title": str(item_id)}
        for item_id in ids
    })
    result = HackerNewsCollector(HackerNewsConfig(limit=2), http=fake_http(payloads)).collect(cursor="2")
    assert [article.source_item_id for article in result.articles] == ["12", "13"]
    assert result.next_cursor == "4"


def test_since_filters_old_items():
    payloads = {
        "/v0/topstories.json": [1, 2],
        "/v0/item/1.json": {"id": 1, "type": "story", "title": "old", "time": 10},
        "/v0/item/2.json": {"id": 2, "type": "story", "title": "new", "time": 20},
    }
    result = HackerNewsCollector(http=fake_http(payloads)).collect(since=datetime.fromtimestamp(15, timezone.utc))
    assert [article.source_item_id for article in result.articles] == ["2"]


def test_repeat_collection_has_stable_identity():
    payloads = {"/v0/topstories.json": [1], "/v0/item/1.json": {"id": 1, "type": "story", "title": "stable"}}
    collector = HackerNewsCollector(http=fake_http(payloads))
    first = collector.collect().articles[0]
    second = collector.collect().articles[0]
    assert (first.source_id, first.source_item_id) == (second.source_id, second.source_item_id)


def test_invalid_story_is_quarantined_without_dropping_valid_story():
    payloads = {
        "/v0/topstories.json": [1, 2],
        "/v0/item/1.json": {"id": 1, "type": "story", "title": " "},
        "/v0/item/2.json": {"id": 2, "type": "story", "title": "valid"},
    }
    result, invalid = HackerNewsCollector(http=fake_http(payloads)).collect_validated()
    assert [article.source_item_id for article in result.articles] == ["2"]
    assert len(invalid) == 1
    assert "missing a title" in invalid[0][0]["api_error"]


def test_story_item_id_must_match_feed_id():
    payloads = {
        "/v0/topstories.json": [1],
        "/v0/item/1.json": {"id": 2, "type": "story", "title": "mismatch"},
    }
    result, invalid = HackerNewsCollector(http=fake_http(payloads)).collect_validated()
    assert result.articles == ()
    assert len(invalid) == 1
    assert "api_error" in invalid[0][1]


@pytest.mark.parametrize("payload", [["not", "an", "item"], 17])
def test_malformed_item_response_is_quarantined(payload):
    result, invalid = HackerNewsCollector(
        http=fake_http({"/v0/topstories.json": [1], "/v0/item/1.json": payload})
    ).collect_validated()
    assert result.articles == ()
    assert len(invalid) == 1
    assert "title" in invalid[0][1]
    assert invalid[0][0]["raw_payload"] is None


@pytest.mark.parametrize(
    "story",
    [
        {"id": 1, "title": "missing type"},
        {"id": 1, "type": "future-kind", "title": "unknown type"},
    ],
)
def test_missing_or_unknown_item_type_is_quarantined(story):
    result, invalid = HackerNewsCollector(
        http=fake_http({"/v0/topstories.json": [1], "/v0/item/1.json": story})
    ).collect_validated()
    assert result.articles == ()
    assert len(invalid) == 1
    assert "type" in invalid[0][0]["api_error"]


def test_known_non_story_type_is_skipped():
    result = HackerNewsCollector(
        http=fake_http(
            {
                "/v0/topstories.json": [1],
                "/v0/item/1.json": {"id": 1, "type": "job", "title": "job"},
            }
        )
    ).collect()
    assert result.articles == ()


def test_timeout_uses_shared_http_retry_policy():
    def opener(request, timeout):
        raise TimeoutError("slow")

    with pytest.raises(HackerNewsAPIError, match="request failed"):
        HackerNewsCollector(http=HttpClient(opener=opener, max_retries=0)).collect()


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"limit": 501}, {"feed": "unknown"}])
def test_config_rejects_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        HackerNewsConfig(**kwargs)
