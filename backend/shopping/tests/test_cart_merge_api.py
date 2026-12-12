"""POST /api/cart/merge."""

import pytest

from accounts.tests.helpers import error_code
from catalog.factories import BookFactory
from shopping.factories import CartItemFactory
from shopping.tests.helpers import cart_quantities, interactions

pytestmark = pytest.mark.django_db

URL = "/api/cart/merge"


def merge(client, *pairs):
    return client.post(URL, {"items": [{"book_id": b, "quantity": q} for b, q in pairs]})


def test_merge_into_empty_cart(customer, customer_client):
    b1, b2 = BookFactory(stock=10), BookFactory(stock=10)

    response = merge(customer_client, (b1.id, 2), (b2.id, 1))

    assert response.status_code == 200
    assert {i["book"]["id"]: i["quantity"] for i in response.json()["items"]} == {
        b1.id: 2,
        b2.id: 1,
    }
    assert cart_quantities(customer) == {b1.id: 2, b2.id: 1}
    assert interactions(customer, "cart") == sorted([b1.id, b2.id])


@pytest.mark.parametrize(("server", "guest", "expected"), [(2, 5, 5), (5, 2, 5), (3, 3, 3)])
def test_merge_takes_max(customer, customer_client, server, guest, expected):
    book = BookFactory(stock=10)
    CartItemFactory(user=customer, book=book, quantity=server)

    merge(customer_client, (book.id, guest))

    assert cart_quantities(customer) == {book.id: expected}
    # Sách đã có trên server: không ghi thêm hành vi cart
    assert interactions(customer, "cart") == []


def test_merge_clipped_to_stock(customer, customer_client):
    new_book = BookFactory(stock=3)
    existing = BookFactory(stock=4)
    CartItemFactory(user=customer, book=existing, quantity=2)

    merge(customer_client, (new_book.id, 10), (existing.id, 9))

    assert cart_quantities(customer) == {new_book.id: 3, existing.id: 4}


def test_merge_clips_existing_server_quantity_above_stock(customer, customer_client):
    book = BookFactory(stock=10)
    CartItemFactory(user=customer, book=book, quantity=8)
    book.stock = 5
    book.save()

    merge(customer_client, (book.id, 1))

    assert cart_quantities(customer) == {book.id: 5}


def test_merge_skips_hidden_unknown_and_sold_out(customer, customer_client):
    ok = BookFactory(stock=5)
    hidden = BookFactory(is_active=False)
    sold_out = BookFactory(stock=0)

    response = merge(customer_client, (ok.id, 1), (hidden.id, 1), (sold_out.id, 1), (999999, 1))

    assert response.status_code == 200
    assert cart_quantities(customer) == {ok.id: 1}
    assert interactions(customer, "cart") == [ok.id]


def test_merge_keeps_existing_line_of_sold_out_or_hidden_book(customer, customer_client):
    sold_out = BookFactory(stock=0)
    hidden = BookFactory(is_active=False)
    CartItemFactory(user=customer, book=sold_out, quantity=2)
    CartItemFactory(user=customer, book=hidden, quantity=1)

    merge(customer_client, (sold_out.id, 5), (hidden.id, 3))

    assert cart_quantities(customer) == {sold_out.id: 2, hidden.id: 1}


def test_merge_keeps_server_lines_not_in_guest_cart(customer, customer_client):
    server_only = BookFactory()
    CartItemFactory(user=customer, book=server_only, quantity=2)
    guest = BookFactory(stock=5)

    merge(customer_client, (guest.id, 1))

    assert cart_quantities(customer) == {server_only.id: 2, guest.id: 1}


def test_merge_duplicate_book_ids_take_max(customer, customer_client):
    book = BookFactory(stock=10)

    merge(customer_client, (book.id, 2), (book.id, 4), (book.id, 1))

    assert cart_quantities(customer) == {book.id: 4}
    assert interactions(customer, "cart") == [book.id]


def test_merge_empty_items_returns_current_cart(customer, customer_client):
    CartItemFactory(user=customer, quantity=2)

    response = customer_client.post(URL, {"items": []})

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"items": "abc"},
        {"items": [{"book_id": 1}]},
        {"items": [{"book_id": 1, "quantity": 0}]},
        {"items": [{"book_id": "x", "quantity": 1}]},
    ],
)
def test_merge_invalid_body_changes_nothing(customer, customer_client, body):
    book = BookFactory(stock=5)
    CartItemFactory(user=customer, book=book, quantity=1)

    response = customer_client.post(URL, body)

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert cart_quantities(customer) == {book.id: 1}


def test_merge_one_invalid_item_rejects_whole_request(customer, customer_client):
    book = BookFactory(stock=5)

    response = customer_client.post(
        URL,
        {"items": [{"book_id": book.id, "quantity": 1}, {"book_id": book.id, "quantity": -1}]},
    )

    assert response.status_code == 400
    assert cart_quantities(customer) == {}


def test_merge_limit_100_items(customer_client):
    items = [{"book_id": i, "quantity": 1} for i in range(1, 102)]

    response = customer_client.post(URL, {"items": items})

    assert error_code(response) == "VALIDATION_ERROR"
    assert "items" in response.json()["error"]["details"]


def test_merge_100_items_allowed(customer_client):
    items = [{"book_id": i, "quantity": 1} for i in range(1, 101)]
    assert customer_client.post(URL, {"items": items}).status_code == 200
