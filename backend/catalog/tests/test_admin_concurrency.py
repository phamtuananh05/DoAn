"""Quản trị danh mục chạy đồng thời với thao tác khác: không lỗi 500, dữ liệu nhất quán.

Dùng DB thật với nhiều kết nối (transaction=True), mỗi luồng một kết nối riêng.
"""

import pytest

from accounts.factories import UserFactory
from catalog import services
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Author, Book, BookAuthor, Category
from orders import services as order_services
from orders.models import Order
from orders.tests.helpers import ORDER_BODY, fill_cart, stock_of
from orders.tests.test_concurrency import run_each
from shopping.tests.test_concurrency import run_concurrently

pytestmark = pytest.mark.django_db(transaction=True)


def book_data(author, category, publisher, title="Sách mới"):
    return {
        "title": title,
        "description": "Mô tả",
        "price": 50000,
        "stock": 5,
        "publisher_id": publisher.id,
        "author_ids": [author.id],
        "category_ids": [category.id],
    }


@pytest.mark.parametrize("attempt", range(3))
def test_delete_author_while_adding_book(attempt):
    author, category, publisher = AuthorFactory(), CategoryFactory(), PublisherFactory()

    errors = run_each(
        [
            lambda: services.create_book(book_data(author, category, publisher)),
            lambda: services.delete_taxonomy(Author, author.id),
        ]
    )

    # Bên nào chạy trước thì thắng; bên sau nhận lỗi nghiệp vụ, không có lỗi 500
    assert len(errors) == 1
    assert errors[0].error_code in {"IN_USE", "VALIDATION_ERROR"}, errors
    if errors[0].error_code == "IN_USE":
        assert BookAuthor.objects.filter(author=author).count() == 1
    else:
        assert not Author.objects.filter(pk=author.pk).exists()
        assert Book.objects.count() == 0


def test_delete_category_while_editing_book():
    author, publisher = AuthorFactory(), PublisherFactory()
    old, new = CategoryFactory(), CategoryFactory()
    book = BookFactory(authors=[author], categories=[old], publisher=publisher)

    errors = run_each(
        [
            lambda: services.update_book(book.id, {"category_ids": [new.id]}),
            lambda: services.delete_taxonomy(Category, new.id),
        ]
    )

    assert len(errors) <= 1
    assert all(e.error_code in {"IN_USE", "VALIDATION_ERROR"} for e in errors), errors
    # Sách luôn có thể loại hợp lệ
    assert book.categories.exists()


def test_same_title_created_concurrently_gets_distinct_slugs():
    author, category, publisher = AuthorFactory(), CategoryFactory(), PublisherFactory()

    errors = run_concurrently(
        lambda: services.create_book(book_data(author, category, publisher, "Trùng tên")),
        times=3,
    )

    assert errors == []
    slugs = sorted(Book.objects.values_list("slug", flat=True))
    assert slugs == ["trung-ten", "trung-ten-2", "trung-ten-3"]


def test_edit_book_while_orders_are_placed_keeps_stock():
    """Sửa sách không gửi stock thì không ghi đè tồn kho đã bị đơn hàng trừ."""
    book = BookFactory(stock=10)
    users = [UserFactory() for _ in range(3)]
    for user in users:
        fill_cart(user, (book, 2))
    body = {key: ORDER_BODY[key] for key in ("recipient_name", "recipient_phone")}
    body["shipping_address"] = ORDER_BODY["shipping_address"]

    calls = [lambda u=u: order_services.place_order(u, **body) for u in users]
    calls.append(lambda: services.update_book(book.id, {"title": "Tên mới", "price": 70000}))
    errors = run_each(calls)

    assert errors == []
    assert Order.objects.count() == 3
    assert stock_of(book) == 4
    book.refresh_from_db()
    assert (book.title, int(book.price)) == ("Tên mới", 70000)
