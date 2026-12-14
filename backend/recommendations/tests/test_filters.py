import pytest

from accounts.factories import UserFactory
from catalog.factories import AuthorFactory, BookFactory
from interactions.factories import UserInteractionFactory
from recommendations.filters import filter_recommendable, purchased_book_ids

pytestmark = pytest.mark.django_db


def ids(books):
    return [b.id for b in books]


def test_keeps_ranking_order_and_limit():
    books = [BookFactory() for _ in range(5)]
    ranked = ids(reversed(books))
    assert filter_recommendable(ranked, limit=3) == ranked[:3]
    assert filter_recommendable(ranked, limit=0) == []
    assert filter_recommendable([], limit=3) == []


def test_removes_hidden_out_of_stock_and_excluded():
    ok, hidden, empty, excluded = (
        BookFactory(),
        BookFactory(is_active=False),
        BookFactory(stock=0),
        BookFactory(),
    )
    ranked = ids([hidden, empty, excluded, ok])
    assert filter_recommendable(ranked, limit=10, exclude_ids={excluded.id}) == [ok.id]


def test_removes_purchased_books_for_customer_only():
    customer = UserFactory()
    bought, other = BookFactory(), BookFactory()
    UserInteractionFactory(user=customer, book=bought, type="purchase")
    # Chỉ xem, đưa vào giỏ thì vẫn được gợi ý
    UserInteractionFactory(user=customer, book=other, type="cart")

    ranked = ids([bought, other])
    assert filter_recommendable(ranked, limit=10, user=customer) == [other.id]
    assert filter_recommendable(ranked, limit=10, user=UserFactory()) == ranked
    assert filter_recommendable(ranked, limit=10, user=None) == ranked
    assert purchased_book_ids(customer) == {bought.id}


def test_at_most_three_books_per_author():
    author, co_author = AuthorFactory(), AuthorFactory()
    by_author = [BookFactory(authors=[author]) for _ in range(4)]
    # Sách hai tác giả tính cho cả hai
    joint = BookFactory(authors=[author, co_author])
    by_co_author = [BookFactory(authors=[co_author]) for _ in range(3)]
    no_author = BookFactory()

    ranked = ids(by_author) + [joint.id] + ids(by_co_author) + [no_author.id]
    result = filter_recommendable(ranked, limit=20)
    assert result == ids(by_author[:3]) + ids(by_co_author) + [no_author.id]

    # Tắt giới hạn thì giữ tất cả
    assert filter_recommendable(ranked, limit=20, limit_per_author=False) == ranked


def test_author_limit_counts_only_kept_books():
    author = AuthorFactory()
    hidden = BookFactory(authors=[author], is_active=False)
    books = [BookFactory(authors=[author]) for _ in range(3)]
    assert filter_recommendable([hidden.id, *ids(books)], limit=10) == ids(books)


def test_author_limit_from_settings(settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "MAX_BOOKS_PER_AUTHOR": 1}
    author = AuthorFactory()
    books = [BookFactory(authors=[author]) for _ in range(3)]
    assert filter_recommendable(ids(books), limit=10) == [books[0].id]


def test_duplicates_removed():
    book = BookFactory()
    assert filter_recommendable([book.id, book.id], limit=5) == [book.id]
