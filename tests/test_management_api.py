"""API request validation and service wiring without external network calls."""

from contextlib import contextmanager

from fastapi.testclient import TestClient

from api import server


class FakeRepository:
    def __init__(self):
        self.settings = {"webtekno": True}
        self.saved = False
        self.query = None
        self.jobs = []

    def source_settings(self):
        return self.settings

    def query_articles(self, **kwargs):
        self.query = kwargs
        return {"items": [], "total": 0, "page": kwargs["page"], "page_size": kwargs["page_size"]}

    def get_article(self, article_id):
        if article_id != 7:
            return None
        return {"id": 7, "source_id": "webtekno", "title": "Türkçe haber",
                "canonical_url": "https://example.test/7", "collected_at": "2026-12-11T00:00:00+00:00",
                "saved": self.saved}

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
    return TestClient(server.app), repository


def test_pagination_and_filter_validation(monkeypatch):
    client, repository = client_with_repository(monkeypatch)
    assert client.get("/api/articles?page=0").status_code == 422
    assert client.get("/api/articles?page_size=101").status_code == 422
    assert client.get("/api/articles?source=unknown").status_code == 422
    assert client.get("/api/articles?sort_by=unsafe").status_code == 422
    assert client.get("/api/articles?published_from=2026-12-11&published_to=2026-12-10").status_code == 422
    response = client.get("/api/articles?page=2&page_size=5&source=webtekno&search=çip&saved=true")
    assert response.status_code == 200
    assert repository.query["page"] == 2
    assert repository.query["page_size"] == 5
    assert repository.query["source"] == "webtekno"
    assert repository.query["search"] == "çip"
    assert repository.query["saved"] is True


def test_article_ids_and_saved_state(monkeypatch):
    client, _ = client_with_repository(monkeypatch)
    assert client.get("/api/articles/999").status_code == 404
    assert client.get("/api/articles/0").status_code == 422
    assert client.patch("/api/articles/7/saved", json={"saved": True}).json()["saved"] is True
    assert client.get("/api/articles/7").json()["saved"] is True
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
