"""GET /api/books/{slug}: chi tiết, trường cá nhân, ghi view."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from accounts.tests.helpers import error_code
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order
from reviews.factories import ReviewFactory
from shopping.factories import WishlistFactory

pytestmark = pytest.mark.django_db


def url(book):
    return f"/api/books/{book.slug}"


def views_of(user, book):
    return UserInteraction.objects.filter(user=user, book=book, type="view").count()


@pytest.fixture
def book():
    return BookFactory(title="Đắc Nhân Tâm", slug="dac-nhan-tam")


# ===== Sách bị ẩn, không tồn tại =====


def test_hidden_book_returns_404(client):
    hidden = BookFactory(is_active=False)

    response = client.get(url(hidden))

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_unknown_slug_returns_404(client):
    response = client.get("/api/books/khong-ton-tai")
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_hidden_book_does_not_record_view(customer, customer_client):
    hidden = BookFactory(is_active=False)

    assert customer_client.get(url(hidden)).status_code == 404
    assert views_of(customer, hidden) == 0


# ===== Dữ liệu trả về =====


def test_detail_fields(client):
    publisher = PublisherFactory(name="NXB Tổng hợp")
    c1 = CategoryFactory(name="Tâm lý học", slug="tam-ly-hoc")
    c2 = CategoryFactory(name="Kỹ năng sống", slug="ky-nang-song")
    author = AuthorFactory(name="Dale Carnegie")
    book = BookFactory(
        title="Đắc Nhân Tâm",
        slug="dac-nhan-tam",
        description="Mô tả dài.",
        price=86000,
        publisher=publisher,
        publish_year=2020,
        pages=320,
        avg_rating=Decimal("4.5"),
        authors=[author],
        categories=[c1, c2],
    )

    data = client.get(url(book)).json()

    assert data["id"] == book.id
    assert data["title"] == "Đắc Nhân Tâm"
    assert data["authors"] == [{"id": author.id, "name": "Dale Carnegie"}]
    assert data["price"] == 86000
    assert data["avg_rating"] == 4.5
    assert data["description"] == "Mô tả dài."
    assert data["publisher"] == {"id": publisher.id, "name": "NXB Tổng hợp"}
    assert data["categories"] == [
        {"id": c2.id, "name": "Kỹ năng sống", "slug": "ky-nang-song"},
        {"id": c1.id, "name": "Tâm lý học", "slug": "tam-ly-hoc"},
    ]
    assert data["publish_year"] == 2020
    assert data["pages"] == 320
    assert data["cover_image"] is None


def test_guest_gets_default_personal_fields_and_no_view(client, book):
    data = client.get(url(book)).json()

    assert data["is_in_wishlist"] is False
    assert data["can_review"] is False
    assert data["my_review"] is None
    assert UserInteraction.objects.count() == 0


# ===== Ghi view =====


def test_customer_view_recorded(customer, customer_client, book):
    assert customer_client.get(url(book)).status_code == 200

    row = UserInteraction.objects.get()
    assert (row.user_id, row.book_id, row.type, row.value) == (customer.id, book.id, "view", None)
    assert row.is_simulated is False


def test_two_consecutive_views_record_one_row(customer, customer_client, book):
    customer_client.get(url(book))
    customer_client.get(url(book))

    assert views_of(customer, book) == 1


def test_view_recorded_again_after_dedup_window(customer, customer_client, book):
    old = UserInteractionFactory(user=customer, book=book, type="view")
    old.created_at = timezone.now() - timedelta(minutes=31)
    old.save()

    customer_client.get(url(book))

    assert views_of(customer, book) == 2


def test_dedup_window_read_from_settings(customer, customer_client, book, settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "VIEW_DEDUP_MINUTES": 10}
    old = UserInteractionFactory(user=customer, book=book, type="view")
    old.created_at = timezone.now() - timedelta(minutes=11)
    old.save()

    customer_client.get(url(book))

    assert views_of(customer, book) == 2


def test_views_of_different_books_counted_separately(customer, customer_client, book):
    other = BookFactory()

    customer_client.get(url(book))
    customer_client.get(url(other))

    assert views_of(customer, book) == 1
    assert views_of(customer, other) == 1


def test_admin_view_not_recorded(admin_client, book):
    assert admin_client.get(url(book)).status_code == 200
    assert UserInteraction.objects.count() == 0


def test_view_does_not_invalidate_recommendation_cache(customer, customer_client, book):
    from django.core.cache import cache

    cache.set(f"rec:user:{customer.id}:home", [1, 2])
    customer_client.get(url(book))
    assert cache.get(f"rec:user:{customer.id}:home") == [1, 2]


# ===== Trường cá nhân =====


def test_is_in_wishlist(customer, customer_client, book):
    assert customer_client.get(url(book)).json()["is_in_wishlist"] is False

    WishlistFactory(user=customer, book=book)
    assert customer_client.get(url(book)).json()["is_in_wishlist"] is True


def test_wishlist_of_other_user_not_counted(customer_client, book):
    WishlistFactory(book=book)
    assert customer_client.get(url(book)).json()["is_in_wishlist"] is False


def _order_with(user, book, status):
    OrderItemFactory(order=OrderFactory(user=user, status=status), book=book)


def test_can_review_with_completed_order(customer, customer_client, book):
    _order_with(customer, book, Order.Status.COMPLETED)

    data = customer_client.get(url(book)).json()

    assert data["can_review"] is True
    assert data["my_review"] is None


@pytest.mark.parametrize(
    "status",
    [Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.SHIPPING, Order.Status.CANCELLED],
)
def test_cannot_review_without_completed_order(customer, customer_client, book, status):
    _order_with(customer, book, status)
    assert customer_client.get(url(book)).json()["can_review"] is False


def test_cannot_review_other_book_in_completed_order(customer, customer_client, book):
    _order_with(customer, BookFactory(), Order.Status.COMPLETED)
    assert customer_client.get(url(book)).json()["can_review"] is False


def test_cannot_review_when_other_user_completed(customer_client, book):
    _order_with(OrderFactory().user, book, Order.Status.COMPLETED)
    assert customer_client.get(url(book)).json()["can_review"] is False


def test_already_reviewed_returns_my_review(customer, customer_client, book):
    _order_with(customer, book, Order.Status.COMPLETED)
    review = ReviewFactory(user=customer, book=book, rating=4, comment="Hay")

    data = customer_client.get(url(book)).json()

    assert data["can_review"] is False
    assert data["my_review"]["id"] == review.id
    assert data["my_review"]["rating"] == 4
    assert data["my_review"]["comment"] == "Hay"
    assert data["my_review"]["is_visible"] is True
    assert set(data["my_review"]) == {
        "id",
        "rating",
        "comment",
        "is_visible",
        "created_at",
        "updated_at",
    }


def test_my_review_returned_when_hidden_by_admin(customer, customer_client, book):
    _order_with(customer, book, Order.Status.COMPLETED)
    review = ReviewFactory(user=customer, book=book, is_visible=False)

    data = customer_client.get(url(book)).json()

    assert data["my_review"]["id"] == review.id
    assert data["my_review"]["is_visible"] is False
    assert data["can_review"] is False


def test_review_of_other_user_not_my_review(customer_client, book):
    ReviewFactory(book=book)
    assert customer_client.get(url(book)).json()["my_review"] is None


# ===== Xác thực trên API công khai =====


def test_invalid_token_returns_token_invalid(book):
    from rest_framework.test import APIClient

    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer rac")

    response = client.get(url(book))

    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def test_locked_account_returns_account_locked(customer, book):
    client = auth_client(customer)
    customer.is_active = False
    customer.save()

    response = client.get(url(book))

    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert UserInteraction.objects.count() == 0
