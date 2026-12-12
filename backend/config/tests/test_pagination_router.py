import pytest

from config.urls import router

pytestmark = pytest.mark.urls("config.tests.urls")


def test_default_page_size_is_20(api_client):
    body = api_client.get("/test/numbers").json()
    assert set(body) == {"count", "next", "previous", "results"}
    assert body["count"] == 250
    assert body["results"] == list(range(20))
    assert body["previous"] is None


def test_page_size_param_and_page(api_client):
    body = api_client.get("/test/numbers?page=2&page_size=50").json()
    assert body["results"] == list(range(50, 100))


def test_page_size_capped_at_100(api_client):
    body = api_client.get("/test/numbers?page_size=150").json()
    assert len(body["results"]) == 100


def test_invalid_page_is_not_found(api_client):
    response = api_client.get("/test/numbers?page=999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_project_router_has_no_trailing_slash():
    assert router.trailing_slash == ""


def test_router_paths_have_no_trailing_slash(api_client):
    assert api_client.get("/test/items").status_code == 200
    assert api_client.get("/test/items/").status_code == 404
