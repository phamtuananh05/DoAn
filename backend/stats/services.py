"""Thống kê cho trang quản trị (03-api.md mục 10.4, UC26).

- Doanh thu = tổng `subtotal` (không gồm phí vận chuyển) của đơn `completed`, theo `completed_at`.
- Mọi khoảng ngày tính theo giờ Việt Nam, cả hai đầu (config/dates.py::day_range).
- Dữ liệu mô phỏng được tính.
"""

from datetime import date, timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth
from django.utils import timezone

from accounts.models import User
from catalog.models import Book
from config.dates import day_range
from orders.models import Order

S = Order.Status


def _metric(value: int, previous: int) -> dict:
    """{value, previous, change_percent}; kỳ trước bằng 0 thì change_percent = null."""
    change = round((value - previous) * 100 / previous, 1) if previous else None
    return {"value": value, "previous": previous, "change_percent": change}


def _completed_in(start, end) -> Q:
    return Q(status=S.COMPLETED, completed_at__gte=start, completed_at__lt=end)


def overview(start: date, end: date) -> dict:
    days = (end - start).days + 1
    prev_start, prev_end = start - timedelta(days=days), start - timedelta(days=1)
    cur_from, cur_to = day_range(start, end)
    prev_from, prev_to = day_range(prev_start, prev_end)

    # Một câu truy vấn cho cả hai kỳ
    totals = Order.objects.aggregate(
        revenue=Sum("subtotal", filter=_completed_in(cur_from, cur_to), default=0),
        prev_revenue=Sum("subtotal", filter=_completed_in(prev_from, prev_to), default=0),
        orders=Count("id", filter=Q(created_at__gte=cur_from, created_at__lt=cur_to)),
        prev_orders=Count("id", filter=Q(created_at__gte=prev_from, created_at__lt=prev_to)),
    )
    customers = User.objects.filter(role=User.Role.CUSTOMER).aggregate(
        current=Count("id", filter=Q(date_joined__gte=cur_from, date_joined__lt=cur_to)),
        previous=Count("id", filter=Q(date_joined__gte=prev_from, date_joined__lt=prev_to)),
    )
    return {
        "period": {"from": start, "to": end},
        "previous_period": {"from": prev_start, "to": prev_end},
        "revenue": _metric(int(totals["revenue"]), int(totals["prev_revenue"])),
        "orders": _metric(totals["orders"], totals["prev_orders"]),
        "new_customers": _metric(customers["current"], customers["previous"]),
        "books": Book.objects.filter(is_active=True).count(),
    }


def _periods(start: date, end: date, group_by: str) -> list[date]:
    """Mọi ngày (hoặc ngày đầu tháng) trong khoảng, để điền 0 cho kỳ không có đơn."""
    if group_by == "day":
        return [start + timedelta(days=i) for i in range((end - start).days + 1)]
    periods, current = [], start.replace(day=1)
    while current <= end:
        periods.append(current)
        current = (current + timedelta(days=32)).replace(day=1)
    return periods


def revenue(start: date, end: date, group_by: str) -> list[dict]:
    """Doanh thu và số đơn hoàn thành theo ngày hoặc tháng (giờ Việt Nam), điền 0."""
    trunc = TruncDay if group_by == "day" else TruncMonth
    since, until = day_range(start, end)
    rows = (
        Order.objects.filter(_completed_in(since, until))
        .annotate(period=trunc("completed_at", tzinfo=timezone.get_default_timezone()))
        .values("period")
        .annotate(revenue=Sum("subtotal"), orders=Count("id"))
    )
    found = {row["period"].date(): row for row in rows}
    fmt = "%Y-%m-%d" if group_by == "day" else "%Y-%m"
    result = []
    for period in _periods(start, end, group_by):
        row = found.get(period)
        result.append(
            {
                "period": period.strftime(fmt),
                "revenue": int(row["revenue"]) if row else 0,
                "orders": row["orders"] if row else 0,
            }
        )
    return result


def top_books(start: date, end: date, limit: int) -> list[Book]:
    """Sách bán chạy: tổng `quantity` trong đơn `completed` theo `completed_at`.

    Một câu truy vấn; gồm cả sách đã bị ẩn (trường is_active cho biết).
    """
    since, until = day_range(start, end)
    in_range = Q(
        order_items__order__status=S.COMPLETED,
        order_items__order__completed_at__gte=since,
        order_items__order__completed_at__lt=until,
    )
    return list(
        Book.objects.annotate(
            quantity=Sum("order_items__quantity", filter=in_range),
            revenue=Sum(F("order_items__unit_price") * F("order_items__quantity"), filter=in_range),
        )
        .filter(quantity__gt=0)
        .order_by("-quantity", "id")[:limit]
    )


def orders_by_status() -> list[dict]:
    """Số đơn theo trạng thái (toàn thời gian), luôn đủ 5 trạng thái."""
    counts = dict(Order.objects.values_list("status").annotate(count=Count("id")))
    return [{"status": status, "count": counts.get(status, 0)} for status in S.values]
