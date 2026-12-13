"""PATCH /api/reviews/{id}: chỉ sửa đánh giá của mình, giữ is_visible, cập nhật dòng rating."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.utils import timezone

from accounts.factories import UserFactory
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from recommendations.services import user_home_cache_key
from reviews.factories import ReviewFactory
from reviews.models import Review
from reviews.services import recalculate_book_rating
from reviews.tests.helpers import book, error_code, rating_of, ratings, review_url

pytestmark = pytest.mark.django_db

LONG_AGO = timedelta(days=5)


@pytest.fixture
def b():
    return book()


@pytest.fixture
def review(customer, b):
    """Đánh giá 4 sao kèm dòng rating, như khi tạo qua API."""
    r = ReviewFactory(user=customer, book=b, rating=4, comment="Ổn")
    UserInteractionFactory(
        user=customer, book=b, type="rating", value=4, created_at=timezone.now() - LONG_AGO
    )
    recalculate_book_rating(b.id)
    return r


# ===== Quyền =====


def test_anonymous_gets_401(client, review):
    response = client.patch(review_url(review.id), {"rating": 1}, format="json")
    assert response.status_code == 401


def test_admin_gets_403(admin_client, review):
    response = admin_client.patch(review_url(review.id), {"rating": 1}, format="json")
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"


def test_locked_account_gets_403(customer, review):
    client = auth_client(customer)
    customer.is_active = False
    customer.save(update_fields=["is_active"])
    response = client.patch(review_url(review.id), {"rating": 1}, format="json")
    assert error_code(response) == "ACCOUNT_LOCKED"


def test_other_users_review_returns_404(customer_client, b):
    other = ReviewFactory(user=UserFactory(), book=b, rating=5, comment="Của người khác")

    response = customer_client.patch(review_url(other.id), {"rating": 1}, format="json")

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"
    other.refresh_from_db()
    assert (other.rating, other.comment) == (5, "Của người khác")


def test_unknown_review_returns_404(customer_client):
    response = customer_client.patch(review_url(999999), {"rating": 1}, format="json")
    assert response.status_code == 404


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_other_methods_not_allowed(customer_client, review, method):
    response = getattr(customer_client, method)(review_url(review.id))
    assert response.status_code == 405
    assert error_code(response) == "METHOD_NOT_ALLOWED"
    assert Review.objects.filter(pk=review.id).exists()


# ===== Sửa thành công =====


def test_update_rating_and_comment(
    customer, customer_client, b, review, django_capture_on_commit_callbacks
):
    ReviewFactory(book=b, rating=2)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("3.0"), 2)
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = customer_client.patch(
            review_url(review.id), {"rating": 5, "comment": "  Rất hay  "}, format="json"
        )

    assert response.status_code == 200
    data = response.json()
    assert (data["id"], data["rating"], data["comment"], data["is_visible"]) == (
        review.id,
        5,
        "Rất hay",
        True,
    )
    # (5 + 2) / 2 = 3.5
    assert rating_of(b) == (Decimal("3.5"), 2)
    assert cache.get(user_home_cache_key(customer.id)) is None


def test_rating_interaction_updated_in_place(customer, customer_client, b, review):
    row = UserInteraction.objects.get(user=customer, book=b, type="rating")

    customer_client.patch(review_url(review.id), {"rating": 2}, format="json")

    assert ratings(customer, b) == [2]
    updated = UserInteraction.objects.get(user=customer, book=b, type="rating")
    assert updated.id == row.id
    assert updated.created_at > row.created_at


def test_comment_only_keeps_rating_and_refreshes_interaction_time(
    customer, customer_client, b, review
):
    before = UserInteraction.objects.get(user=customer, book=b, type="rating").created_at

    response = customer_client.patch(
        review_url(review.id), {"comment": "Sửa nhận xét"}, format="json"
    )

    assert response.status_code == 200
    review.refresh_from_db()
    assert (review.rating, review.comment) == (4, "Sửa nhận xét")
    row = UserInteraction.objects.get(user=customer, book=b, type="rating")
    assert row.value == 4
    assert row.created_at > before


def test_rating_only_keeps_comment(customer_client, review):
    customer_client.patch(review_url(review.id), {"rating": 3}, format="json")
    review.refresh_from_db()
    assert (review.rating, review.comment) == (3, "Ổn")


def test_comment_can_be_cleared(customer_client, review):
    customer_client.patch(review_url(review.id), {"comment": None}, format="json")
    review.refresh_from_db()
    assert review.comment == ""


def test_updated_at_changes_created_at_kept(customer_client, review):
    created, updated = review.created_at, review.updated_at
    customer_client.patch(review_url(review.id), {"rating": 3}, format="json")
    review.refresh_from_db()
    assert review.created_at == created
    assert review.updated_at > updated


def test_missing_rating_row_is_created(customer, customer_client, b, review):
    """Dữ liệu lệch (đánh giá không có dòng rating) vẫn sửa được, tạo lại đúng một dòng."""
    UserInteraction.objects.filter(user=customer, type="rating").delete()
    customer_client.patch(review_url(review.id), {"rating": 1}, format="json")
    assert ratings(customer, b) == [1]


def test_does_not_touch_book_updated_at(customer_client, b, review):
    b.refresh_from_db()
    before = b.updated_at
    customer_client.patch(review_url(review.id), {"rating": 1}, format="json")
    b.refresh_from_db()
    assert b.updated_at == before


# ===== Đánh giá đang bị quản trị viên ẩn =====


def test_hidden_review_stays_hidden_after_edit(customer, customer_client, b, review):
    ReviewFactory(book=b, rating=2)
    Review.objects.filter(pk=review.pk).update(is_visible=False)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("2.0"), 1)

    response = customer_client.patch(review_url(review.id), {"rating": 5}, format="json")

    assert response.status_code == 200
    assert response.json()["is_visible"] is False
    review.refresh_from_db()
    assert (review.is_visible, review.rating) == (False, 5)
    # Đánh giá bị ẩn không tính vào điểm; dòng rating vẫn được cập nhật
    assert rating_of(b) == (Decimal("2.0"), 1)
    assert ratings(customer, b) == [5]


def test_is_visible_in_body_is_ignored(customer_client, review):
    Review.objects.filter(pk=review.pk).update(is_visible=False)

    response = customer_client.patch(
        review_url(review.id), {"rating": 5, "is_visible": True}, format="json"
    )

    assert response.json()["is_visible"] is False
    review.refresh_from_db()
    assert review.is_visible is False


# ===== Sách bị ẩn =====


def test_review_of_hidden_book_returns_404(customer, customer_client, b, review):
    b.is_active = False
    b.save(update_fields=["is_active"])

    response = customer_client.patch(review_url(review.id), {"rating": 1}, format="json")

    assert response.status_code == 404
    review.refresh_from_db()
    assert review.rating == 4
    assert ratings(customer, b) == [4]


# ===== Dữ liệu sai =====


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"is_visible": True},
        {"rating": None},
        {"rating": 0},
        {"rating": 6},
        {"rating": 2.5},
        {"rating": False},
        {"comment": "a" * 2001},
    ],
)
def test_invalid_body(customer, customer_client, review, body, django_capture_on_commit_callbacks):
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = customer_client.patch(review_url(review.id), body, format="json")

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    review.refresh_from_db()
    assert (review.rating, review.comment) == (4, "Ổn")
    assert cache.get(user_home_cache_key(customer.id)) == ["cũ"]


def test_empty_body_message(customer_client, review):
    response = customer_client.patch(review_url(review.id), {}, format="json")
    assert response.json()["error"]["details"] == {
        "non_field_errors": ["Cần gửi ít nhất một trong hai trường rating, comment."]
    }


def test_comment_max_length_accepted(customer_client, review):
    response = customer_client.patch(review_url(review.id), {"comment": "a" * 2000}, format="json")
    assert response.status_code == 200
