"""Đánh giá đồng thời: điểm sách không bị sai, mỗi sách một đánh giá, không deadlock.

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
from shopping.tests.test_concurrency import run_concurrently

pytestmark = pytest.mark.django_db(transaction=True)


def test_many_customers_review_same_book_at_once():
    b = book()
    values = [5, 4, 3, 5, 2]
    users = [UserFactory() for _ in values]
    for user in users:
        purchase(user, b)

    errors = run_each(
        [
            (lambda u=user, v=value: services.create_review(u, b.id, rating=v, comment=""))
            for user, value in zip(users, values, strict=True)
        ]
    )

    assert errors == []
    expected = (Decimal(sum(values)) / len(values)).quantize(Decimal("0.1"), ROUND_HALF_UP)
    assert rating_of(b) == (expected, len(values))


def test_same_customer_double_submit_creates_one_review():
    b = book()
    user = UserFactory()
    purchase(user, b)

    errors = run_concurrently(
        lambda: services.create_review(user, b.id, rating=5, comment=""), times=2
    )

    assert [e.error_code for e in errors] == ["ALREADY_REVIEWED"]
    assert Review.objects.filter(user=user, book=b).count() == 1
    assert rating_of(b) == (Decimal("5.0"), 1)


def test_edit_and_create_at_once_keep_score_right():
    b = book()
    editor, newcomer = UserFactory(), UserFactory()
    purchase(newcomer, b)
    review = ReviewFactory(user=editor, book=b, rating=1)
    services.recalculate_book_rating(b.id)

    errors = run_each(
        [
            lambda: services.update_review(editor, review.id, {"rating": 5}),
            lambda: services.create_review(newcomer, b.id, rating=4, comment=""),
        ]
    )

    assert errors == []
    assert rating_of(b) == (Decimal("4.5"), 2)


def test_review_while_placing_order_no_deadlock():
    """Đánh giá (users → books) chạy song song với đặt hàng chứa cùng sách (users → books)."""
    a, c = book(stock=10), book(stock=10)
    reviewer = UserFactory()
    purchase(reviewer, a, c)
    buyers = [UserFactory() for _ in range(3)]
    for buyer in buyers:
        fill_cart(buyer, (c, 1), (a, 1))

    calls = [
        lambda: services.create_review(reviewer, a.id, rating=5, comment=""),
        lambda: services.create_review(reviewer, c.id, rating=3, comment=""),
    ]
    calls += [(lambda u=buyer: order_services.place_order(u, **BODY)) for buyer in buyers]
    errors = run_each(calls)

    assert errors == []
    assert rating_of(a) == (Decimal("5.0"), 1)
    assert rating_of(c) == (Decimal("3.0"), 1)
