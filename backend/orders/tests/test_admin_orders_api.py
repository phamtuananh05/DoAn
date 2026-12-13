"""API quản trị đơn hàng (03-api.md mục 10.2, UC22; BR07)."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.factories import UserFactory
from catalog.models import Book
from orders.models import Order
from orders.tests.helpers import book, error_code, place, purchases, stock_of
from recommendations.services import user_home_cache_key

pytestmark = pytest.mark.django_db

VN = ZoneInfo("Asia/Ho_Chi_Minh")
LIST_URL = "/api/admin/orders"
STATUSES = ["pending", "confirmed", "shipping", "completed", "cancelled"]
VALID = {
    ("pending", "confirmed"),
    ("pending", "cancelled"),
    ("confirmed", "shipping"),
    ("confirmed", "cancelled"),
    ("shipping", "completed"),
}


def detail_url(order) -> str:
    return f"/api/admin/orders/{order.code}"


def status_url(order) -> str:
    return f"/api/admin/orders/{order.code}/status"


def set_status(order, status):
    Order.objects.filter(pk=order.pk).update(status=status)


def set_created(order, when):
    Order.objects.filter(pk=order.pk).update(created_at=when)


def codes(response) -> list[str]:
    return [row["code"] for row in response.json()["results"]]


# ===== Danh sách =====


def test_list_all_orders_newest_first(admin_client):
    first = place(UserFactory(), (book(), 1))
    second = place(UserFactory(), (book(), 2))
    set_created(first, datetime(2026, 12, 1, 9, tzinfo=VN))
    set_created(second, datetime(2026, 12, 2, 9, tzinfo=VN))

    response = admin_client.get(LIST_URL)

    assert response.status_code == 200
    assert response.json()["count"] == 2
    assert codes(response) == [second.code, first.code]


def test_list_row_format(admin_client):
    owner = UserFactory(email="chu@example.com", full_name="Chủ Đơn")
    a = book(price=50000)
    order = place(owner, (a, 2))

    row = admin_client.get(LIST_URL).json()["results"][0]

    assert set(row) == {
        "code",
        "status",
        "created_at",
        "total_amount",
        "total_quantity",
        "items",
        "recipient_name",
        "recipient_phone",
        "user",
    }
    assert row["code"] == order.code
    assert row["total_quantity"] == 2
    assert row["recipient_name"] == "Nguyễn Văn A"
    assert row["recipient_phone"] == "0987654321"
    assert row["user"] == {"id": owner.id, "email": "chu@example.com", "full_name": "Chủ Đơn"}
    assert row["items"][0]["book_id"] == a.id


def test_filter_status(admin_client):
    pending = place(UserFactory(), (book(), 1))
    shipping = place(UserFactory(), (book(), 1))
    set_status(shipping, "shipping")

    assert codes(admin_client.get(LIST_URL, {"status": "shipping"})) == [shipping.code]
    assert codes(admin_client.get(LIST_URL, {"status": "pending"})) == [pending.code]


@pytest.mark.parametrize(
    "params",
    [
        {"status": "done"},
        {"from": "2026-13-01"},
        {"to": "hôm nay"},
        {"from": "2026-12-10", "to": "2026-12-09"},
        {"to": "9999-12-31"},
    ],
)
def test_invalid_params_400(admin_client, params):
    response = admin_client.get(LIST_URL, params)
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"


def test_search_by_code_name_without_accents_and_phone(admin_client):
    a = place(UserFactory(), (book(), 1), recipient_name="Lê Thị Hoà")
    b = place(UserFactory(), (book(), 1), recipient_phone="0911222333")
    c = place(UserFactory(), (book(), 1))

    assert codes(admin_client.get(LIST_URL, {"search": "le thi hoa"})) == [a.code]
    assert codes(admin_client.get(LIST_URL, {"search": "222333"})) == [b.code]
    assert codes(admin_client.get(LIST_URL, {"search": c.code[-6:]})) == [c.code]
    assert codes(admin_client.get(LIST_URL, {"search": c.code.lower()})) == [c.code]


def test_filter_dates_inclusive_vietnam_time(admin_client):
    before = place(UserFactory(), (book(), 1))
    start = place(UserFactory(), (book(), 1))
    end = place(UserFactory(), (book(), 1))
    after = place(UserFactory(), (book(), 1))
    # 23:30 ngày 30/11 giờ Việt Nam là 16:30 UTC: vẫn thuộc ngày 30/11
    set_created(before, datetime(2026, 11, 30, 23, 30, tzinfo=VN))
    set_created(start, datetime(2026, 12, 1, 0, 10, tzinfo=VN))
    set_created(end, datetime(2026, 12, 3, 23, 59, tzinfo=VN))
    set_created(after, datetime(2026, 12, 4, 0, 0, tzinfo=VN))

    response = admin_client.get(LIST_URL, {"from": "2026-12-01", "to": "2026-12-03"})
    assert codes(response) == [end.code, start.code]
    only_from = admin_client.get(LIST_URL, {"from": "2026-12-04"})
    assert codes(only_from) == [after.code]
    only_to = admin_client.get(LIST_URL, {"to": "2026-11-30"})
    assert codes(only_to) == [before.code]


def test_list_query_count_does_not_grow(admin_client):
    def count_queries():
        with CaptureQueriesContext(connection) as ctx:
            assert admin_client.get(LIST_URL).status_code == 200
        return len(ctx.captured_queries)

    place(UserFactory(), (book(), 1))
    small = count_queries()
    for _ in range(5):
        place(UserFactory(), (book(), 1), (book(), 2))
    assert count_queries() == small


# ===== Chi tiết =====


def test_detail_uses_snapshot_and_owner(admin_client):
    owner = UserFactory(full_name="Chủ Đơn")
    a = book(title="Tên cũ", price=70000)
    order = place(owner, (a, 1))
    Book.objects.filter(pk=a.pk).update(title="Tên mới", price=99000)
    owner.full_name = "Tên khác"
    owner.save()

    data = admin_client.get(detail_url(order)).json()

    assert data["code"] == order.code
    assert data["recipient_name"] == "Nguyễn Văn A"
    assert data["items"][0]["book_title"] == "Tên cũ"
    assert data["items"][0]["unit_price"] == 70000
    assert data["subtotal"] == 70000
    assert data["user"] == {"id": owner.id, "email": owner.email, "full_name": "Tên khác"}


def test_detail_unknown_code_404(admin_client):
    response = admin_client.get("/api/admin/orders/DH20260101999999")
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


# ===== Đổi trạng thái =====


@pytest.mark.parametrize("from_status", STATUSES)
@pytest.mark.parametrize("to_status", STATUSES)
def test_every_transition(admin_client, from_status, to_status):
    a = book(stock=10)
    order = place(UserFactory(), (a, 2))
    set_status(order, from_status)

    response = admin_client.patch(status_url(order), {"status": to_status}, format="json")

    order.refresh_from_db()
    if (from_status, to_status) in VALID:
        assert response.status_code == 200
        assert response.json()["status"] == to_status
        assert order.status == to_status
    else:
        assert response.status_code == 400
        assert error_code(response) == "INVALID_STATUS_TRANSITION"
        assert response.json()["error"]["details"] == {"from": from_status, "to": to_status}
        assert order.status == from_status
        assert order.completed_at is None and order.cancelled_at is None
        assert stock_of(a) == 8


def test_confirm_and_ship_only_change_status(admin_client):
    a = book(stock=10)
    order = place(UserFactory(), (a, 2))

    data = admin_client.patch(status_url(order), {"status": "confirmed"}, format="json").json()
    assert data["status"] == "confirmed"
    data = admin_client.patch(status_url(order), {"status": "shipping"}, format="json").json()

    assert data["status"] == "shipping"
    assert data["completed_at"] is None
    assert stock_of(a) == 8
    a.refresh_from_db()
    assert a.sold_count == 0


def test_admin_cancels_confirmed_order(admin_client, django_capture_on_commit_callbacks):
    customer = UserFactory()
    a, b = book(stock=10), book(stock=10)
    order = place(customer, (a, 2), (b, 1))
    set_status(order, "confirmed")
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.patch(status_url(order), {"status": "cancelled"}, format="json")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "cancelled"
    assert data["cancelled_at"] is not None
    assert data["user"]["id"] == customer.id
    assert (stock_of(a), stock_of(b)) == (10, 10)
    assert purchases(customer) == []
    assert cache.get(user_home_cache_key(customer.id)) is None


def test_admin_cancel_keeps_purchase_of_other_open_order(admin_client):
    customer = UserFactory()
    a = book(stock=10)
    order = place(customer, (a, 1))
    place(customer, (a, 1))

    admin_client.patch(status_url(order), {"status": "cancelled"}, format="json")

    assert purchases(customer) == [a.id, a.id]
    assert stock_of(a) == 9


def test_completed_records_time_and_sold_count(admin_client):
    a, b, other = book(stock=10), book(stock=10), book()
    Book.objects.filter(pk=a.pk).update(sold_count=5)
    order = place(UserFactory(), (a, 2), (b, 3))
    set_status(order, "shipping")
    updated = {x.id: x.updated_at for x in Book.objects.all()}

    response = admin_client.patch(status_url(order), {"status": "completed"}, format="json")

    assert response.status_code == 200
    assert response.json()["completed_at"] is not None
    order.refresh_from_db()
    assert order.completed_at is not None
    sold = dict(Book.objects.values_list("id", "sold_count"))
    assert sold == {a.id: 7, b.id: 3, other.id: 0}
    # Cộng sold_count không chạm updated_at, không đổi tồn kho
    assert {x.id: x.updated_at for x in Book.objects.all()} == updated
    assert (stock_of(a), stock_of(b)) == (8, 7)


def test_completed_counts_hidden_books(admin_client):
    a = book(stock=10)
    order = place(UserFactory(), (a, 4))
    set_status(order, "shipping")
    Book.objects.filter(pk=a.pk).update(is_active=False)

    admin_client.patch(status_url(order), {"status": "completed"}, format="json")

    a.refresh_from_db()
    assert a.sold_count == 4


@pytest.mark.parametrize("body", [{}, {"status": None}, {"status": "done"}, {"status": ""}])
def test_invalid_status_value_400(admin_client, body):
    order = place(UserFactory(), (book(), 1))
    response = admin_client.patch(status_url(order), body, format="json")
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert Order.objects.get().status == "pending"


def test_status_unknown_code_404(admin_client):
    response = admin_client.patch(
        "/api/admin/orders/DH20260101999999/status", {"status": "confirmed"}, format="json"
    )
    assert response.status_code == 404


def test_status_put_not_allowed(admin_client):
    order = place(UserFactory(), (book(), 1))
    assert admin_client.put(status_url(order), {"status": "confirmed"}).status_code == 405


def test_full_lifecycle_to_completed(admin_client):
    """Đi hết vòng đời: pending → confirmed → shipping → completed."""
    order = place(UserFactory(), (book(), 1))
    for status in ["confirmed", "shipping", "completed"]:
        response = admin_client.patch(status_url(order), {"status": status}, format="json")
        assert response.status_code == 200
    order.refresh_from_db()
    assert order.status == "completed"
    assert order.completed_at - order.created_at < timedelta(minutes=1)
