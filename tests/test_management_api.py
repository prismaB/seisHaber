"""API request validation and service wiring without external network calls."""

from contextlib import contextmanager
from secrets import token_urlsafe

import pytest

from fastapi.testclient import TestClient

from api import server


class FakeRepository:
    def __init__(self):
        self.settings = {"webtekno": True}
        self.saved = False
        self.query = None
        self.jobs = []
        self.records = {
            key: {"id": key, "source_id": source, "title": f"Türkçe haber {key}",
                  "canonical_url": f"https://example.test/{key}", "collected_at": "2026-12-11T00:00:00+00:00",
                  "editorial_status": state, "editorial_tags": ["internal"]}
            for key, state, source in ((7, "APPROVED", "webtekno"), (8, "NEW", "webtekno"),
                                       (9, "IN_REVIEW", "webtekno"), (10, "REJECTED", "webtekno"),
                                       (11, "ARCHIVED", "webtekno"), (12, "APPROVED", "chip"))
        }

    def source_settings(self):
        return self.settings

    def query_articles(self, **kwargs):
        self.query = kwargs
        items = [row for key in self.records if (row := self.get_article(
            key, editorial_status=kwargs.get("editorial_status"), source_ids=kwargs.get("source_ids")))]
        offset = (kwargs["page"] - 1) * kwargs["page_size"]
        return {"items": items[offset:offset + kwargs["page_size"]], "total": len(items),
                "page": kwargs["page"], "page_size": kwargs["page_size"]}

    def get_article(self, article_id, *, editorial_status=None, source_ids=None):
        record = self.records.get(article_id)
        if record is None or (editorial_status is not None and record["editorial_status"] != editorial_status):
            return None
        if source_ids is not None and record["source_id"] not in source_ids:
            return None
        return {**record, "saved": self.saved if article_id == 7 else False}

    def set_saved(self, article_id, saved):
        if article_id != 7:
            return False
        self.saved = saved
        return True

    def create_job(self, source):
        return 4

    def update_job(self, job_id, status, results=None):
        self.jobs.append((job_id, status, results))


def client_with_repository(monkeypatch):
    repository = FakeRepository()

    @contextmanager
    def fake_open_repository():
        yield repository

    monkeypatch.setattr(server, "open_repository", fake_open_repository)
    token = token_urlsafe(32)
    monkeypatch.setenv("SEISHABER_EDITOR_TOKEN", token)
    return TestClient(server.app, headers={"Authorization": f"Bearer {token}"}), repository


def test_pagination_and_filter_validation(monkeypatch):
    client, repository = client_with_repository(monkeypatch)
    assert client.get("/api/admin/articles?page=0").status_code == 422
    assert client.get("/api/admin/articles?page_size=101").status_code == 422
    assert client.get("/api/admin/articles?source=unknown").status_code == 422
    assert client.get("/api/admin/articles?sort_by=unsafe").status_code == 422
    assert client.get("/api/admin/articles?published_from=2026-12-11&published_to=2026-12-10").status_code == 422
    response = client.get("/api/admin/articles?page=2&page_size=5&source=webtekno&search=çip&saved=true")
    assert response.status_code == 200
    assert repository.query["page"] == 2
    assert repository.query["page_size"] == 5
    assert repository.query["source"] == "webtekno"
    assert repository.query["search"] == "çip"
    assert repository.query["saved"] is True


def test_article_ids_and_saved_state(monkeypatch):
    client, _ = client_with_repository(monkeypatch)
    assert client.get("/api/admin/articles/999").status_code == 404
    assert client.get("/api/admin/articles/0").status_code == 422
    assert client.patch("/api/articles/7/saved", json={"saved": True}).json()["saved"] is True
    assert client.get("/api/admin/articles/7").json()["saved"] is True
    assert client.patch("/api/articles/7/saved", json={"saved": False}).json()["saved"] is False


def test_source_filter_and_collection_overlap(monkeypatch):
    client, repository = client_with_repository(monkeypatch)
    assert client.get("/api/sources").status_code == 200
    assert client.patch("/api/sources/unknown", json={"enabled": True}).status_code == 404
    with server._active_lock:
        server._active_sources.add("webtekno")
    try:
        assert client.post("/api/collect", json={"source": "webtekno"}).status_code == 409
    finally:
        with server._active_lock:
            server._active_sources.discard("webtekno")


def test_collection_failure_is_sanitized_and_persisted(monkeypatch):
    _, repository = client_with_repository(monkeypatch)
    monkeypatch.setattr(server, "collect_sources", lambda sources: [
        {"source": "technopat", "status": "failed", "error": "HTTP 403 for https://example.test/feed"}])
    server._run_job(4, ["technopat"])
    assert repository.jobs[0][1] == "running"
    assert repository.jobs[-1][1] == "failed"
    assert repository.jobs[-1][2][0]["error"] == "Source returned HTTP 403"


def test_only_approved_articles_from_enabled_sources_are_public(monkeypatch):
    editor, repository = client_with_repository(monkeypatch)
    public = TestClient(server.app)
    feed = public.get("/api/articles?editorial_status=IN_REVIEW&saved=true")
    assert feed.status_code == 200
    assert feed.headers["Cache-Control"] == "no-store"
    assert feed.json()["total"] == 1
    assert [item["id"] for item in feed.json()["items"]] == [7]
    detail = public.get("/api/articles/7")
    assert detail.status_code == 200
    assert not {"editorial_status", "editorial_category", "editorial_tags", "saved"} & detail.json().keys()
    for item in range(8, 13):
        assert public.get(f"/api/articles/{item}").status_code == 404
        assert editor.get(f"/api/admin/articles/{item}").status_code == 200
    assert {item["id"] for item in editor.get("/api/admin/articles").json()["items"]} == set(range(7, 13))
    repository.records[7]["editorial_status"] = "ARCHIVED"
    assert public.get("/api/articles/7").status_code == 404
    assert public.get("/api/articles").json()["total"] == 0


def test_public_source_filter_does_not_fall_back(monkeypatch):
    client_with_repository(monkeypatch)
    public = TestClient(server.app)
    assert public.get("/api/sources").json() == [{"id": "webtekno", "enabled": True}]
    assert public.get("/api/articles?source=webtekno").json()["total"] == 1
    for source in ("chip", "unknown"):
        assert public.get(f"/api/articles?source={source}").status_code == 422


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/api/admin/session"), ("GET", "/api/admin/articles"), ("GET", "/api/admin/articles/7"),
    ("GET", "/api/admin/sources"), ("PATCH", "/api/sources/webtekno"), ("POST", "/api/collect"),
    ("GET", "/api/runs"), ("GET", "/api/runs/1"), ("PATCH", "/api/articles/7/saved"),
    ("PATCH", "/api/articles/7/editorial"), ("POST", "/api/editorial/bulk-status"),
    ("GET", "/api/editorial/categories"), ("GET", "/api/articles/7/notes"),
    ("POST", "/api/articles/7/notes"), ("PATCH", "/api/notes/1"), ("DELETE", "/api/notes/1"),
    ("GET", "/api/groups"), ("GET", "/api/groups/1"), ("POST", "/api/groups"),
    ("POST", "/api/groups/suggestions/refresh"), ("POST", "/api/groups/1/confirm"),
    ("POST", "/api/groups/1/reject"), ("POST", "/api/groups/1/articles"),
    ("DELETE", "/api/groups/1/articles/7"), ("PATCH", "/api/groups/1/primary"),
])
def test_all_editor_endpoints_require_valid_credentials(monkeypatch, method, path):
    client_with_repository(monkeypatch)
    client = TestClient(server.app)
    for headers in ({}, {"Authorization": f"Bearer {token_urlsafe(32)}"},
                    {"Authorization": "Basic dGVzdDp0ZXN0"}):
        response = client.request(method, path, headers=headers)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_editor_access_fails_closed_without_configuration(monkeypatch):
    client, _ = client_with_repository(monkeypatch)
    assert client.get("/api/admin/session").status_code == 204
    monkeypatch.delenv("SEISHABER_EDITOR_TOKEN")
    assert client.get("/api/admin/session").status_code == 503
    assert client.get("/api/articles").status_code == 200
