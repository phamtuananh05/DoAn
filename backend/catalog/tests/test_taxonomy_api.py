"""GET /api/categories, /api/authors, /api/publishers."""

import pytest

from catalog.factories import AuthorFactory, CategoryFactory, PublisherFactory

pytestmark = pytest.mark.django_db


def test_categories_full_list_sorted_without_accents(client):
    CategoryFactory(name="Tuổi mới lớn", slug="tuoi-moi-lon")
    CategoryFactory(name="Tâm lý học", slug="tam-ly-hoc")
    CategoryFactory(name="Kỹ năng sống", slug="ky-nang-song")

    response = client.get("/api/categories")

    assert response.status_code == 200
    data = response.json()
    # Mảng đầy đủ, không phân trang
    assert isinstance(data, list)
    assert [c["name"] for c in data] == ["Kỹ năng sống", "Tâm lý học", "Tuổi mới lớn"]
    assert set(data[0]) == {"id", "name", "slug"}


def test_categories_not_paginated_even_when_many(client):
    CategoryFactory.create_batch(25)
    assert len(client.get("/api/categories").json()) == 25


def test_publishers_full_list(client):
    PublisherFactory(name="NXB Trẻ")
    PublisherFactory(name="NXB Kim Đồng")

    data = client.get("/api/publishers").json()

    assert [p["name"] for p in data] == ["NXB Kim Đồng", "NXB Trẻ"]
    assert set(data[0]) == {"id", "name"}


def test_authors_paginated(client):
    AuthorFactory.create_batch(25)

    data = client.get("/api/authors").json()

    assert data["count"] == 25
    assert len(data["results"]) == 20
    assert data["next"] is not None
    assert set(data["results"][0]) == {"id", "name"}


def test_authors_search_without_accents(client):
    nna = AuthorFactory(name="Nguyễn Nhật Ánh")
    AuthorFactory(name="Dale Carnegie")

    data = client.get("/api/authors", {"search": "  nguyen   nhat "}).json()

    assert [a["id"] for a in data["results"]] == [nna.id]


def test_authors_search_with_accents_and_case(client):
    nna = AuthorFactory(name="Nguyễn Nhật Ánh")
    assert client.get("/api/authors", {"search": "NHẬT ÁNH"}).json()["results"][0]["id"] == nna.id


def test_taxonomy_public_with_post_not_allowed(client):
    assert client.post("/api/categories", {}).status_code == 405
