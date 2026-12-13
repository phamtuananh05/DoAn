"""Quản trị viên đổi trạng thái đơn đồng thời với khách: không deadlock, kho đúng.

Dùng DB thật với nhiều kết nối (transaction=True), mỗi luồng một kết nối riêng.
"""

import pytest

from accounts.factories import UserFactory
from catalog.models import Book
from orders import services
from orders.models import Order
from orders.tests.helpers import book, fill_cart, stock_of
from orders.tests.test_concurrency import BODY, place_for, run_each

pytestmark = pytest.mark.django_db(transaction=True)


def placed(user, *entries) -> Order:
    fill_cart(user, *entries)
    return services.place_order(user, **BODY)


def test_admin_and_customer_cancel_together_restore_stock_once():
    a = book(stock=5)
    customer = UserFactory()
    order = placed(customer, (a, 2))

    errors = run_each(
        [
            lambda: services.cancel_customer_order(customer, order.code),
            lambda: services.admin_update_order_status(order.code, "cancelled"),
        ]
    )

    # Bên chạy sau thấy đơn đã hủy: khách nhận CANNOT_CANCEL, quản trị viên nhận
    # INVALID_STATUS_TRANSITION {from: cancelled}
    assert len(errors) == 1
    error = errors[0]
    assert (error.error_code, error.details) in [
        ("CANNOT_CANCEL", {"status": "cancelled"}),
        ("INVALID_STATUS_TRANSITION", {"from": "cancelled", "to": "cancelled"}),
    ]
    assert stock_of(a) == 5
    assert Order.objects.get().status == "cancelled"


def test_admin_confirm_and_customer_cancel_together():
    a = book(stock=5)
    customer = UserFactory()
    order = placed(customer, (a, 2))

    errors = run_each(
        [
            lambda: services.cancel_customer_order(customer, order.code),
            lambda: services.admin_update_order_status(order.code, "confirmed"),
        ]
    )

    assert len(errors) == 1
    order.refresh_from_db()
    if order.status == "cancelled":
        assert errors[0].error_code == "INVALID_STATUS_TRANSITION"
        assert stock_of(a) == 5
    else:
        assert order.status == "confirmed"
        assert errors[0].error_code == "CANNOT_CANCEL"
        assert stock_of(a) == 3


@pytest.mark.parametrize("run", range(3))
def test_complete_while_new_orders_placed_no_deadlock(run):
    a, b, c = book(stock=20), book(stock=20), book(stock=20)
    order = placed(UserFactory(), (a, 1), (b, 2), (c, 3))
    Order.objects.filter(pk=order.pk).update(status="shipping")
    others = [UserFactory() for _ in range(3)]
    # Giỏ chứa sách theo thứ tự ngược với id
    for user in others:
        fill_cart(user, (c, 1), (b, 1), (a, 1))

    errors = run_each(
        [
            lambda: services.admin_update_order_status(order.code, "completed"),
            *[place_for(user) for user in others],
        ]
    )

    assert errors == []
    assert Order.objects.get(pk=order.pk).status == "completed"
    sold = dict(Book.objects.values_list("id", "sold_count"))
    assert sold == {a.id: 1, b.id: 2, c.id: 3}
    assert (stock_of(a), stock_of(b), stock_of(c)) == (16, 15, 14)


def test_cancel_and_complete_other_order_of_same_customer():
    a, b = book(stock=10), book(stock=10)
    customer = UserFactory()
    first = placed(customer, (a, 1), (b, 1))
    second = placed(customer, (b, 2), (a, 2))
    Order.objects.filter(pk=second.pk).update(status="shipping")

    errors = run_each(
        [
            lambda: services.admin_update_order_status(first.code, "cancelled"),
            lambda: services.admin_update_order_status(second.code, "completed"),
        ]
    )

    assert errors == []
    assert (stock_of(a), stock_of(b)) == (8, 8)
    assert dict(Book.objects.values_list("id", "sold_count")) == {a.id: 2, b.id: 2}
