"""recalculate_all_book_stats: tính lại trường tính sẵn của mọi sách (B13)."""

from datetime import timedelta
from decimal import Decimal

import pytest

from catalog.factories import BookFactory
from catalog.models import Book
from catalog.services import recalculate_all_book_stats
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order
from reviews.factories import ReviewFactory
from reviews.services import recalculate_book_rating

pytestmark = pytest.mark.django_db


def _stats(book):
    book.refresh_from_db()
    return book.sold_count, book.avg_rating, book.rating_count


def test_counts_only_completed_orders_and_visible_reviews():
    book = BookFactory()
    completed = OrderFactory(status=Order.Status.COMPLETED)
    OrderItemFactory(order=completed, book=book, quantity=2)
    OrderItemFactory(order=OrderFactory(status=Order.Status.COMPLETED), book=book, quantity=1)
    for status in (Order.Status.PENDING, Order.Status.SHIPPING, Order.Status.CANCELLED):
        OrderItemFactory(order=OrderFactory(status=status), book=book, quantity=5)
    ReviewFactory(book=book, rating=5)
    ReviewFactory(book=book, rating=4)
    ReviewFactory(book=book, rating=4)
    ReviewFactory(book=book, rating=1, is_visible=False)

    assert recalculate_all_book_stats() == 1

    # (5 + 4 + 4) / 3 = 4.333 → 4.3
    assert _stats(book) == (3, Decimal("4.3"), 3)


def test_book_without_data_resets_to_zero():
    book = BookFactory(sold_count=12, avg_rating=Decimal("4.8"), rating_count=9)
    recalculate_all_book_stats()
    assert _stats(book) == (0, Decimal("0.0"), 0)


def test_rounding_matches_single_book_recalculation():
    books = [BookFactory() for _ in range(4)]
    for book, ratings in zip(books, ([5, 4], [4, 4, 5, 4], [1, 2, 2], [3]), strict=True):
        for rating in ratings:
            ReviewFactory(book=book, rating=rating)

    recalculate_all_book_stats()
    bulk = [_stats(book)[1:] for book in books]
    single = [recalculate_book_rating(book.id) for book in books]

    assert bulk == single
    assert bulk[0] == (Decimal("4.5"), 2)
    assert bulk[1] == (Decimal("4.3"), 4)  # 4.25 làm tròn lên


def test_does_not_touch_updated_at_or_stock():
    book = BookFactory(stock=17)
    past = book.updated_at - timedelta(days=3)
    Book.objects.filter(pk=book.pk).update(updated_at=past)
    ReviewFactory(book=book, rating=5)

    recalculate_all_book_stats()

    book.refresh_from_db()
    assert book.updated_at == past
    assert book.stock == 17
    assert book.rating_count == 1


def test_hidden_books_are_recalculated_too():
    book = BookFactory(is_active=False, rating_count=3, avg_rating=Decimal("2.0"))
    ReviewFactory(book=book, rating=5)
    recalculate_all_book_stats()
    assert _stats(book) == (0, Decimal("5.0"), 1)
