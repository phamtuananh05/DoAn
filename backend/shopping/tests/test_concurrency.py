"""Hai request đồng thời không làm mất lượt cộng dồn, không tạo dòng trùng.

Dùng DB thật với nhiều kết nối (transaction=True), mỗi luồng một kết nối riêng.
"""

import threading

import pytest
from django.db import connection

from accounts.factories import UserFactory
from catalog.factories import BookFactory
from shopping import services
from shopping.models import CartItem, Wishlist
from shopping.tests.helpers import interactions

pytestmark = pytest.mark.django_db(transaction=True)


def run_concurrently(func, times=2):
    barrier = threading.Barrier(times)
    errors = []

    def worker():
        try:
            barrier.wait()
            func()
        except Exception as exc:  # noqa: BLE001 - ghi lại để kiểm tra sau
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=worker) for _ in range(times)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return errors


def test_concurrent_add_same_book_keeps_both_quantities():
    user = UserFactory()
    book = BookFactory(stock=10)

    errors = run_concurrently(lambda: services.add_to_cart(user, book.id, 1), times=4)

    assert errors == []
    assert list(CartItem.objects.filter(user=user).values_list("quantity", flat=True)) == [4]
    assert interactions(user, "cart") == [book.id]


def test_concurrent_add_respects_stock():
    user = UserFactory()
    book = BookFactory(stock=3)

    errors = run_concurrently(lambda: services.add_to_cart(user, book.id, 2), times=2)

    # Request sau thấy giỏ đã có 2 nên 2 + 2 > 3: bị từ chối, không vượt tồn kho
    assert len(errors) == 1
    assert errors[0].error_code == "OUT_OF_STOCK"
    assert CartItem.objects.get(user=user).quantity == 2


def test_concurrent_merge_and_add():
    user = UserFactory()
    book = BookFactory(stock=10)
    calls = iter(
        [
            lambda: services.add_to_cart(user, book.id, 1),
            lambda: services.merge_cart(user, [{"book_id": book.id, "quantity": 3}]),
        ]
    )
    lock = threading.Lock()

    def one_call():
        with lock:
            call = next(calls)
        call()

    errors = run_concurrently(one_call, times=2)

    assert errors == []
    # add trước: max(1, 3) = 3; merge trước: 3 + 1 = 4. Không có lỗi UNIQUE, chỉ một dòng
    assert CartItem.objects.filter(user=user).count() == 1
    assert CartItem.objects.get(user=user).quantity in (3, 4)
    assert interactions(user, "cart") == [book.id]


def test_concurrent_wishlist_add_creates_one_row():
    user = UserFactory()
    book = BookFactory()

    errors = run_concurrently(lambda: services.add_to_wishlist(user, book.id), times=4)

    assert errors == []
    assert Wishlist.objects.filter(user=user, book=book).count() == 1
    assert interactions(user, "wishlist") == [book.id]
