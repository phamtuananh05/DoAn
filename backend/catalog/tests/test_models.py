import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError

from accounts.factories import UserPreferredCategoryFactory
from accounts.models import UserPreferredCategory
from catalog.factories import (
    AuthorFactory,
    BookAuthorFactory,
    BookCategoryFactory,
    BookFactory,
    CategoryFactory,
    PublisherFactory,
)
from catalog.models import Book, BookAuthor, BookCategory, Category

pytestmark = pytest.mark.django_db


# ----- Ràng buộc UNIQUE -----


def test_category_name_unique():
    CategoryFactory(name="Văn học")
    with pytest.raises(IntegrityError):
        CategoryFactory(name="Văn học")


def test_category_slug_unique():
    CategoryFactory(slug="van-hoc")
    with pytest.raises(IntegrityError):
        CategoryFactory(slug="van-hoc")


def test_publisher_name_unique():
    PublisherFactory(name="NXB Trẻ")
    with pytest.raises(IntegrityError):
        PublisherFactory(name="NXB Trẻ")


def test_author_name_not_unique():
    AuthorFactory(name="Nguyễn Nhật Ánh")
    AuthorFactory(name="Nguyễn Nhật Ánh")


def test_book_slug_unique():
    BookFactory(slug="dac-nhan-tam")
    with pytest.raises(IntegrityError):
        BookFactory(slug="dac-nhan-tam")


def test_book_author_unique():
    link = BookAuthorFactory()
    with pytest.raises(IntegrityError):
        BookAuthor.objects.create(book=link.book, author=link.author, position=1)


def test_book_author_position_unique():
    link = BookAuthorFactory()
    with pytest.raises(IntegrityError):
        BookAuthor.objects.create(book=link.book, author=AuthorFactory(), position=link.position)


def test_book_author_factory_appends_position():
    book = BookFactory()
    first = BookAuthorFactory(book=book)
    second = BookAuthorFactory(book=book)
    assert (first.position, second.position) == (0, 1)


def test_book_category_unique():
    link = BookCategoryFactory()
    with pytest.raises(IntegrityError):
        BookCategory.objects.create(book=link.book, category=link.category)


# ----- Ràng buộc CHECK, NOT NULL, mặc định -----


def test_book_price_not_negative():
    with pytest.raises(IntegrityError):
        BookFactory(price=-1)


def test_book_stock_not_negative():
    with pytest.raises(IntegrityError):
        BookFactory(stock=-1)


def test_book_publisher_required():
    with pytest.raises(IntegrityError):
        BookFactory(publisher=None)


def test_book_defaults():
    book = BookFactory()
    assert book.is_active is True
    assert book.sold_count == 0
    assert book.avg_rating == 0
    assert book.rating_count == 0
    assert not book.cover_image
    assert book.created_at is not None
    assert book.updated_at is not None


def test_book_authors_and_categories():
    authors = AuthorFactory.create_batch(2)
    category = CategoryFactory()
    book = BookFactory(authors=authors, categories=[category])
    assert [link.author for link in book.bookauthor_set.all()] == authors
    assert list(book.categories.all()) == [category]
    assert list(category.books.all()) == [book]


# ----- Quy tắc xóa (02-database.md mục 6) -----


def test_delete_author_with_books_is_protected():
    author = AuthorFactory()
    BookFactory(authors=[author])
    with pytest.raises(ProtectedError):
        author.delete()


def test_delete_author_without_books():
    author = AuthorFactory()
    author.delete()


def test_delete_category_with_books_is_protected():
    category = CategoryFactory()
    BookFactory(categories=[category])
    with pytest.raises(ProtectedError):
        category.delete()


def test_delete_category_only_preferred_cascades_preferences():
    pref = UserPreferredCategoryFactory()
    pref.category.delete()
    assert not UserPreferredCategory.objects.exists()
    assert not Category.objects.exists()


def test_delete_publisher_with_books_is_protected():
    book = BookFactory()
    with pytest.raises(ProtectedError):
        book.publisher.delete()


def test_delete_book_cascades_join_rows():
    author = AuthorFactory()
    category = CategoryFactory()
    book = BookFactory(authors=[author], categories=[category])
    book.delete()
    assert not BookAuthor.objects.exists()
    assert not BookCategory.objects.exists()
    # Tác giả, thể loại vẫn còn
    author.refresh_from_db()
    category.refresh_from_db()
    assert not Book.objects.exists()
