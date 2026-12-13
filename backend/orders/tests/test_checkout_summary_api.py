"""GET /api/checkout/summary (03-api.md mục 7)."""

import pytest

from accounts.factories import UserFactory
from catalog.tests.conftest import auth_client
from orders.tests.helpers import book, error_code, fill_cart

URL = "/api/checkout/summary"
pytestmark = pytest.mark.django_db


def test_requires_login(client):
    response = client.get(URL)
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


def test_admin_forbidden(admin_client):
    response = admin_client.get(URL)
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"


def test_summary_fields_and_defaults_from_profile(customer, customer_client, settings):
    settings.SHIPPING_FEE = 25000
    a, b = book(price=86000), book(price=50000)
    fill_cart(customer, (a, 2), (b, 1))

    data = customer_client.get(URL).json()

    assert set(data) == {
        "items",
        "subtotal",
        "shipping_fee",
        "total_amount",
        "recipient_name",
        "recipient_phone",
        "shipping_address",
    }
    assert data["subtotal"] == 222000
    assert data["shipping_fee"] == 25000
    assert data["total_amount"] == 247000
    assert isinstance(data["total_amount"], int)
    assert data["recipient_name"] == "Trần Thị Khách"
    assert data["recipient_phone"] == "0912345678"
    assert data["shipping_address"] == "12 Trần Phú, Hà Đông, Hà Nội"
    assert {item["book"]["id"] for item in data["items"]} == {a.id, b.id}
    assert set(data["items"][0]) == {"book", "quantity", "line_total", "is_available", "stock"}


def test_empty_profile_gives_blank_strings(db):
    user = UserFactory(full_name="Khách Mới")
    data = auth_client(user).get(URL).json()
    assert data["recipient_name"] == "Khách Mới"
    assert data["recipient_phone"] == ""
    assert data["shipping_address"] == ""


def test_hidden_book_not_counted(customer, customer_client, settings):
    settings.SHIPPING_FEE = 30000
    visible, hidden = book(price=86000), book(price=99000, is_active=False)
    fill_cart(customer, (visible, 1), (hidden, 1))

    data = customer_client.get(URL).json()

    assert data["subtotal"] == 86000
    assert data["total_amount"] == 116000
    flags = {item["book"]["id"]: item["is_available"] for item in data["items"]}
    assert flags == {visible.id: True, hidden.id: False}


def test_empty_cart(customer_client, settings):
    settings.SHIPPING_FEE = 30000
    response = customer_client.get(URL)
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["subtotal"] == 0
