"""POST /api/orders: đặt hàng từ giỏ (03-api.md mục 7; BR05–BR08)."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import cache
from django.utils import timezone

from accounts.factories import UserFactory
from catalog.tests.conftest import auth_client
from orders.models import Order, OrderItem
from orders.services import format_order_code
from orders.tests.helpers import ORDER_BODY, book, error_code, fill_cart, purchases, stock_of
from recommendations.services import user_home_cache_key
from shopping.models import CartItem

URL = "/api/orders"
pytestmark = pytest.mark.django_db


def place(client, body=None):
    return client.post(URL, ORDER_BODY if body is None else body, format="json")


# ===== Quyền =====


def test_requires_login(client):
    response = place(client)
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


def test_admin_forbidden(admin_client):
    response = place(admin_client)
    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"
    assert Order.objects.count() == 0


# ===== Thành công =====


def test_place_order_success(
    customer, customer_client, settings, django_capture_on_commit_callbacks
):
    settings.SHIPPING_FEE = 30000
    a = book(title="Đắc Nhân Tâm", price=86000, stock=5)
    b = book(title="Nhà Giả Kim", price=79000, stock=3)
    fill_cart(customer, (a, 2), (b, 1))
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = place(customer_client)

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["payment_method"] == "COD"
    assert data["recipient_name"] == "Nguyễn Văn A"
    assert data["recipient_phone"] == "0987654321"
    assert data["shipping_address"] == "1 Lê Lợi, Quận 1, TP.HCM"
    assert data["note"] == "Giao giờ hành chính"
    assert data["subtotal"] == 251000
    assert data["shipping_fee"] == 30000
    assert data["total_amount"] == 281000
    assert data["cancelled_at"] is None
    items = {item["book_id"]: item for item in data["items"]}
    assert items[a.id]["book_title"] == "Đắc Nhân Tâm"
    assert items[a.id]["unit_price"] == 86000
    assert items[a.id]["quantity"] == 2
    assert items[a.id]["line_total"] == 172000

    # Trừ tồn kho (BR07), xóa giỏ, ghi purchase từng sách, xóa bộ nhớ đệm gợi ý
    assert stock_of(a) == 3
    assert stock_of(b) == 2
    assert not CartItem.objects.filter(user=customer).exists()
    assert purchases(customer) == sorted([a.id, b.id])
    assert cache.get(user_home_cache_key(customer.id)) is None

    order = Order.objects.get()
    assert order.user == customer
    assert OrderItem.objects.filter(order=order).count() == 2


def test_order_code_format(customer, customer_client):
    fill_cart(customer, (book(), 1))
    code = place(customer_client).json()["code"]

    order = Order.objects.get()
    assert re.fullmatch(r"DH\d{8}\d{6}", code)
    assert code == order.code == format_order_code(order.id, order.created_at)
    assert code.endswith(f"{order.id:06d}")


def test_order_code_uses_vietnam_date(customer, monkeypatch):
    # 23:30 ngày 14/01 giờ Việt Nam = 16:30 UTC; mã đơn phải mang ngày 14/01 giờ Việt Nam
    from orders.services import place_order
    from orders.tests.helpers import ORDER_BODY as body

    fixed = datetime(2027, 1, 14, 23, 30, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
    monkeypatch.setattr(timezone, "now", lambda: fixed)
    fill_cart(customer, (book(), 1))
    order = place_order(
        customer,
        recipient_name=body["recipient_name"],
        recipient_phone=body["recipient_phone"],
        shipping_address=body["shipping_address"],
    )
    assert order.code == f"DH20270114{order.id:06d}"


def test_snapshot_not_changed_after_order(customer, customer_client, settings):
    """Đổi địa chỉ hồ sơ, giá, tên sách, SHIPPING_FEE sau khi đặt không làm đổi đơn cũ."""
    settings.SHIPPING_FEE = 30000
    a = book(title="Tên cũ", price=86000)
    fill_cart(customer, (a, 2))
    body = {**ORDER_BODY, "shipping_address": customer.address}
    code = place(customer_client, body).json()["code"]

    customer.address = "Địa chỉ mới"
    customer.phone = "0900000000"
    customer.full_name = "Tên mới"
    customer.save()
    a.title = "Tên mới của sách"
    a.price = 120000
    a.save()
    settings.SHIPPING_FEE = 50000

    data = customer_client.get(f"/api/orders/{code}").json()
    assert data["shipping_address"] == "12 Trần Phú, Hà Đông, Hà Nội"
    assert data["recipient_name"] == "Nguyễn Văn A"
    assert data["shipping_fee"] == 30000
    assert data["subtotal"] == 172000
    assert data["total_amount"] == 202000
    item = data["items"][0]
    assert item["book_title"] == "Tên cũ"
    assert item["unit_price"] == 86000
    assert item["line_total"] == 172000


def test_shipping_fee_from_settings(customer, customer_client, settings):
    settings.SHIPPING_FEE = 15000
    fill_cart(customer, (book(price=100000), 1))
    data = place(customer_client).json()
    assert data["shipping_fee"] == 15000
    assert data["total_amount"] == 115000


def test_snapshot_uses_current_book_data(customer, customer_client):
    """Giá đổi sau khi thêm vào giỏ: đơn lấy giá lúc đặt hàng."""
    a = book(price=86000)
    fill_cart(customer, (a, 1))
    a.price = 90000
    a.save()
    data = place(customer_client).json()
    assert data["items"][0]["unit_price"] == 90000


def test_order_exactly_all_stock(customer, customer_client):
    a = book(stock=2)
    fill_cart(customer, (a, 2))
    assert place(customer_client).status_code == 201
    assert stock_of(a) == 0


def test_does_not_touch_other_users_cart(customer, customer_client):
    a = book()
    other = UserFactory()
    fill_cart(customer, (a, 1))
    fill_cart(other, (a, 1))
    place(customer_client)
    assert CartItem.objects.filter(user=other).count() == 1


def test_whitespace_trimmed_and_note_optional(customer, customer_client):
    fill_cart(customer, (book(), 1))
    body = {
        "recipient_name": "  Nguyễn Văn A  ",
        "recipient_phone": " 0987654321 ",
        "shipping_address": "  1 Lê Lợi  ",
    }
    data = place(customer_client, body).json()
    assert data["recipient_name"] == "Nguyễn Văn A"
    assert data["recipient_phone"] == "0987654321"
    assert data["shipping_address"] == "1 Lê Lợi"
    assert data["note"] == ""


def test_note_null_accepted(customer, customer_client):
    fill_cart(customer, (book(), 1))
    response = place(customer_client, {**ORDER_BODY, "note": None})
    assert response.status_code == 201
    assert response.json()["note"] == ""


# ===== Lỗi nghiệp vụ =====


def assert_nothing_changed(user, *entries):
    assert Order.objects.count() == 0
    assert purchases(user) == []
    for b, stock in entries:
        assert stock_of(b) == stock


def test_cart_empty(customer_client, customer):
    response = place(customer_client)
    assert response.status_code == 400
    assert error_code(response) == "CART_EMPTY"
    assert_nothing_changed(customer)


def test_hidden_book_unavailable(customer, customer_client):
    ok, hidden = book(stock=5), book(stock=5, is_active=False)
    fill_cart(customer, (ok, 1), (hidden, 1))

    response = place(customer_client)

    assert response.status_code == 400
    assert error_code(response) == "BOOK_UNAVAILABLE"
    assert response.json()["error"]["details"] == {"book_id": hidden.id}
    assert_nothing_changed(customer, (ok, 5), (hidden, 5))
    assert CartItem.objects.filter(user=customer).count() == 2


def test_out_of_stock(customer, customer_client):
    ok, short = book(stock=5), book(stock=2)
    fill_cart(customer, (ok, 1), (short, 3))

    response = place(customer_client)

    assert response.status_code == 400
    assert error_code(response) == "OUT_OF_STOCK"
    assert response.json()["error"]["details"] == {"book_id": short.id, "available": 2}
    assert_nothing_changed(customer, (ok, 5), (short, 2))
    assert CartItem.objects.filter(user=customer).count() == 2


def test_sold_out_book(customer, customer_client):
    sold_out = book(stock=0)
    fill_cart(customer, (sold_out, 1))
    response = place(customer_client)
    assert error_code(response) == "OUT_OF_STOCK"
    assert response.json()["error"]["details"]["available"] == 0


def test_unavailable_reported_before_out_of_stock(customer, customer_client):
    short = book(stock=1)
    hidden = book(stock=5, is_active=False)
    fill_cart(customer, (short, 3), (hidden, 1))
    response = place(customer_client)
    assert error_code(response) == "BOOK_UNAVAILABLE"
    assert response.json()["error"]["details"] == {"book_id": hidden.id}


def test_smallest_book_id_reported_first(customer, customer_client):
    first, second = book(stock=1), book(stock=1)
    fill_cart(customer, (second, 2), (first, 2))
    response = place(customer_client)
    assert response.json()["error"]["details"]["book_id"] == first.id


def test_error_keeps_recommendation_cache(customer, customer_client):
    fill_cart(customer, (book(stock=0), 1))
    cache.set(user_home_cache_key(customer.id), ["cũ"])
    place(customer_client)
    assert cache.get(user_home_cache_key(customer.id)) == ["cũ"]


# ===== Kiểm tra dữ liệu =====


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("recipient_name", ""),
        ("recipient_name", "   "),
        ("recipient_name", "A" * 101),
        ("recipient_name", None),
        ("recipient_phone", ""),
        ("recipient_phone", "091234567"),
        ("recipient_phone", "09123456789"),
        ("recipient_phone", "1912345678"),
        ("recipient_phone", "09a2345678"),
        ("shipping_address", ""),
        ("shipping_address", "   "),
        ("shipping_address", "A" * 256),
        ("note", "A" * 501),
    ],
)
def test_invalid_body(customer, customer_client, field, value):
    a = book(stock=5)
    fill_cart(customer, (a, 1))

    response = place(customer_client, {**ORDER_BODY, field: value})

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert list(response.json()["error"]["details"]) == [field]
    assert_nothing_changed(customer, (a, 5))
    assert CartItem.objects.filter(user=customer).count() == 1


@pytest.mark.parametrize("field", ["recipient_name", "recipient_phone", "shipping_address"])
def test_missing_field_not_taken_from_profile(customer, customer_client, field):
    fill_cart(customer, (book(), 1))
    body = {key: value for key, value in ORDER_BODY.items() if key != field}
    response = place(customer_client, body)
    assert response.status_code == 400
    assert list(response.json()["error"]["details"]) == [field]


def test_max_lengths_accepted(customer, customer_client):
    fill_cart(customer, (book(), 1))
    body = {
        "recipient_name": "A" * 100,
        "recipient_phone": "0987654321",
        "shipping_address": "B" * 255,
        "note": "C" * 500,
    }
    assert place(customer_client, body).status_code == 201


def test_locked_account_cannot_order(customer, customer_client):
    fill_cart(customer, (book(), 1))
    customer.is_active = False
    customer.save()
    response = place(customer_client)
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert Order.objects.count() == 0


def test_second_order_after_success_gets_cart_empty(customer, customer_client):
    """Bấm "Đặt hàng" hai lần liên tiếp: lần sau nhận CART_EMPTY, chỉ có một đơn."""
    a = book(stock=5)
    fill_cart(customer, (a, 1))
    assert place(customer_client).status_code == 201
    response = place(customer_client)
    assert error_code(response) == "CART_EMPTY"
    assert Order.objects.count() == 1
    assert stock_of(a) == 4


def test_other_customer_can_order(db):
    user = UserFactory()
    fill_cart(user, (book(), 1))
    assert auth_client(user).post(URL, ORDER_BODY, format="json").status_code == 201
