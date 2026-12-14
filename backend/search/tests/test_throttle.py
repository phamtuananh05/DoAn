"""Giới hạn tần suất của API tìm kiếm (03-api.md mục 1.5)."""

import pytest
from rest_framework.test import APIClient

pytestmark = [pytest.mark.django_db, pytest.mark.throttle]


def test_search_limited_per_minute(shelf):
    client = APIClient()
    for _ in range(60):
        assert client.get("/api/search", {"q": "kim"}).status_code == 200
    response = client.get("/api/search", {"q": "kim"})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "TOO_MANY_REQUESTS"
    # IP khác không bị ảnh hưởng
    assert APIClient(REMOTE_ADDR="10.0.0.2").get("/api/search", {"q": "kim"}).status_code == 200


def test_suggestions_limited_per_minute(db):
    client = APIClient()
    for _ in range(120):
        assert client.get("/api/search/suggestions", {"q": "ki"}).status_code == 200
    response = client.get("/api/search/suggestions", {"q": "ki"})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "TOO_MANY_REQUESTS"
