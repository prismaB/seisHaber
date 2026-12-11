"""Editorial validation and explainable grouping checks."""

from datetime import datetime, timezone, timedelta
from secrets import token_urlsafe
from fastapi.testclient import TestClient

from api.server import app
from seishaber.services.grouping import normalize, similarity


def article(source, title, date):
    return {"source_id": source, "title": title, "published_at": date}


def test_turkish_normalization_and_grouping_requires_distinct_publishers():
    assert normalize("İŞLEMCI ışığı") == "islemci isigi"
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    left = article("webtekno", "Samsung Galaxy S27 işlemci ve depolama değişikliği", now)
    right = article("donanimhaber", "Samsung Galaxy S27 işlemci ve depolama haberi", now + timedelta(hours=2))
    assert similarity(left, right) >= .48
    assert similarity(left, {**right, "source_id": "webtekno"}) == 0
    assert similarity(left, {**right, "published_at": now + timedelta(days=5)}) == 0


def test_editorial_request_validation_needs_no_database(monkeypatch):
    token = token_urlsafe(32)
    monkeypatch.setenv("SEISHABER_EDITOR_TOKEN", token)
    client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    assert client.get("/api/admin/articles?editorial_status=INVALID").status_code == 422
    assert client.get("/api/admin/articles?category=INVALID").status_code == 422
    assert client.patch("/api/articles/1/editorial", json={"editorial_status": "INVALID"}).status_code == 422
    assert client.patch("/api/articles/1/editorial", json={"editorial_tags": ["x"] * 21}).status_code == 422
    assert client.post("/api/editorial/bulk-status", json={"article_ids": [1], "status": "INVALID"}).status_code == 422
    assert client.post("/api/groups", json={"article_ids": [1, 1], "primary_article_id": 1}).status_code == 422
