"""GET/POST /api/wishlist, DELETE /api/wishlist/{book_id}."""

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.factories import UserFactory
from accounts.tests.helpers import error_code
from catalog.factories import AuthorFactory, BookFactory
from recommendations.services import user_home_cache_key
from shopping.factories import WishlistFactory
from shopping.models import Wishlist
from shopping.tests.helpers import interactions

pytestmark = pytest.mark.django_db

URL = "/api/wishlist"


def wishlist_ids(user):
    return sorted(Wishlist.objects.filter(user=user).values_list("book_id", flat=True))


# ===== Quyền =====


@pytest.mark.parametrize(("method", "path"), [("get", URL), ("post", URL), ("delete", f"{URL}/1")])
def test_requires_login(client, method, path):
    response = getattr(client, method)(path, {})
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


@pytest.mark.parametrize(("method", "path"), [("get", URL), ("post", URL), ("delete", f"{URL}/1")])
def test_admin_forbidden(admin_client, method, path):
    response = getattr(admin_client, method)(path, {"book_id": BookFactory().id})
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"


# ===== Thêm =====


def test_add_new_returns_201_records_and_invalidates(customer, customer_client):
    book = BookFactory(title="Đắc Nhân Tâm")
    cache.set(user_home_cache_key(customer.id), [1, 2])

    response = customer_client.post(URL, {"book_id": book.id})

    assert response.status_code == 201
    assert response.json()["book"]["id"] == book.id
    assert response.json()["book"]["title"] == "Đắc Nhân Tâm"
    assert wishlist_ids(customer) == [book.id]
    assert interactions(customer, "wishlist") == [book.id]
    assert cache.get(user_home_cache_key(customer.id)) is None


def test_add_again_returns_200_without_new_row(customer, customer_client):
    book = BookFactory()
    customer_client.post(URL, {"book_id": book.id})
    cache.set(user_home_cache_key(customer.id), [1])

    response = customer_client.post(URL, {"book_id": book.id})

    assert response.status_code == 200
    assert response.json()["book"]["id"] == book.id
    assert Wishlist.objects.filter(user=customer).count() == 1
    # Lần thêm lặp lại không ghi hành vi, không xóa bộ nhớ đệm
    assert interactions(customer, "wishlist") == [book.id]
    assert cache.get(user_home_cache_key(customer.id)) == [1]


def test_add_hidden_book(customer, customer_client):
    response = customer_client.post(URL, {"book_id": BookFactory(is_active=False).id})

    assert response.status_code == 400
    assert error_code(response) == "BOOK_UNAVAILABLE"
    assert wishlist_ids(customer) == []
    assert interactions(customer, "wishlist") == []


@pytest.mark.parametrize("body", [{"book_id": 999999}, {}, {"book_id": "x"}, {"book_id": 0}])
def test_add_invalid_book(customer_client, body):
    response = customer_client.post(URL, body)

    assert error_code(response) == "VALIDATION_ERROR"
    assert "book_id" in response.json()["error"]["details"]


def test_add_sold_out_book_allowed(customer, customer_client):
    """Yêu thích không phụ thuộc tồn kho (BR04 chỉ áp dụng cho giỏ hàng)."""
    book = BookFactory(stock=0)
    assert customer_client.post(URL, {"book_id": book.id}).status_code == 201


# ===== Xem =====


def test_list_newest_first_in_book_format(customer, customer_client):
    now = timezone.now()
    old = WishlistFactory(user=customer, created_at=now - timedelta(days=1)).book
    new = WishlistFactory(user=customer, created_at=now).book
    WishlistFactory(user=UserFactory())

    data = customer_client.get(URL).json()

    assert data["count"] == 2
    assert [b["id"] for b in data["results"]] == [new.id, old.id]
    assert set(data["results"][0]) == {
        "id",
        "slug",
        "title",
        "authors",
        "cover_image",
        "price",
        "stock",
        "avg_rating",
        "rating_count",
        "sold_count",
    }


def test_list_hides_hidden_books_but_keeps_row(customer, customer_client):
    hidden = BookFactory(is_active=False)
    WishlistFactory(user=customer, book=hidden)

    assert customer_client.get(URL).json()["results"] == []
    assert wishlist_ids(customer) == [hidden.id]

    hidden.is_active = True
    hidden.save()
    assert [b["id"] for b in customer_client.get(URL).json()["results"]] == [hidden.id]


def test_list_paginated(customer, customer_client):
    for _ in range(22):
        WishlistFactory(user=customer)

    data = customer_client.get(URL).json()

    assert data["count"] == 22
    assert len(data["results"]) == 20


def test_list_query_count(customer, customer_client, django_assert_num_queries):
    def fill(n):
        for _ in range(n):
            WishlistFactory(user=customer, book=BookFactory(authors=[AuthorFactory()]))

    fill(2)
    with CaptureQueriesContext(connection) as few:
        customer_client.get(URL)
    fill(8)
    with CaptureQueriesContext(connection) as many:
        customer_client.get(URL)
    assert len(many) == len(few)

    # 1: người dùng, 2: COUNT, 3: mục yêu thích kèm sách, 4: prefetch tác giả
    with django_assert_num_queries(4):
        customer_client.get(URL)


# ===== Bỏ yêu thích =====


def test_delete(customer, customer_client):
    book = WishlistFactory(user=customer).book

    response = customer_client.delete(f"{URL}/{book.id}")

    assert response.status_code == 204
    assert wishlist_ids(customer) == []


def test_delete_missing_is_idempotent(customer_client):
    assert customer_client.delete(f"{URL}/{BookFactory().id}").status_code == 204
    assert customer_client.delete(f"{URL}/999999").status_code == 204


def test_delete_keeps_interaction_and_other_users(customer, customer_client):
    book = BookFactory()
    customer_client.post(URL, {"book_id": book.id})
    other = WishlistFactory(book=book).user

    customer_client.delete(f"{URL}/{book.id}")

    assert interactions(customer, "wishlist") == [book.id]
    assert wishlist_ids(other) == [book.id]
