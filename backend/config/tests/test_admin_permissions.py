"""Mọi API quản trị (🛠, 03-api.md mục 1.3, 10): chỉ role = admin.

Chưa đăng nhập → 401 NOT_AUTHENTICATED; khách hàng → 403 PERMISSION_DENIED;
quản trị viên bị khóa → 403 ACCOUNT_LOCKED. Thêm endpoint quản trị mới thì thêm vào ENDPOINTS.
"""

import pytest
from rest_framework.test import APIClient

from accounts.factories import AdminFactory, UserFactory
from accounts.models import User
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Book, Category
from catalog.tests.conftest import auth_client
from orders.factories import OrderFactory
from orders.models import Order
from reviews.factories import ReviewFactory

pytestmark = pytest.mark.django_db

# (phương thức, đường dẫn; {book}, {category}, ... thay bằng id thật, {order} bằng mã đơn)
ENDPOINTS = [
    ("get", "/api/admin/books"),
    ("post", "/api/admin/books"),
    ("get", "/api/admin/books/{book}"),
    ("patch", "/api/admin/books/{book}"),
    ("post", "/api/admin/books/{book}/cover"),
    ("get", "/api/admin/categories"),
    ("post", "/api/admin/categories"),
    ("patch", "/api/admin/categories/{category}"),
    ("delete", "/api/admin/categories/{category}"),
    ("get", "/api/admin/authors"),
    ("post", "/api/admin/authors"),
    ("patch", "/api/admin/authors/{author}"),
    ("delete", "/api/admin/authors/{author}"),
    ("get", "/api/admin/publishers"),
    ("post", "/api/admin/publishers"),
    ("patch", "/api/admin/publishers/{publisher}"),
    ("delete", "/api/admin/publishers/{publisher}"),
    ("get", "/api/admin/orders"),
    ("get", "/api/admin/orders/{order}"),
    ("patch", "/api/admin/orders/{order}/status"),
    ("get", "/api/admin/users"),
    ("patch", "/api/admin/users/{user}"),
    ("get", "/api/admin/reviews"),
    ("patch", "/api/admin/reviews/{review}"),
    ("get", "/api/admin/stats/overview"),
    ("get", "/api/admin/stats/revenue"),
    ("get", "/api/admin/stats/top-books"),
    ("get", "/api/admin/stats/orders-by-status"),
]


@pytest.fixture
def ids():
    return {
        "book": BookFactory().id,
        "category": CategoryFactory().id,
        "author": AuthorFactory().id,
        "publisher": PublisherFactory().id,
        "order": OrderFactory().code,
        "user": UserFactory().id,
        "review": ReviewFactory().id,
    }


def call(client, method, path, ids):
    return getattr(client, method)(path.format(**ids), {}, format="json")


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_anonymous_gets_401(method, path, ids):
    response = call(APIClient(), method, path, ids)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_customer_gets_403(method, path, ids):
    response = call(auth_client(UserFactory()), method, path, ids)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.parametrize("method, path", ENDPOINTS)
def test_locked_admin_gets_403(method, path, ids):
    admin = AdminFactory()
    client = auth_client(admin)
    admin.is_active = False
    admin.save(update_fields=["is_active"])
    response = call(client, method, path, ids)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_customer_cannot_change_data(ids):
    client = auth_client(UserFactory())
    client.delete(f"/api/admin/categories/{ids['category']}")
    client.patch(f"/api/admin/books/{ids['book']}", {"title": "Bị sửa"}, format="json")
    assert Category.objects.filter(pk=ids["category"]).exists()
    assert Book.objects.get(pk=ids["book"]).title != "Bị sửa"
    client.patch(f"/api/admin/orders/{ids['order']}/status", {"status": "confirmed"}, format="json")
    client.patch(f"/api/admin/users/{ids['user']}", {"is_active": False}, format="json")
    assert Order.objects.get(code=ids["order"]).status == "pending"
    assert User.objects.get(pk=ids["user"]).is_active
