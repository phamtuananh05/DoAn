"""GET /api/orders, GET /api/orders/{code} (03-api.md mục 7; 02-database.md mục 2)."""

from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.factories import UserFactory
from orders.factories import OrderFactory, OrderItemFactory
from orders.tests.helpers import book, error_code, place

pytestmark = pytest.mark.django_db


def make_order(user, status="pending", minutes_ago=0, n_items=1):
    order = OrderFactory(
        user=user, status=status, created_at=timezone.now() - timedelta(minutes=minutes_ago)
    )
    for _ in range(n_items):
        OrderItemFactory(order=order, quantity=2)
    return order


# ===== Quyền =====


@pytest.mark.parametrize("url", ["/api/orders", "/api/orders/DH20270101000001"])
def test_requires_login(client, url):
    assert client.get(url).status_code == 401


@pytest.mark.parametrize("url", ["/api/orders", "/api/orders/DH20270101000001"])
def test_admin_forbidden(admin_client, url):
    response = admin_client.get(url)
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"


# ===== Lịch sử =====


def test_list_only_own_orders_newest_first(customer, customer_client):
    old = make_order(customer, minutes_ago=10)
    new = make_order(customer, minutes_ago=1)
    make_order(UserFactory())

    data = customer_client.get("/api/orders").json()

    assert data["count"] == 2
    assert [o["code"] for o in data["results"]] == [new.code, old.code]


def test_list_format(customer, customer_client):
    order = make_order(customer, n_items=2)
    result = customer_client.get("/api/orders").json()["results"][0]
    assert set(result) == {
        "code",
        "status",
        "created_at",
        "total_amount",
        "total_quantity",
        "items",
    }
    assert result["code"] == order.code
    assert result["total_amount"] == 116000
    assert isinstance(result["total_amount"], int)
    assert result["total_quantity"] == 4
    assert len(result["items"]) == 2


def test_filter_by_status(customer, customer_client):
    make_order(customer, status="pending")
    cancelled = make_order(customer, status="cancelled")
    data = customer_client.get("/api/orders?status=cancelled").json()
    assert [o["code"] for o in data["results"]] == [cancelled.code]


def test_invalid_status_filter(customer_client):
    response = customer_client.get("/api/orders?status=abc")
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert "status" in response.json()["error"]["details"]


def test_list_pagination(customer, customer_client):
    for i in range(3):
        make_order(customer, minutes_ago=i)
    data = customer_client.get("/api/orders?page_size=2").json()
    assert data["count"] == 3
    assert len(data["results"]) == 2
    assert data["next"] is not None


def count_queries(client, url) -> int:
    with CaptureQueriesContext(connection) as ctx:
        assert client.get(url).status_code == 200
    return len(ctx.captured_queries)


def test_list_query_count_constant(customer, customer_client):
    make_order(customer, n_items=1)
    few = count_queries(customer_client, "/api/orders")
    for _ in range(5):
        make_order(customer, n_items=3)
    assert count_queries(customer_client, "/api/orders") == few


# ===== Chi tiết =====


def test_detail_fields(customer, customer_client):
    a = book(title="Đắc Nhân Tâm", price=86000, stock=5)
    a.cover_image = "covers/dac-nhan-tam.jpg"
    a.save()
    order = place(customer, (a, 2), note="Gọi trước")

    data = customer_client.get(f"/api/orders/{order.code}").json()

    assert set(data) == {
        "code",
        "status",
        "recipient_name",
        "recipient_phone",
        "shipping_address",
        "note",
        "payment_method",
        "subtotal",
        "shipping_fee",
        "total_amount",
        "created_at",
        "completed_at",
        "cancelled_at",
        "items",
    }
    assert data["note"] == "Gọi trước"
    assert data["items"] == [
        {
            "book_id": a.id,
            "book_title": "Đắc Nhân Tâm",
            "unit_price": 86000,
            "quantity": 2,
            "line_total": 172000,
            "book_slug": a.slug,
            "cover_image": "/media/covers/dac-nhan-tam.jpg",
        }
    ]


def test_detail_hidden_book_has_no_link(customer, customer_client):
    a = book()
    a.cover_image = "covers/a.jpg"
    a.save()
    order = place(customer, (a, 1))
    a.is_active = False
    a.save()

    item = customer_client.get(f"/api/orders/{order.code}").json()["items"][0]

    assert item["book_slug"] is None
    assert item["cover_image"] == "/media/covers/a.jpg"
    assert item["book_title"] == a.title


def test_detail_slug_follows_current_book(customer, customer_client):
    a = book()
    order = place(customer, (a, 1))
    a.slug = "slug-moi"
    a.save()
    item = customer_client.get(f"/api/orders/{order.code}").json()["items"][0]
    assert item["book_slug"] == "slug-moi"
    assert item["cover_image"] is None


def test_detail_of_other_user_not_found(customer_client):
    order = make_order(UserFactory())
    response = customer_client.get(f"/api/orders/{order.code}")
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


def test_detail_unknown_code_not_found(customer_client):
    assert customer_client.get("/api/orders/DH00000000999999").status_code == 404


def test_detail_query_count_constant(customer, customer_client):
    small = make_order(customer, n_items=1)
    big = make_order(customer, n_items=5)
    assert count_queries(customer_client, f"/api/orders/{small.code}") == count_queries(
        customer_client, f"/api/orders/{big.code}"
    )
