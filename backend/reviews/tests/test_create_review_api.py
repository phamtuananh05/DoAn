"""POST /api/books/{slug}/reviews: quyền, BR11, dữ liệu vào, điểm sách, hành vi rating."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.utils import timezone

from accounts.factories import UserFactory
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from orders.models import Order
from recommendations.services import user_home_cache_key
from reviews.factories import ReviewFactory
from reviews.models import Review
from reviews.tests.helpers import (
    book,
    create_url,
    error_code,
    purchase,
    rating_of,
    ratings,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def bought(customer):
    """Sách đã nằm trong đơn completed của khách hàng."""
    b = book()
    purchase(customer, b)
    return b


# ===== Quyền =====


def test_anonymous_gets_401(client, bought):
    response = client.post(create_url(bought), {"rating": 5}, format="json")
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"
    assert not Review.objects.exists()


def test_admin_gets_403(admin_client, bought):
    response = admin_client.post(create_url(bought), {"rating": 5}, format="json")
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"
    assert not Review.objects.exists()


def test_locked_account_gets_403(customer, bought):
    client = auth_client(customer)
    customer.is_active = False
    customer.save(update_fields=["is_active"])

    response = client.post(create_url(bought), {"rating": 5}, format="json")

    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert not Review.objects.exists()


def test_review_list_stays_public(client, bought):
    ReviewFactory(book=bought, rating=4)
    response = client.get(create_url(bought))
    assert response.status_code == 200
    assert response.json()["count"] == 1


# ===== Tạo thành công =====


def test_create_review(customer, customer_client, bought, django_capture_on_commit_callbacks):
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = customer_client.post(
            create_url(bought), {"rating": 4, "comment": "  Sách hay  "}, format="json"
        )

    assert response.status_code == 201
    data = response.json()
    review = Review.objects.get(user=customer, book=bought)
    assert data == {
        "id": review.id,
        "rating": 4,
        "comment": "Sách hay",
        "is_visible": True,
        "created_at": data["created_at"],
        "updated_at": data["updated_at"],
    }
    assert rating_of(bought) == (Decimal("4.0"), 1)
    assert ratings(customer, bought) == [4]
    assert cache.get(user_home_cache_key(customer.id)) is None


def test_after_create_book_detail_shows_my_review(customer_client, bought):
    customer_client.post(create_url(bought), {"rating": 5}, format="json")

    detail = customer_client.get(f"/api/books/{bought.slug}").json()

    assert detail["can_review"] is False
    assert detail["my_review"]["rating"] == 5
    assert detail["avg_rating"] == 5.0
    assert detail["rating_count"] == 1


def test_comment_is_optional_and_null_becomes_empty(customer, customer_client):
    a, b = book(), book()
    purchase(customer, a, b)

    assert customer_client.post(create_url(a), {"rating": 3}, format="json").status_code == 201
    response = customer_client.post(create_url(b), {"rating": 3, "comment": None}, format="json")

    assert response.status_code == 201
    assert list(Review.objects.values_list("comment", flat=True)) == ["", ""]


def test_comment_max_length_accepted(customer_client, bought):
    response = customer_client.post(
        create_url(bought), {"rating": 5, "comment": "a" * 2000}, format="json"
    )
    assert response.status_code == 201


def test_average_includes_other_reviews_and_rounds_half_up(customer_client, bought):
    # 4 + 5 + 4 + 4 = 17 / 4 = 4.25 → 4.3 (làm tròn nửa lên)
    for value in (5, 4, 4):
        ReviewFactory(book=bought, rating=value)
    # Đánh giá bị ẩn không được tính
    ReviewFactory(book=bought, rating=1, is_visible=False)

    customer_client.post(create_url(bought), {"rating": 4}, format="json")

    assert rating_of(bought) == (Decimal("4.3"), 4)


def test_does_not_touch_book_updated_at(customer_client, bought):
    before = bought.updated_at
    customer_client.post(create_url(bought), {"rating": 5}, format="json")
    bought.refresh_from_db()
    assert bought.updated_at == before


def test_existing_rating_interaction_is_updated_not_duplicated(customer, customer_client, bought):
    """Dữ liệu lệch (đã có dòng rating mà chưa có đánh giá) không gây lỗi 500."""
    old = timezone.now() - timedelta(days=3)
    UserInteractionFactory(user=customer, book=bought, type="rating", value=2, created_at=old)

    response = customer_client.post(create_url(bought), {"rating": 5}, format="json")

    assert response.status_code == 201
    assert ratings(customer, bought) == [5]


# ===== BR11 =====


@pytest.mark.parametrize(
    "status",
    [
        Order.Status.PENDING,
        Order.Status.CONFIRMED,
        Order.Status.SHIPPING,
        Order.Status.CANCELLED,
    ],
)
def test_not_completed_order_cannot_review(customer, customer_client, status):
    b = book()
    purchase(customer, b, status=status)

    response = customer_client.post(create_url(b), {"rating": 5}, format="json")

    assert response.status_code == 400
    assert error_code(response) == "NOT_PURCHASED"
    assert not Review.objects.exists()


def test_never_bought_cannot_review(customer_client):
    b = book()
    response = customer_client.post(create_url(b), {"rating": 5}, format="json")
    assert error_code(response) == "NOT_PURCHASED"


def test_completed_order_of_other_user_does_not_count(customer_client):
    b = book()
    purchase(UserFactory(), b)
    response = customer_client.post(create_url(b), {"rating": 5}, format="json")
    assert error_code(response) == "NOT_PURCHASED"


def test_completed_order_without_this_book_does_not_count(customer, customer_client):
    b = book()
    purchase(customer, book())
    response = customer_client.post(create_url(b), {"rating": 5}, format="json")
    assert error_code(response) == "NOT_PURCHASED"


def test_not_purchased_changes_nothing(
    customer, customer_client, django_capture_on_commit_callbacks
):
    b = book()
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        customer_client.post(create_url(b), {"rating": 5}, format="json")

    assert rating_of(b) == (Decimal("0.0"), 0)
    assert ratings(customer, b) == []
    assert cache.get(user_home_cache_key(customer.id)) == ["cũ"]


def test_second_review_of_same_book_rejected(customer, customer_client, bought):
    assert customer_client.post(create_url(bought), {"rating": 5}, format="json").status_code == 201

    response = customer_client.post(create_url(bought), {"rating": 1}, format="json")

    assert response.status_code == 400
    assert error_code(response) == "ALREADY_REVIEWED"
    assert Review.objects.filter(user=customer).count() == 1
    assert rating_of(bought) == (Decimal("5.0"), 1)
    assert ratings(customer, bought) == [5]


def test_hidden_review_still_counts_as_reviewed(customer, customer_client, bought):
    ReviewFactory(user=customer, book=bought, is_visible=False)
    response = customer_client.post(create_url(bought), {"rating": 5}, format="json")
    assert error_code(response) == "ALREADY_REVIEWED"


def test_two_completed_orders_still_one_review(customer, customer_client, bought):
    purchase(customer, bought)
    customer_client.post(create_url(bought), {"rating": 5}, format="json")
    response = customer_client.post(create_url(bought), {"rating": 5}, format="json")
    assert error_code(response) == "ALREADY_REVIEWED"


# ===== Sách bị ẩn, không tồn tại =====


def test_hidden_book_returns_404(customer, customer_client, bought):
    bought.is_active = False
    bought.save(update_fields=["is_active"])

    response = customer_client.post(create_url(bought), {"rating": 5}, format="json")

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"
    assert not Review.objects.exists()
    assert ratings(customer, bought) == []


def test_unknown_book_returns_404(customer_client):
    response = customer_client.post("/api/books/khong-co/reviews", {"rating": 5}, format="json")
    assert response.status_code == 404


# ===== Dữ liệu sai =====


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"rating": None},
        {"rating": 0},
        {"rating": 6},
        {"rating": -1},
        {"rating": 4.5},
        {"rating": True},
        {"rating": "a"},
        {"rating": "4.5"},
        {"rating": 5, "comment": "a" * 2001},
        {"rating": 5, "comment": ["x"]},
    ],
)
def test_invalid_body(customer_client, bought, body):
    response = customer_client.post(create_url(bought), body, format="json")

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert not Review.objects.exists()


def test_invalid_rating_message_in_vietnamese(customer_client, bought):
    response = customer_client.post(create_url(bought), {"rating": 9}, format="json")
    assert response.json()["error"]["details"] == {"rating": ["Số sao phải từ 1 đến 5."]}


def test_is_visible_in_body_is_ignored(customer_client, bought):
    customer_client.post(create_url(bought), {"rating": 5, "is_visible": False}, format="json")
    assert Review.objects.get().is_visible is True
