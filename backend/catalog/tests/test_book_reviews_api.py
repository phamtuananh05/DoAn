"""GET /api/books/{slug}/reviews."""

from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.factories import UserFactory
from accounts.tests.helpers import error_code
from catalog.factories import BookFactory
from reviews.factories import ReviewFactory

pytestmark = pytest.mark.django_db


def url(book):
    return f"/api/books/{book.slug}/reviews"


def test_only_visible_reviews_newest_first(client):
    book = BookFactory()
    now = timezone.now()
    old = ReviewFactory(book=book, created_at=now - timedelta(days=2))
    new = ReviewFactory(book=book, created_at=now - timedelta(days=1))
    ReviewFactory(book=book, is_visible=False)
    ReviewFactory()  # đánh giá của sách khác

    data = client.get(url(book)).json()

    assert data["count"] == 2
    assert [r["id"] for r in data["results"]] == [new.id, old.id]


def test_review_format_hides_email(client):
    book = BookFactory()
    user = UserFactory(full_name="Lê Văn Đọc", email="doc@example.com")
    ReviewFactory(book=book, user=user, rating=4, comment="Rất hay")

    item = client.get(url(book)).json()["results"][0]

    assert set(item) == {"id", "user_name", "rating", "comment", "created_at", "updated_at"}
    assert item["user_name"] == "Lê Văn Đọc"
    assert item["rating"] == 4
    assert item["comment"] == "Rất hay"
    assert "doc@example.com" not in str(item)


def test_hidden_book_reviews_404(client):
    book = BookFactory(is_active=False)
    ReviewFactory(book=book)

    response = client.get(url(book))

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_reviews_paginated(client):
    book = BookFactory()
    ReviewFactory.create_batch(22, book=book)

    data = client.get(url(book)).json()

    assert data["count"] == 22
    assert len(data["results"]) == 20


def test_reviews_query_count_fixed(client, django_assert_num_queries):
    book = BookFactory()
    ReviewFactory.create_batch(5, book=book)
    # 1: sách, 2: COUNT, 3: đánh giá kèm người dùng (select_related)
    with django_assert_num_queries(3):
        response = client.get(url(book))
    assert len(response.json()["results"]) == 5
