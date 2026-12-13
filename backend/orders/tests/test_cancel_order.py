"""Hủy đơn: POST /api/orders/{code}/cancel và cancel_order (03-api.md mục 1.6, 7; BR07, BR09)."""

import pytest
from django.core.cache import cache

from accounts.factories import UserFactory
from catalog.models import Book
from interactions.models import UserInteraction
from orders.models import Order
from orders.services import cancel_order
from orders.tests.helpers import book, error_code, place, purchases, stock_of
from recommendations.services import user_home_cache_key

pytestmark = pytest.mark.django_db


def cancel_url(order) -> str:
    return f"/api/orders/{order.code}/cancel"


def set_status(order, status):
    Order.objects.filter(pk=order.pk).update(status=status)


# ===== Quyền =====


def test_requires_login(client, customer):
    order = place(customer, (book(), 1))
    assert client.post(cancel_url(order)).status_code == 401


def test_admin_forbidden_on_customer_api(admin_client, customer):
    order = place(customer, (book(), 1))
    response = admin_client.post(cancel_url(order))
    assert response.status_code == 403
    assert Order.objects.get().status == "pending"


def test_cannot_cancel_other_users_order(customer_client):
    other = UserFactory()
    a = book(stock=5)
    order = place(other, (a, 2))

    response = customer_client.post(cancel_url(order))

    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"
    assert Order.objects.get().status == "pending"
    assert stock_of(a) == 3


def test_unknown_code_not_found(customer_client):
    assert customer_client.post("/api/orders/DH00000000999999/cancel").status_code == 404


# ===== Hủy thành công =====


def test_cancel_pending_order(customer, customer_client, django_capture_on_commit_callbacks):
    a, b = book(stock=5), book(stock=4)
    order = place(customer, (a, 2), (b, 1))
    assert (stock_of(a), stock_of(b)) == (3, 3)
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    with django_capture_on_commit_callbacks(execute=True):
        response = customer_client.post(cancel_url(order))

    assert response.status_code == 200
    data = response.json()
    assert data["code"] == order.code
    assert data["status"] == "cancelled"
    assert data["cancelled_at"] is not None
    # Hoàn tồn kho (BR07), xóa purchase, xóa bộ nhớ đệm gợi ý
    assert (stock_of(a), stock_of(b)) == (5, 4)
    assert purchases(customer) == []
    assert cache.get(user_home_cache_key(customer.id)) is None
    order.refresh_from_db()
    assert order.cancelled_at is not None
    assert order.completed_at is None


def test_keep_purchase_if_another_active_order_has_book(customer, customer_client):
    shared, only_here = book(), book()
    place(customer, (shared, 1))
    order = place(customer, (shared, 1), (only_here, 1))

    customer_client.post(cancel_url(order))

    # shared còn nằm trong đơn kia (chưa hủy) nên giữ nguyên cả hai dòng; only_here bị xóa
    assert purchases(customer) == [shared.id, shared.id]


@pytest.mark.parametrize("other_status", ["confirmed", "shipping", "completed"])
def test_keep_purchase_for_any_non_cancelled_order(customer, customer_client, other_status):
    shared = book()
    first = place(customer, (shared, 1))
    set_status(first, other_status)
    order = place(customer, (shared, 1))

    customer_client.post(cancel_url(order))

    assert purchases(customer) == [shared.id, shared.id]


def test_delete_purchase_if_other_order_with_book_is_cancelled(customer, customer_client):
    shared = book()
    first = place(customer, (shared, 1))
    customer_client.post(cancel_url(first))
    # Mua lại rồi hủy lần nữa: đơn còn lại chứa sách đã bị hủy nên xóa purchase
    second = place(customer, (shared, 1))
    assert purchases(customer) == [shared.id]

    customer_client.post(cancel_url(second))

    assert purchases(customer) == []


def test_other_users_purchases_untouched(customer, customer_client):
    a = book()
    other = UserFactory()
    place(other, (a, 1))
    order = place(customer, (a, 1))

    customer_client.post(cancel_url(order))

    assert purchases(other) == [a.id]


def test_other_interactions_untouched(customer, customer_client):
    a = book()
    UserInteraction.objects.create(user=customer, book=a, type="view")
    UserInteraction.objects.create(user=customer, book=a, type="cart")
    order = place(customer, (a, 1))

    customer_client.post(cancel_url(order))

    kinds = sorted(UserInteraction.objects.filter(user=customer).values_list("type", flat=True))
    assert kinds == ["cart", "view"]


def test_hidden_book_stock_restored(customer, customer_client):
    a = book(stock=5)
    order = place(customer, (a, 2))
    Book.objects.filter(pk=a.pk).update(is_active=False)

    customer_client.post(cancel_url(order))

    assert stock_of(a) == 5


def test_cancel_does_not_touch_book_updated_at(customer, customer_client):
    a = book(stock=5)
    before = a.updated_at
    order = place(customer, (a, 2))
    customer_client.post(cancel_url(order))
    a.refresh_from_db()
    assert a.updated_at == before


# ===== Không hủy được (BR09) =====


@pytest.mark.parametrize("status", ["confirmed", "shipping", "completed", "cancelled"])
def test_customer_cannot_cancel_non_pending(customer, customer_client, status):
    a = book(stock=5)
    order = place(customer, (a, 2))
    set_status(order, status)
    cache.set(user_home_cache_key(customer.id), ["cũ"])

    response = customer_client.post(cancel_url(order))

    assert response.status_code == 400
    assert error_code(response) == "CANNOT_CANCEL"
    assert response.json()["error"]["details"] == {"status": status}
    order.refresh_from_db()
    assert order.status == status
    assert stock_of(a) == 3
    assert purchases(customer) == [a.id]
    assert cache.get(user_home_cache_key(customer.id)) == ["cũ"]


def test_cancel_twice_restores_stock_once(customer, customer_client):
    a = book(stock=5)
    order = place(customer, (a, 2))
    assert customer_client.post(cancel_url(order)).status_code == 200
    response = customer_client.post(cancel_url(order))
    assert error_code(response) == "CANNOT_CANCEL"
    assert stock_of(a) == 5


# ===== Service dùng chung (phần quản trị viên ở B09) =====


def test_service_allows_confirmed_for_admin_statuses(customer):
    a = book(stock=5)
    order = place(customer, (a, 2))
    set_status(order, "confirmed")

    cancel_order(order.id, allowed_statuses={"pending", "confirmed"})

    order.refresh_from_db()
    assert order.status == "cancelled"
    assert stock_of(a) == 5
    assert purchases(customer) == []


def test_service_rejects_status_outside_allowed(customer):
    order = place(customer, (book(), 1))
    set_status(order, "shipping")
    with pytest.raises(Exception) as exc:
        cancel_order(order.id, allowed_statuses={"pending", "confirmed"})
    assert exc.value.error_code == "CANNOT_CANCEL"
