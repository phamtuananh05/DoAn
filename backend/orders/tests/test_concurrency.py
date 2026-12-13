"""Đặt hàng, hủy đơn đồng thời: không bán quá tồn kho, không hoàn kho hai lần, không deadlock.

Dùng DB thật với nhiều kết nối (transaction=True), mỗi luồng một kết nối riêng.
"""

import threading

import pytest

from accounts.factories import UserFactory
from orders import services
from orders.models import Order
from orders.tests.helpers import ORDER_BODY, book, fill_cart, stock_of
from shopping import services as shopping_services
from shopping.models import CartItem
from shopping.tests.test_concurrency import run_concurrently

pytestmark = pytest.mark.django_db(transaction=True)

BODY = {key: ORDER_BODY[key] for key in ("recipient_name", "recipient_phone", "shipping_address")}


def place_for(user):
    return lambda: services.place_order(user, **BODY)


def run_each(calls):
    """Chạy mỗi hàm trong `calls` ở một luồng riêng, cùng xuất phát."""
    pending = iter(calls)
    lock = threading.Lock()

    def one_call():
        with lock:
            call = next(pending)
        call()

    return run_concurrently(one_call, times=len(calls))


def test_two_customers_cannot_oversell():
    a = book(stock=3)
    first, second = UserFactory(), UserFactory()
    fill_cart(first, (a, 2))
    fill_cart(second, (a, 2))

    errors = run_each([place_for(first), place_for(second)])

    # Chỉ một đơn thành công; đơn còn lại thấy tồn kho 1 < 2 nên bị từ chối
    assert len(errors) == 1
    assert errors[0].error_code == "OUT_OF_STOCK"
    assert errors[0].details == {"book_id": a.id, "available": 1}
    assert Order.objects.count() == 1
    assert stock_of(a) == 1


def test_many_customers_many_books_no_deadlock_no_negative_stock():
    a, b, c = book(stock=4), book(stock=4), book(stock=4)
    users = [UserFactory() for _ in range(6)]
    # Giỏ chứa sách theo thứ tự khác nhau; khóa luôn theo id tăng dần nên không deadlock
    orders_of_books = [(a, b), (b, c), (c, a), (a, b, c), (c, b), (b, a)]
    for user, books in zip(users, orders_of_books, strict=True):
        fill_cart(user, *[(x, 1) for x in reversed(books)])

    errors = run_each([place_for(user) for user in users])

    assert all(getattr(e, "error_code", None) == "OUT_OF_STOCK" for e in errors), errors
    sold = {x.id: 0 for x in (a, b, c)}
    for order in Order.objects.prefetch_related("items"):
        for item in order.items.all():
            sold[item.book_id] += item.quantity
    for x in (a, b, c):
        assert stock_of(x) == 4 - sold[x.id]
        assert stock_of(x) >= 0


def test_same_customer_double_submit_creates_one_order():
    """Bấm "Đặt hàng" hai lần liên tiếp: một đơn, lần còn lại nhận CART_EMPTY."""
    a = book(stock=5)
    user = UserFactory()
    fill_cart(user, (a, 2))

    errors = run_each([place_for(user), place_for(user)])

    assert [e.error_code for e in errors] == ["CART_EMPTY"]
    assert Order.objects.filter(user=user).count() == 1
    assert stock_of(a) == 3


def test_concurrent_cancel_restores_stock_once():
    a = book(stock=5)
    user = UserFactory()
    fill_cart(user, (a, 2))
    order = services.place_order(user, **BODY)

    def customer_cancel():
        services.cancel_order(order.id, allowed_statuses={"pending"})

    def admin_cancel():
        services.cancel_order(order.id, allowed_statuses={"pending", "confirmed"})

    errors = run_each([customer_cancel, admin_cancel])

    assert [e.error_code for e in errors] == ["CANNOT_CANCEL"]
    assert stock_of(a) == 5
    assert Order.objects.get().status == "cancelled"


def test_add_to_cart_during_order_is_consistent():
    a, b = book(stock=5), book(stock=5)
    user = UserFactory()
    fill_cart(user, (a, 1))

    errors = run_each([place_for(user), lambda: shopping_services.add_to_cart(user, b.id, 1)])

    assert errors == []
    order = Order.objects.get(user=user)
    in_order = set(order.items.values_list("book_id", flat=True))
    in_cart = set(CartItem.objects.filter(user=user).values_list("book_id", flat=True))
    # Thêm giỏ chạy trước: b vào đơn, giỏ rỗng. Chạy sau: b nằm lại trong giỏ
    assert (in_order, in_cart) in [({a.id, b.id}, set()), ({a.id}, {b.id})]
    assert stock_of(a) == 4


def test_place_and_cancel_other_order_no_deadlock():
    a, b = book(stock=5), book(stock=5)
    user = UserFactory()
    fill_cart(user, (a, 1), (b, 1))
    order = services.place_order(user, **BODY)
    other = UserFactory()
    fill_cart(other, (b, 1), (a, 1))

    errors = run_each(
        [
            lambda: services.cancel_order(order.id, allowed_statuses={"pending"}),
            place_for(other),
        ]
    )

    assert errors == []
    assert stock_of(a) == 4
    assert stock_of(b) == 4
