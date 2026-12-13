"""Quản trị viên ẩn, hiện đánh giá đồng thời với khách sửa, tạo đánh giá: không deadlock,
điểm sách đúng với trạng thái cuối.

Dùng DB thật với nhiều kết nối (transaction=True), mỗi luồng một kết nối riêng.
"""

from decimal import ROUND_HALF_UP, Decimal

import pytest

from accounts.factories import UserFactory
from orders import services as order_services
from orders.tests.helpers import fill_cart
from orders.tests.test_concurrency import BODY, run_each
from reviews import services
from reviews.factories import ReviewFactory
from reviews.models import Review
from reviews.tests.helpers import book, purchase, rating_of

pytestmark = pytest.mark.django_db(transaction=True)


def expected_rating(book_id) -> tuple[Decimal, int]:
    values = list(
        Review.objects.filter(book_id=book_id, is_visible=True).values_list("rating", flat=True)
    )
    if not values:
        return Decimal("0.0"), 0
    avg = (Decimal(sum(values)) / len(values)).quantize(Decimal("0.1"), ROUND_HALF_UP)
    return avg, len(values)


@pytest.mark.parametrize("run", range(3))
def test_hide_while_customer_edits_same_review(run):
    b = book()
    review = ReviewFactory(book=b, rating=1)
    ReviewFactory(book=b, rating=5)
    services.recalculate_book_rating(b.id)

    errors = run_each(
        [
            lambda: services.set_review_visibility(review.id, False),
            lambda: services.update_review(review.user, review.id, {"rating": 3}),
        ]
    )

    assert errors == []
    review.refresh_from_db()
    # Khách sửa không bao giờ ghi is_visible: đánh giá vẫn bị ẩn, điểm mới vẫn được lưu
    assert (review.is_visible, review.rating) == (False, 3)
    assert rating_of(b) == (Decimal("5.0"), 1)


def test_toggle_while_others_create_reviews():
    b = book()
    target = ReviewFactory(book=b, rating=1)
    services.recalculate_book_rating(b.id)
    users = [UserFactory() for _ in range(3)]
    for user in users:
        purchase(user, b)

    errors = run_each(
        [
            lambda: services.set_review_visibility(target.id, False),
            *[
                (lambda u=user: services.create_review(u, b.id, rating=4, comment=""))
                for user in users
            ],
        ]
    )

    assert errors == []
    assert rating_of(b) == expected_rating(b.id) == (Decimal("4.0"), 3)


def test_hide_while_orders_placed_no_deadlock():
    a, b = book(stock=10), book(stock=10)
    review = ReviewFactory(book=b, rating=2)
    services.recalculate_book_rating(b.id)
    buyers = [UserFactory() for _ in range(3)]
    for user in buyers:
        fill_cart(user, (b, 1), (a, 1))

    errors = run_each(
        [
            lambda: services.set_review_visibility(review.id, False),
            *[(lambda u=user: order_services.place_order(u, **BODY)) for user in buyers],
        ]
    )

    assert errors == []
    assert rating_of(b) == (Decimal("0.0"), 0)
