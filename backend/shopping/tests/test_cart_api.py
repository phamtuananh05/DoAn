"""GET /api/cart, POST /api/cart/items, PATCH/DELETE /api/cart/items/{book_id}."""

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.factories import UserFactory
from accounts.tests.helpers import error_code
from catalog.factories import AuthorFactory, BookFactory
from recommendations.services import user_home_cache_key
from shopping.factories import CartItemFactory
from shopping.tests.helpers import cart_quantities, interactions

pytestmark = pytest.mark.django_db

CART = "/api/cart"
ITEMS = "/api/cart/items"


def item_url(book_id):
    return f"/api/cart/items/{book_id}"


# ===== Quyền =====


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", CART),
        ("post", ITEMS),
        ("patch", item_url(1)),
        ("delete", item_url(1)),
        ("post", "/api/cart/merge"),
    ],
)
def test_requires_login(client, method, path):
    response = getattr(client, method)(path, {})
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", CART),
        ("post", ITEMS),
        ("patch", item_url(1)),
        ("delete", item_url(1)),
        ("post", "/api/cart/merge"),
    ],
)
def test_admin_forbidden(admin_client, method, path):
    response = getattr(admin_client, method)(path, {"book_id": 1, "quantity": 1, "items": []})
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"


# ===== Xem giỏ =====


def test_empty_cart(customer_client):
    assert customer_client.get(CART).json() == {"items": [], "subtotal": 0}


def test_cart_format_and_subtotal(customer, customer_client):
    author = AuthorFactory(name="Dale Carnegie")
    b1 = BookFactory(price=86000, stock=24, authors=[author])
    b2 = BookFactory(price=50000, stock=3)
    CartItemFactory(user=customer, book=b1, quantity=2)
    CartItemFactory(user=customer, book=b2, quantity=1)

    data = customer_client.get(CART).json()

    assert data["subtotal"] == 86000 * 2 + 50000
    assert isinstance(data["subtotal"], int)
    line = next(i for i in data["items"] if i["book"]["id"] == b1.id)
    assert set(line) == {"book", "quantity", "line_total", "is_available", "stock"}
    assert line["quantity"] == 2
    assert line["line_total"] == 172000
    assert isinstance(line["line_total"], int)
    assert line["is_available"] is True
    assert line["stock"] == 24
    # Sách dùng định dạng chung (BookListSerializer)
    assert line["book"]["authors"] == [{"id": author.id, "name": "Dale Carnegie"}]
    assert line["book"]["price"] == 86000


def test_cart_newest_first(customer, customer_client):
    first = CartItemFactory(user=customer).book
    second = CartItemFactory(user=customer).book

    ids = [i["book"]["id"] for i in customer_client.get(CART).json()["items"]]

    assert ids == [second.id, first.id]


def test_hidden_book_shown_unavailable_and_excluded_from_subtotal(customer, customer_client):
    visible = BookFactory(price=100000)
    hidden = BookFactory(price=70000, is_active=False)
    CartItemFactory(user=customer, book=visible, quantity=1)
    CartItemFactory(user=customer, book=hidden, quantity=2)

    data = customer_client.get(CART).json()

    hidden_line = next(i for i in data["items"] if i["book"]["id"] == hidden.id)
    assert hidden_line["is_available"] is False
    assert hidden_line["line_total"] == 140000
    assert data["subtotal"] == 100000


def test_stock_is_current(customer, customer_client):
    book = BookFactory(stock=10)
    CartItemFactory(user=customer, book=book, quantity=5)
    book.stock = 2
    book.save()

    line = customer_client.get(CART).json()["items"][0]

    assert line["stock"] == 2
    assert line["quantity"] == 5


def test_only_own_cart(customer_client):
    CartItemFactory(user=UserFactory())
    assert customer_client.get(CART).json()["items"] == []


def test_cart_query_count_independent_of_size(customer, customer_client):
    def fill(n):
        for _ in range(n):
            CartItemFactory(user=customer, book=BookFactory(authors=[AuthorFactory()]))

    fill(2)
    with CaptureQueriesContext(connection) as few:
        customer_client.get(CART)
    fill(8)
    with CaptureQueriesContext(connection) as many:
        response = customer_client.get(CART)

    assert len(response.json()["items"]) == 10
    assert len(many) == len(few)


def test_cart_query_count_exact(customer, customer_client, django_assert_num_queries):
    for _ in range(3):
        CartItemFactory(user=customer, book=BookFactory(authors=[AuthorFactory()]))
    # 1: người dùng (xác thực), 2: giỏ kèm sách, 3: prefetch tác giả
    with django_assert_num_queries(3):
        customer_client.get(CART)


# ===== Thêm sách =====


def test_add_new_book(customer, customer_client):
    book = BookFactory(stock=10, price=86000)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 2})

    assert response.status_code == 201
    assert response.json()["items"][0]["quantity"] == 2
    assert response.json()["subtotal"] == 172000
    assert cart_quantities(customer) == {book.id: 2}
    assert interactions(customer, "cart") == [book.id]


def test_add_existing_book_accumulates_without_new_interaction(customer, customer_client):
    book = BookFactory(stock=10)
    customer_client.post(ITEMS, {"book_id": book.id, "quantity": 2})

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 3})

    assert response.status_code == 200
    assert cart_quantities(customer) == {book.id: 5}
    # Cộng dồn không ghi thêm hành vi cart
    assert interactions(customer, "cart") == [book.id]


def test_add_up_to_stock_allowed(customer, customer_client):
    book = BookFactory(stock=5)
    CartItemFactory(user=customer, book=book, quantity=3)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 2})

    assert response.status_code == 200
    assert cart_quantities(customer) == {book.id: 5}


def test_add_exceeding_stock_rejected(customer, customer_client):
    book = BookFactory(stock=5)
    CartItemFactory(user=customer, book=book, quantity=3)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 4})

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "OUT_OF_STOCK"
    assert error["details"] == {"book_id": book.id, "available": 5, "in_cart": 3}
    # Không tự cắt, giỏ giữ nguyên
    assert cart_quantities(customer) == {book.id: 3}


def test_add_new_book_exceeding_stock(customer, customer_client):
    book = BookFactory(stock=2)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 3})

    assert error_code(response) == "OUT_OF_STOCK"
    assert response.json()["error"]["details"] == {"book_id": book.id, "available": 2, "in_cart": 0}
    assert cart_quantities(customer) == {}
    assert interactions(customer, "cart") == []


def test_add_sold_out_book(customer, customer_client):
    book = BookFactory(stock=0)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 1})

    assert error_code(response) == "OUT_OF_STOCK"
    assert response.json()["error"]["details"]["available"] == 0


def test_add_hidden_book(customer, customer_client):
    book = BookFactory(is_active=False)

    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 1})

    assert response.status_code == 400
    assert error_code(response) == "BOOK_UNAVAILABLE"
    assert cart_quantities(customer) == {}


def test_add_unknown_book(customer_client):
    response = customer_client.post(ITEMS, {"book_id": 999999, "quantity": 1})

    assert error_code(response) == "VALIDATION_ERROR"
    assert "book_id" in response.json()["error"]["details"]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"book_id": 1, "quantity": 0}, "quantity"),
        ({"book_id": 1, "quantity": -2}, "quantity"),
        ({"book_id": 1, "quantity": "abc"}, "quantity"),
        ({"book_id": 1, "quantity": 1.5}, "quantity"),
        ({"book_id": 1, "quantity": True}, "quantity"),
        ({"book_id": 1}, "quantity"),
        ({"quantity": 1}, "book_id"),
        ({"book_id": "x", "quantity": 1}, "book_id"),
        ({"book_id": 0, "quantity": 1}, "book_id"),
    ],
)
def test_add_invalid_body(customer_client, body, field):
    response = customer_client.post(ITEMS, body)

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert field in response.json()["error"]["details"]


def test_add_huge_quantity_rejected(customer_client):
    book = BookFactory(stock=5)
    response = customer_client.post(ITEMS, {"book_id": book.id, "quantity": 10**12})
    assert error_code(response) == "VALIDATION_ERROR"


def test_add_does_not_invalidate_recommendations(customer, customer_client):
    cache.set(user_home_cache_key(customer.id), [1])
    customer_client.post(ITEMS, {"book_id": BookFactory().id, "quantity": 1})
    assert cache.get(user_home_cache_key(customer.id)) == [1]


# ===== Sửa số lượng =====


def test_update_sets_quantity(customer, customer_client):
    book = BookFactory(stock=10)
    CartItemFactory(user=customer, book=book, quantity=2)

    response = customer_client.patch(item_url(book.id), {"quantity": 7})

    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 7
    assert cart_quantities(customer) == {book.id: 7}
    assert interactions(customer, "cart") == []


def test_update_exceeding_stock(customer, customer_client):
    book = BookFactory(stock=4)
    CartItemFactory(user=customer, book=book, quantity=2)

    response = customer_client.patch(item_url(book.id), {"quantity": 5})

    assert error_code(response) == "OUT_OF_STOCK"
    assert response.json()["error"]["details"] == {"book_id": book.id, "available": 4, "in_cart": 2}
    assert cart_quantities(customer) == {book.id: 2}


@pytest.mark.parametrize("quantity", [0, -1, "x"])
def test_update_invalid_quantity(customer, customer_client, quantity):
    book = BookFactory()
    CartItemFactory(user=customer, book=book, quantity=2)

    response = customer_client.patch(item_url(book.id), {"quantity": quantity})

    assert error_code(response) == "VALIDATION_ERROR"
    assert cart_quantities(customer) == {book.id: 2}


def test_update_book_not_in_cart(customer_client):
    book = BookFactory()
    response = customer_client.patch(item_url(book.id), {"quantity": 1})
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_update_other_users_line_not_found(customer_client):
    item = CartItemFactory(user=UserFactory(), quantity=1)
    response = customer_client.patch(item_url(item.book_id), {"quantity": 2})
    assert response.status_code == 404
    item.refresh_from_db()
    assert item.quantity == 1


def test_update_hidden_book(customer, customer_client):
    book = BookFactory(is_active=False)
    CartItemFactory(user=customer, book=book, quantity=1)

    response = customer_client.patch(item_url(book.id), {"quantity": 2})

    assert error_code(response) == "BOOK_UNAVAILABLE"


def test_update_huge_book_id_not_found(customer_client):
    response = customer_client.patch(item_url(10**30), {"quantity": 1})
    assert response.status_code == 404


# ===== Xóa =====


def test_delete_line(customer, customer_client):
    keep = CartItemFactory(user=customer).book
    remove = CartItemFactory(user=customer).book

    response = customer_client.delete(item_url(remove.id))

    assert response.status_code == 204
    assert list(cart_quantities(customer)) == [keep.id]


def test_delete_missing_is_idempotent(customer_client):
    book = BookFactory()
    assert customer_client.delete(item_url(book.id)).status_code == 204
    assert customer_client.delete(item_url(999999)).status_code == 204


def test_delete_does_not_touch_other_users(customer_client):
    other = UserFactory()
    item = CartItemFactory(user=other)

    customer_client.delete(item_url(item.book_id))

    assert cart_quantities(other) == {item.book_id: 1}
