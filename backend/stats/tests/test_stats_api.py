"""API thống kê (03-api.md mục 10.4, UC26)."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.factories import AdminFactory, UserFactory
from accounts.models import User
from catalog.factories import BookFactory
from orders.factories import OrderFactory, OrderItemFactory
from stats import services

pytestmark = pytest.mark.django_db

VN = ZoneInfo("Asia/Ho_Chi_Minh")
URL = "/api/admin/stats/"


def at(day, hour=10, minute=0, month=12, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=VN)


def order(status="completed", subtotal=100000, created=None, completed=None, items=()):
    """Đơn có `subtotal`; created mặc định trùng completed. items: (book, quantity, unit_price)."""
    created = created or completed or at(1)
    result = OrderFactory(
        status=status,
        subtotal=subtotal,
        shipping_fee=30000,
        total_amount=subtotal + 30000,
        created_at=created,
        completed_at=completed,
    )
    for book, quantity, price in items:
        OrderItemFactory(order=result, book=book, quantity=quantity, unit_price=price)
    return result


def done(day, subtotal=100000, **kwargs):
    """Đơn completed, đặt và hoàn thành trong ngày `day` (tháng 12/2026)."""
    return order(subtotal=subtotal, completed=at(day), **kwargs)


def get(client, path, **params):
    return client.get(URL + path, params)


def revenue_by_period(client, **params) -> dict:
    response = get(client, "revenue", **params)
    assert response.status_code == 200, response.json()
    return {row["period"]: (row["revenue"], row["orders"]) for row in response.json()}


def error_code(response) -> str:
    return response.json()["error"]["code"]


RANGE = {"from": "2026-12-01", "to": "2026-12-10"}


# ===== Doanh thu =====


def test_revenue_counts_only_completed_subtotal_by_completed_at(admin_client):
    done(3, 100000)
    # Đặt trước khoảng, hoàn thành trong khoảng: tính
    order(subtotal=50000, created=at(20, month=11), completed=at(2))
    # Đặt trong khoảng nhưng hoàn thành sau khoảng: không tính
    order(subtotal=70000, created=at(9), completed=at(11))
    for status in ["pending", "confirmed", "shipping", "cancelled"]:
        order(status=status, subtotal=999000, created=at(4))

    rows = revenue_by_period(admin_client, **RANGE)

    # Phí vận chuyển (30000) không tính
    assert rows["2026-12-03"] == (100000, 1)
    assert rows["2026-12-02"] == (50000, 1)
    assert rows["2026-12-04"] == (0, 0)
    assert sum(value for value, _ in rows.values()) == 150000


def test_revenue_by_day_fills_zero(admin_client):
    done(2, 120000)
    done(2, 30000)

    response = get(admin_client, "revenue", **RANGE)

    data = response.json()
    assert [row["period"] for row in data] == [f"2026-12-{d:02d}" for d in range(1, 11)]
    assert data[0] == {"period": "2026-12-01", "revenue": 0, "orders": 0}
    assert data[1] == {"period": "2026-12-02", "revenue": 150000, "orders": 2}


def test_completed_at_2330_vietnam_time_falls_on_that_day(admin_client):
    # 23:30 ngày 5 giờ Việt Nam là 16:30 UTC ngày 5; 00:30 ngày 6 là 17:30 UTC ngày 5
    order(subtotal=10000, completed=at(5, 23, 30))
    order(subtotal=20000, completed=at(6, 0, 30))

    rows = revenue_by_period(admin_client, **RANGE)

    assert rows["2026-12-05"] == (10000, 1)
    assert rows["2026-12-06"] == (20000, 1)


def test_range_ends_are_inclusive_vietnam_time(admin_client):
    order(subtotal=1, completed=at(30, 23, 59, month=11))
    order(subtotal=10, completed=at(1, 0, 0))
    order(subtotal=100, completed=at(10, 23, 59))
    order(subtotal=1000, completed=at(11, 0, 0))

    rows = revenue_by_period(admin_client, **RANGE)

    assert sum(value for value, _ in rows.values()) == 110


def test_revenue_by_month_fills_zero(admin_client):
    order(subtotal=100000, completed=at(15, month=10))
    order(subtotal=50000, completed=at(31, 23, 30, month=10))
    order(subtotal=70000, completed=at(1, 0, 30, month=12))
    # Ngoài khoảng (trước 2026-10-10)
    order(subtotal=999000, completed=at(9, month=10))

    response = get(
        admin_client, "revenue", **{"from": "2026-10-10", "to": "2027-01-05"}, group_by="month"
    )

    assert response.json() == [
        {"period": "2026-10", "revenue": 150000, "orders": 2},
        {"period": "2026-11", "revenue": 0, "orders": 0},
        {"period": "2026-12", "revenue": 70000, "orders": 1},
        {"period": "2027-01", "revenue": 0, "orders": 0},
    ]


def test_revenue_default_last_30_days(admin_client):
    today = timezone.localdate()
    order(subtotal=40000, completed=timezone.now())
    order(subtotal=999000, completed=timezone.now() - timedelta(days=40))

    data = get(admin_client, "revenue").json()

    assert len(data) == 30
    assert data[0]["period"] == (today - timedelta(days=29)).isoformat()
    assert data[-1] == {"period": today.isoformat(), "revenue": 40000, "orders": 1}


def test_month_grouping_allows_long_range(admin_client):
    response = get(
        admin_client, "revenue", **{"from": "2024-01-01", "to": "2026-12-31"}, group_by="month"
    )
    assert response.status_code == 200
    assert len(response.json()) == 36


@pytest.mark.parametrize(
    "path, params",
    [
        ("revenue", {"from": "2026-12-01"}),
        ("revenue", {"to": "2026-12-01"}),
        ("revenue", {"from": "2026-12-10", "to": "2026-12-01"}),
        ("revenue", {"from": "01/12/2026", "to": "2026-12-10"}),
        ("revenue", {"from": "2026-02-30", "to": "2026-03-01"}),
        ("revenue", {"from": "2025-01-01", "to": "2026-01-02"}),
        ("revenue", {**RANGE, "group_by": "week"}),
        ("revenue", {"from": "9999-12-01", "to": "9999-12-31", "group_by": "month"}),
        ("overview", {"from": "0001-01-01", "to": "0001-01-05"}),
        ("overview", {"from": "2026-12-01"}),
        ("top-books", {**RANGE, "limit": 0}),
        ("top-books", {**RANGE, "limit": 51}),
        ("top-books", {**RANGE, "limit": "abc"}),
        ("top-books", {"to": "2026-12-01"}),
    ],
)
def test_invalid_params_400(admin_client, path, params):
    response = get(admin_client, path, **params)
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"


def test_daily_range_of_366_days_is_allowed(admin_client):
    response = get(admin_client, "revenue", **{"from": "2025-01-01", "to": "2026-01-01"})
    assert response.status_code == 200
    assert len(response.json()) == 366


# ===== Tổng quan =====


def test_overview_values_and_previous_period(admin_client):
    # Kỳ đang xem 01–10/12, kỳ trước 21–30/11 (cùng 10 ngày)
    done(5, 150000)
    order(subtotal=100000, completed=at(25, month=11))
    order(subtotal=777000, completed=at(20, month=11))  # trước kỳ trước
    order(status="cancelled", created=at(2))
    order(status="pending", created=at(28, month=11))
    customers_now = [UserFactory() for _ in range(3)]
    customers_before = [UserFactory() for _ in range(4)]
    for user in customers_now:
        User.objects.filter(pk=user.pk).update(date_joined=at(3))
    for user in customers_before:
        User.objects.filter(pk=user.pk).update(date_joined=at(22, month=11))
    admin = AdminFactory()
    User.objects.filter(pk=admin.pk).update(date_joined=at(4))
    BookFactory()
    BookFactory(is_active=False)

    data = get(admin_client, "overview", **RANGE).json()

    assert data["period"] == {"from": "2026-12-01", "to": "2026-12-10"}
    assert data["previous_period"] == {"from": "2026-11-21", "to": "2026-11-30"}
    assert data["revenue"] == {"value": 150000, "previous": 100000, "change_percent": 50.0}
    # Đơn tạo trong kỳ, mọi trạng thái (OrderFactory của done() tạo đơn ngày 5, cancelled ngày 2)
    assert data["orders"] == {"value": 2, "previous": 2, "change_percent": 0.0}
    # Chỉ khách hàng, theo date_joined; quản trị viên không tính
    assert data["new_customers"] == {"value": 3, "previous": 4, "change_percent": -25.0}
    # Sách đang hiển thị (sách của các dòng đơn không có: OrderFactory không tạo sách)
    assert data["books"] == 1


def test_overview_change_percent_null_when_previous_is_zero(admin_client):
    done(5, 150000)

    data = get(admin_client, "overview", **RANGE).json()

    assert data["revenue"] == {"value": 150000, "previous": 0, "change_percent": None}
    assert data["new_customers"] == {"value": 0, "previous": 0, "change_percent": None}


def test_overview_change_percent_rounded_one_decimal(admin_client):
    done(5, 100000)
    done(6, 100000)
    order(subtotal=300000, completed=at(25, month=11))

    data = get(admin_client, "overview", **RANGE).json()

    assert data["revenue"]["change_percent"] == -33.3


def test_overview_default_last_30_days(admin_client):
    today = timezone.localdate()
    data = get(admin_client, "overview").json()
    assert data["period"] == {
        "from": (today - timedelta(days=29)).isoformat(),
        "to": today.isoformat(),
    }
    assert data["previous_period"] == {
        "from": (today - timedelta(days=59)).isoformat(),
        "to": (today - timedelta(days=30)).isoformat(),
    }


def test_overview_single_day_period(admin_client):
    data = get(admin_client, "overview", **{"from": "2026-12-01", "to": "2026-12-01"}).json()
    assert data["previous_period"] == {"from": "2026-11-30", "to": "2026-11-30"}


def test_overview_counts_simulated_data(admin_client):
    simulated = UserFactory(is_simulated=True)
    User.objects.filter(pk=simulated.pk).update(date_joined=at(3))
    done(4, 50000)
    data = get(admin_client, "overview", **RANGE).json()
    assert data["new_customers"]["value"] == 1
    assert data["revenue"]["value"] == 50000


# ===== Sách bán chạy =====


def test_top_books_by_total_quantity(admin_client):
    a, b, c = BookFactory(title="A"), BookFactory(title="B"), BookFactory(title="C")
    hidden = BookFactory(title="Ẩn", is_active=False)
    done(2, items=[(a, 1, 50000), (b, 3, 20000)])
    done(3, items=[(a, 4, 40000), (hidden, 2, 10000)])
    done(4, items=[(c, 2, 30000)])
    # Không tính: đơn chưa hoàn thành, hoàn thành ngoài khoảng
    order(status="shipping", created=at(5), items=[(c, 50, 1000)])
    order(completed=at(11), items=[(b, 50, 1000)])

    data = get(admin_client, "top-books", **RANGE).json()

    assert [(row["book"]["title"], row["quantity"]) for row in data] == [
        ("A", 5),
        ("B", 3),
        ("C", 2),
        ("Ẩn", 2),
    ]
    # Doanh thu = Σ unit_price × quantity theo snapshot
    assert data[0]["revenue"] == 50000 + 4 * 40000
    assert data[3]["book"] == {
        "id": hidden.id,
        "title": "Ẩn",
        "slug": hidden.slug,
        "cover_image": None,
        "is_active": False,
    }


def test_top_books_tie_broken_by_book_id_and_limit(admin_client):
    books = [BookFactory() for _ in range(4)]
    done(2, items=[(book, 2, 1000) for book in reversed(books)])

    data = get(admin_client, "top-books", **RANGE, limit=3).json()

    assert [row["book"]["id"] for row in data] == [book.id for book in books[:3]]


def test_top_books_default_limit_10(admin_client):
    books = [BookFactory() for _ in range(12)]
    order(completed=timezone.now(), items=[(book, 1, 1000) for book in books])
    assert len(get(admin_client, "top-books").json()) == 10


def test_top_books_empty(admin_client):
    assert get(admin_client, "top-books", **RANGE).json() == []


def test_top_books_single_query():
    books = [BookFactory() for _ in range(5)]
    done(2, items=[(book, 1, 1000) for book in books])
    start, end = at(1).date(), at(10).date()
    with CaptureQueriesContext(connection) as ctx:
        result = services.top_books(start, end, 10)
        [(book.title, book.publisher_id, book.quantity) for book in result]
    assert len(ctx.captured_queries) == 1
    assert len(result) == 5


# ===== Đơn theo trạng thái =====


def test_orders_by_status_always_has_five(admin_client):
    order(status="pending")
    order(status="pending")
    order(status="cancelled")
    # Toàn thời gian, không lọc ngày
    order(completed=at(1, year=2020, month=1))

    data = get(admin_client, "orders-by-status").json()

    assert data == [
        {"status": "pending", "count": 2},
        {"status": "confirmed", "count": 0},
        {"status": "shipping", "count": 0},
        {"status": "completed", "count": 1},
        {"status": "cancelled", "count": 1},
    ]


def test_orders_by_status_empty(admin_client):
    data = get(admin_client, "orders-by-status").json()
    assert [row["count"] for row in data] == [0, 0, 0, 0, 0]
