"""recalculate_book_rating: hàm dùng chung cho B08 và B09 (ẩn, hiện đánh giá)."""

from decimal import Decimal

import pytest

from reviews.factories import ReviewFactory
from reviews.models import Review
from reviews.services import recalculate_book_rating
from reviews.tests.helpers import book, rating_of

pytestmark = pytest.mark.django_db


def test_no_reviews_gives_zero():
    b = book(avg_rating=Decimal("4.5"), rating_count=7)
    assert recalculate_book_rating(b.id) == (Decimal("0.0"), 0)
    assert rating_of(b) == (Decimal("0.0"), 0)


def test_only_visible_reviews_count():
    b = book()
    ReviewFactory(book=b, rating=5)
    ReviewFactory(book=b, rating=3)
    ReviewFactory(book=b, rating=1, is_visible=False)

    recalculate_book_rating(b.id)

    assert rating_of(b) == (Decimal("4.0"), 2)


def test_all_hidden_gives_zero():
    b = book()
    ReviewFactory(book=b, rating=5, is_visible=False)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("0.0"), 0)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ((5, 4, 4, 4), Decimal("4.3")),  # 4.25 → 4.3
        ((5, 5, 4), Decimal("4.7")),  # 4.666...
        ((4, 4, 5), Decimal("4.3")),  # 4.333...
        ((1, 2), Decimal("1.5")),
        ((5,), Decimal("5.0")),
    ],
)
def test_rounding(values, expected):
    b = book()
    for value in values:
        ReviewFactory(book=b, rating=value)
    assert recalculate_book_rating(b.id) == (expected, len(values))


def test_hide_then_show_like_admin_in_b09():
    b = book()
    keep = ReviewFactory(book=b, rating=5)
    hide = ReviewFactory(book=b, rating=1)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("3.0"), 2)

    Review.objects.filter(pk=hide.pk).update(is_visible=False)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("5.0"), 1)

    Review.objects.filter(pk=hide.pk).update(is_visible=True)
    recalculate_book_rating(b.id)
    assert rating_of(b) == (Decimal("3.0"), 2)
    assert keep.pk


def test_other_books_untouched():
    a, other = book(), book(avg_rating=Decimal("3.3"), rating_count=9)
    ReviewFactory(book=a, rating=5)
    recalculate_book_rating(a.id)
    assert rating_of(other) == (Decimal("3.3"), 9)


def test_does_not_touch_updated_at():
    b = book()
    ReviewFactory(book=b, rating=5)
    b.refresh_from_db()
    before = b.updated_at
    recalculate_book_rating(b.id)
    b.refresh_from_db()
    assert b.updated_at == before
