"""API quản trị đánh giá (03-api.md mục 10.2, UC24)."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.factories import UserFactory
from catalog.models import Book
from recommendations.services import user_home_cache_key
from reviews.factories import ReviewFactory
from reviews.models import Review
from reviews.services import recalculate_book_rating
from reviews.tests.helpers import book, error_code, rating_of

pytestmark = pytest.mark.django_db

VN = ZoneInfo("Asia/Ho_Chi_Minh")
LIST_URL = "/api/admin/reviews"


def review_url(review) -> str:
    return f"/api/admin/reviews/{review.id}"


def set_visible(client, review, is_visible):
    return client.patch(review_url(review), {"is_visible": is_visible}, format="json")


def ids(response) -> list[int]:
    return [row["id"] for row in response.json()["results"]]


def rated(target, *ratings, visible=True):
    reviews = [ReviewFactory(book=target, rating=r, is_visible=visible) for r in ratings]
    recalculate_book_rating(target.id)
    return reviews


# ===== Danh sách =====


def test_list_newest_first_with_fields(admin_client):
    target = book(title="Sách Hay", slug="sach-hay")
    owner = UserFactory(email="khach@example.com", full_name="Khách Một")
    old = ReviewFactory(book=target, user=owner, rating=4, comment="Tốt")
    new = ReviewFactory(book=book(), rating=2)
    Review.objects.filter(pk=old.pk).update(created_at=datetime(2026, 12, 1, tzinfo=VN))

    response = admin_client.get(LIST_URL)

    assert response.status_code == 200
    assert ids(response) == [new.id, old.id]
    row = response.json()["results"][1]
    assert set(row) == {
        "id",
        "rating",
        "comment",
        "is_visible",
        "created_at",
        "updated_at",
        "user",
        "book",
    }
    assert (row["rating"], row["comment"], row["is_visible"]) == (4, "Tốt", True)
    assert row["user"] == {"id": owner.id, "email": "khach@example.com", "full_name": "Khách Một"}
    assert row["book"] == {"id": target.id, "title": "Sách Hay", "slug": "sach-hay"}


def test_filter_visible_and_book(admin_client):
    a, b = book(), book()
    shown = ReviewFactory(book=a)
    hidden = ReviewFactory(book=a, is_visible=False)
    other = ReviewFactory(book=b)

    assert ids(admin_client.get(LIST_URL, {"is_visible": "false"})) == [hidden.id]
    assert set(ids(admin_client.get(LIST_URL, {"is_visible": "true"}))) == {shown.id, other.id}
    assert set(ids(admin_client.get(LIST_URL, {"book": a.id}))) == {shown.id, hidden.id}
    both = admin_client.get(LIST_URL, {"book": a.id, "is_visible": "true"})
    assert ids(both) == [shown.id]


def test_list_includes_reviews_of_hidden_books(admin_client):
    review = ReviewFactory(book=book(is_active=False))
    assert ids(admin_client.get(LIST_URL)) == [review.id]


@pytest.mark.parametrize("params", [{"is_visible": "1"}, {"book": "abc"}, {"book": 0}])
def test_invalid_params_400(admin_client, params):
    response = admin_client.get(LIST_URL, params)
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"


def test_list_query_count_does_not_grow(admin_client):
    def count_queries():
        with CaptureQueriesContext(connection) as ctx:
            assert admin_client.get(LIST_URL).status_code == 200
        return len(ctx.captured_queries)

    ReviewFactory()
    small = count_queries()
    for _ in range(5):
        ReviewFactory()
    assert count_queries() == small


# ===== Ẩn, hiện =====


def test_hide_then_show_recalculates_rating(admin_client):
    target = book()
    first, _ = rated(target, 5, 2)
    assert rating_of(target) == (Decimal("3.5"), 2)

    response = set_visible(admin_client, first, False)

    assert response.status_code == 200
    assert response.json()["is_visible"] is False
    assert rating_of(target) == (Decimal("2.0"), 1)

    response = set_visible(admin_client, first, True)
    assert response.json()["is_visible"] is True
    assert rating_of(target) == (Decimal("3.5"), 2)


def test_hide_last_review_resets_rating(admin_client):
    target = book()
    (only,) = rated(target, 4)
    set_visible(admin_client, only, False)
    assert rating_of(target) == (Decimal("0.0"), 0)


def test_hide_keeps_rating_interaction_and_cache(admin_client):
    target = book()
    (review,) = rated(target, 4)
    cache.set(user_home_cache_key(review.user_id), ["cũ"])

    set_visible(admin_client, review, False)

    assert cache.get(user_home_cache_key(review.user_id)) == ["cũ"]


def test_only_visibility_changes(admin_client):
    target = book()
    (review,) = rated(target, 4)
    book_updated = Book.objects.get(pk=target.pk).updated_at
    admin_client.patch(
        review_url(review), {"is_visible": False, "rating": 1, "comment": "sửa"}, format="json"
    )
    review.refresh_from_db()
    assert (review.is_visible, review.rating, review.comment) == (False, 4, "")
    # Đổi điểm sách không chạm updated_at của sách
    assert Book.objects.get(pk=target.pk).updated_at == book_updated


def test_review_updated_at_changes_only_when_visibility_changes(admin_client):
    (review,) = rated(book(), 4)
    before = Review.objects.get(pk=review.pk).updated_at

    set_visible(admin_client, review, True)
    assert Review.objects.get(pk=review.pk).updated_at == before

    set_visible(admin_client, review, False)
    assert Review.objects.get(pk=review.pk).updated_at > before


def test_works_on_hidden_book(admin_client):
    target = book()
    first, _ = rated(target, 5, 3)
    Book.objects.filter(pk=target.pk).update(is_active=False)

    response = set_visible(admin_client, first, False)

    assert response.status_code == 200
    assert rating_of(target) == (Decimal("3.0"), 1)


def test_does_not_touch_other_books(admin_client):
    a, b = book(), book()
    (review,) = rated(a, 5)
    rated(b, 2)
    set_visible(admin_client, review, False)
    assert rating_of(b) == (Decimal("2.0"), 1)


def test_unknown_review_404(admin_client):
    response = admin_client.patch("/api/admin/reviews/999999", {"is_visible": False}, format="json")
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


@pytest.mark.parametrize("body", [{}, {"is_visible": None}, {"is_visible": "abc"}])
def test_invalid_body_400(admin_client, body):
    (review,) = rated(book(), 4)
    response = admin_client.patch(review_url(review), body, format="json")
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert Review.objects.get(pk=review.pk).is_visible is True


@pytest.mark.parametrize("method", ["get", "delete", "put"])
def test_other_methods_not_allowed(admin_client, method):
    review = ReviewFactory()
    assert getattr(admin_client, method)(review_url(review)).status_code == 405
    assert Review.objects.filter(pk=review.pk).exists()


def test_customer_sees_hidden_review_removed_from_book_page(admin_client, client):
    target = book(slug="sach-xem")
    (review,) = rated(target, 5)
    set_visible(admin_client, review, False)
    data = client.get("/api/books/sach-xem/reviews").json()
    assert data["count"] == 0
