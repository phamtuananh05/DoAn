"""API quản trị người dùng (03-api.md mục 1.2, 10.2, UC23; BR02, BR12)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from accounts.factories import AdminFactory, UserFactory
from accounts.models import User
from accounts.tests.helpers import (
    COOKIE_NAME,
    XRW,
    do_login,
    error_code,
    is_cookie_cleared,
    refresh_cookie_value,
)
from catalog.tests.conftest import auth_client

pytestmark = pytest.mark.django_db

VN = ZoneInfo("Asia/Ho_Chi_Minh")
LIST_URL = "/api/admin/users"


@pytest.fixture
def admin(db):
    return AdminFactory(email="admin@example.com", full_name="Quản Trị")


@pytest.fixture
def admin_client(admin):
    return auth_client(admin)


def user_url(user_id) -> str:
    return f"/api/admin/users/{user_id}"


def lock(client, user, is_active=False):
    return client.patch(user_url(user.id), {"is_active": is_active}, format="json")


def emails(response) -> list[str]:
    return [row["email"] for row in response.json()["results"]]


def joined(user, day):
    User.objects.filter(pk=user.pk).update(date_joined=datetime(2026, 12, day, 9, tzinfo=VN))


# ===== Danh sách =====


def test_list_newest_first_with_fields(admin_client, admin):
    old = UserFactory(email="cu@example.com", full_name="Khách Cũ", phone="0911111111")
    new = UserFactory(email="moi@example.com")
    joined(admin, 1)
    joined(old, 2)
    joined(new, 3)

    response = admin_client.get(LIST_URL)

    assert response.status_code == 200
    assert emails(response) == ["moi@example.com", "cu@example.com", "admin@example.com"]
    row = response.json()["results"][1]
    assert row == {
        "id": old.id,
        "email": "cu@example.com",
        "full_name": "Khách Cũ",
        "phone": "0911111111",
        "role": "customer",
        "is_active": True,
        "date_joined": "2026-12-02T09:00:00+07:00",
    }
    # Không lộ mật khẩu, địa chỉ
    assert "password" not in row


def test_filter_role_and_is_active(admin_client):
    locked = UserFactory(email="khoa@example.com", is_active=False)
    UserFactory(email="mo@example.com")

    assert emails(admin_client.get(LIST_URL, {"role": "admin"})) == ["admin@example.com"]
    assert emails(admin_client.get(LIST_URL, {"is_active": "false"})) == [locked.email]
    customers_active = admin_client.get(LIST_URL, {"role": "customer", "is_active": "true"})
    assert emails(customers_active) == ["mo@example.com"]


def test_search_email_name_without_accents_and_phone(admin_client):
    UserFactory(email="lan@example.com", full_name="Trần Thị Lan")
    UserFactory(email="minh@example.com", full_name="Lê Minh", phone="0988777666")
    UserFactory(email="khac@example.com", full_name="Người Khác")

    assert emails(admin_client.get(LIST_URL, {"search": "tran thi"})) == ["lan@example.com"]
    assert emails(admin_client.get(LIST_URL, {"search": "777666"})) == ["minh@example.com"]
    assert emails(admin_client.get(LIST_URL, {"search": "MINH@"})) == ["minh@example.com"]


@pytest.mark.parametrize("params", [{"role": "boss"}, {"is_active": "1"}, {"is_active": "yes"}])
def test_invalid_params_400(admin_client, params):
    response = admin_client.get(LIST_URL, params)
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"


def test_list_is_paginated(admin_client):
    for _ in range(3):
        UserFactory()
    data = admin_client.get(LIST_URL, {"page_size": 2}).json()
    assert data["count"] == 4
    assert len(data["results"]) == 2


# ===== Khóa, mở khóa =====


def test_lock_blocks_refresh_and_old_access_token(admin_client):
    UserFactory(email="an@example.com")
    session = APIClient()
    access = do_login(session).json()["access"]
    session.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert session.get("/api/me").status_code == 200
    user = User.objects.get(email="an@example.com")

    response = lock(admin_client, user)

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    user.refresh_from_db()
    assert user.is_active is False
    # Access token còn hạn bị chặn ngay
    me = session.get("/api/me")
    assert me.status_code == 403
    assert error_code(me) == "ACCOUNT_LOCKED"
    # Refresh token (đã bị blacklist) trả 403 ACCOUNT_LOCKED và xóa cookie
    refreshed = session.post("/api/auth/refresh", **XRW)
    assert refreshed.status_code == 403
    assert error_code(refreshed) == "ACCOUNT_LOCKED"
    assert is_cookie_cleared(refreshed)


def test_lock_blacklists_every_refresh_token(admin_client):
    user = UserFactory(email="an@example.com")
    do_login(APIClient())
    do_login(APIClient())
    other = UserFactory(email="khac@example.com")
    do_login(APIClient(), email="khac@example.com")

    lock(admin_client, user)

    mine = OutstandingToken.objects.filter(user=user)
    assert mine.count() == 2
    assert BlacklistedToken.objects.filter(token__user=user).count() == 2
    assert not BlacklistedToken.objects.filter(token__user=other).exists()


def test_unlock_requires_new_login(admin_client):
    UserFactory(email="an@example.com")
    session = APIClient()
    old_cookie = refresh_cookie_value(do_login(session))
    user = User.objects.get(email="an@example.com")
    lock(admin_client, user)

    response = lock(admin_client, user, is_active=True)

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    # Token cũ không được khôi phục
    session.cookies[COOKIE_NAME] = old_cookie
    refreshed = session.post("/api/auth/refresh", **XRW)
    assert refreshed.status_code == 401
    assert error_code(refreshed) == "TOKEN_INVALID"
    # Đăng nhập lại được
    login = do_login(APIClient())
    assert login.status_code == 200


def test_locked_user_cannot_login_until_unlocked(admin_client):
    user = UserFactory(email="an@example.com")
    lock(admin_client, user)
    assert error_code(do_login(APIClient())) == "ACCOUNT_LOCKED"
    lock(admin_client, user, is_active=True)
    assert do_login(APIClient()).status_code == 200


def test_cannot_lock_self(admin_client, admin):
    response = lock(admin_client, admin)
    assert response.status_code == 400
    assert error_code(response) == "CANNOT_LOCK_SELF"
    admin.refresh_from_db()
    assert admin.is_active is True
    assert admin_client.get(LIST_URL).status_code == 200


def test_unlock_self_is_noop(admin_client, admin):
    response = lock(admin_client, admin, is_active=True)
    assert response.status_code == 200
    assert response.json()["is_active"] is True


def test_can_lock_other_admin(admin_client):
    other = AdminFactory()
    other_client = auth_client(other)

    response = lock(admin_client, other)

    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    blocked = other_client.get(LIST_URL)
    assert blocked.status_code == 403
    assert error_code(blocked) == "ACCOUNT_LOCKED"


def test_lock_twice_is_ok(admin_client):
    user = UserFactory()
    assert lock(admin_client, user).status_code == 200
    assert lock(admin_client, user).status_code == 200
    user.refresh_from_db()
    assert user.is_active is False


def test_unknown_user_404(admin_client):
    response = admin_client.patch(user_url(999999), {"is_active": False}, format="json")
    assert response.status_code == 404
    assert error_code(response) == "NOT_FOUND"


@pytest.mark.parametrize("body", [{}, {"is_active": None}, {"is_active": "abc"}])
def test_invalid_body_400(admin_client, body):
    user = UserFactory()
    response = admin_client.patch(user_url(user.id), body, format="json")
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    user.refresh_from_db()
    assert user.is_active is True


def test_only_is_active_changes(admin_client):
    user = UserFactory(full_name="Giữ Nguyên", role="customer")
    admin_client.patch(
        user_url(user.id),
        {"is_active": False, "role": "admin", "full_name": "Đổi"},
        format="json",
    )
    user.refresh_from_db()
    assert (user.is_active, user.role, user.full_name) == (False, "customer", "Giữ Nguyên")


@pytest.mark.parametrize("method", ["get", "delete", "put"])
def test_other_methods_not_allowed(admin_client, method):
    user = UserFactory()
    assert getattr(admin_client, method)(user_url(user.id)).status_code == 405
    assert User.objects.filter(pk=user.pk).exists()
