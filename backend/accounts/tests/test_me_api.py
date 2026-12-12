"""Thông tin cá nhân, đổi mật khẩu, thể loại quan tâm (03-api.md mục 2)."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.factories import DEFAULT_PASSWORD, UserFactory, UserPreferredCategoryFactory
from accounts.models import User
from accounts.tests.helpers import (
    COOKIE_NAME,
    XRW,
    do_login,
    error_code,
    refresh_cookie_value,
)
from catalog.factories import CategoryFactory
from recommendations.services import user_home_cache_key

pytestmark = pytest.mark.django_db


@pytest.fixture
def auth_client(client, user):
    client.force_authenticate(user)
    return client


# ===== /api/me =====


def test_me_requires_login(client):
    response = client.get("/api/me")
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


def test_get_me(auth_client, user):
    body = auth_client.get("/api/me").json()
    assert set(body) == {"id", "email", "full_name", "phone", "address", "role", "date_joined"}
    assert body["id"] == user.id


def test_patch_me_updates_allowed_fields(auth_client, user):
    response = auth_client.patch(
        "/api/me",
        {"full_name": "  Lê Văn Cường ", "phone": "0912345678", "address": "12 Lý Thường Kiệt"},
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.full_name == "Lê Văn Cường"
    assert user.phone == "0912345678"
    assert user.address == "12 Lý Thường Kiệt"


def test_patch_me_ignores_protected_fields(auth_client, user):
    auth_client.patch("/api/me", {"email": "khac@example.com", "role": "admin", "is_active": False})
    user.refresh_from_db()
    assert user.email == "an@example.com"
    assert user.role == "customer"
    assert user.is_active


def test_patch_me_can_clear_phone(auth_client, user):
    user.phone = "0912345678"
    user.save()
    assert auth_client.patch("/api/me", {"phone": ""}).status_code == 200
    user.refresh_from_db()
    assert user.phone == ""


@pytest.mark.parametrize("phone", ["091234567", "09123456789", "1912345678", "09123a5678"])
def test_patch_me_invalid_phone(auth_client, phone):
    response = auth_client.patch("/api/me", {"phone": phone})
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert "phone" in response.json()["error"]["details"]


@pytest.mark.parametrize("full_name", ["", "   ", "a" * 101])
def test_patch_me_invalid_full_name(auth_client, full_name):
    response = auth_client.patch("/api/me", {"full_name": full_name})
    assert response.status_code == 400
    assert "full_name" in response.json()["error"]["details"]


def test_patch_me_address_too_long(auth_client):
    response = auth_client.patch("/api/me", {"address": "a" * 256})
    assert response.status_code == 400
    assert "address" in response.json()["error"]["details"]


# ===== Đổi mật khẩu =====


def test_change_password_keeps_current_session_and_revokes_others(user):
    """Phiên A đổi mật khẩu: refresh của phiên B bị từ chối, phiên A vẫn dùng được."""
    session_a, session_b = APIClient(), APIClient()
    access_a = do_login(session_a).json()["access"]
    token_b = refresh_cookie_value(do_login(session_b))

    session_a.credentials(HTTP_AUTHORIZATION=f"Bearer {access_a}")
    response = session_a.post(
        "/api/me/change-password",
        {"old_password": DEFAULT_PASSWORD, "new_password": "matkhaumoi1"},
    )
    assert response.status_code == 200
    assert set(response.json()) == {"access"}
    cookie = response.cookies[COOKIE_NAME]
    assert cookie.value and cookie["httponly"] and cookie["path"] == "/api/auth/"

    # Phiên B: refresh token cũ bị vô hiệu hóa
    session_b.cookies[COOKIE_NAME] = token_b
    response_b = session_b.post("/api/auth/refresh", **XRW)
    assert response_b.status_code == 401
    assert error_code(response_b) == "TOKEN_INVALID"

    # Phiên A: access mới dùng được, cookie mới refresh được
    session_a.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
    assert session_a.get("/api/me").status_code == 200
    session_a.credentials()
    assert session_a.post("/api/auth/refresh", **XRW).status_code == 200

    # Mật khẩu mới đăng nhập được, mật khẩu cũ thì không
    assert do_login(APIClient(), password="matkhaumoi1").status_code == 200
    assert do_login(APIClient()).status_code == 401


def test_change_password_wrong_old_password(auth_client, user):
    response = auth_client.post(
        "/api/me/change-password",
        {"old_password": "saimatkhau1", "new_password": "matkhaumoi1"},
    )
    assert response.status_code == 400
    assert error_code(response) == "WRONG_PASSWORD"
    assert COOKIE_NAME not in response.cookies
    user.refresh_from_db()
    assert user.check_password(DEFAULT_PASSWORD)


@pytest.mark.parametrize("new_password", ["abc1234", "123456789"])
def test_change_password_validates_new_password(auth_client, user, new_password):
    response = auth_client.post(
        "/api/me/change-password",
        {"old_password": DEFAULT_PASSWORD, "new_password": new_password},
    )
    assert response.status_code == 400
    assert "new_password" in response.json()["error"]["details"]
    user.refresh_from_db()
    assert user.check_password(DEFAULT_PASSWORD)


def test_change_password_requires_login(client):
    assert client.post("/api/me/change-password", {}).status_code == 401


# ===== Thể loại quan tâm =====


def test_get_preferred_categories(auth_client, user):
    category = CategoryFactory(name="Văn học", slug="van-hoc")
    UserPreferredCategoryFactory(user=user, category=category)
    UserPreferredCategoryFactory()  # của người khác
    assert auth_client.get("/api/me/preferred-categories").json() == [
        {"id": category.id, "name": "Văn học", "slug": "van-hoc"}
    ]


def test_put_preferred_categories_replaces_all_and_clears_cache(auth_client, user):
    old, c1, c2 = CategoryFactory(), CategoryFactory(), CategoryFactory()
    UserPreferredCategoryFactory(user=user, category=old)
    cache.set(user_home_cache_key(user.id), [1, 2, 3])

    response = auth_client.put("/api/me/preferred-categories", {"category_ids": [c1.id, c2.id]})
    assert response.status_code == 200
    assert {c["id"] for c in response.json()} == {c1.id, c2.id}
    assert set(user.preferred_categories.values_list("id", flat=True)) == {c1.id, c2.id}
    assert cache.get(user_home_cache_key(user.id)) is None


def test_put_preferred_categories_empty_list(auth_client, user):
    UserPreferredCategoryFactory(user=user)
    response = auth_client.put("/api/me/preferred-categories", {"category_ids": []})
    assert response.status_code == 200
    assert response.json() == []
    assert not user.preferred_categories.exists()


def test_put_preferred_categories_unknown_id_changes_nothing(auth_client, user):
    category = CategoryFactory()
    UserPreferredCategoryFactory(user=user, category=category)
    response = auth_client.put("/api/me/preferred-categories", {"category_ids": [99999]})
    assert response.status_code == 400
    assert "category_ids" in response.json()["error"]["details"]
    assert list(user.preferred_categories.values_list("id", flat=True)) == [category.id]


def test_put_preferred_categories_requires_field(auth_client):
    response = auth_client.put("/api/me/preferred-categories", {})
    assert response.status_code == 400
    assert "category_ids" in response.json()["error"]["details"]


def test_preferred_categories_require_login(client):
    assert client.get("/api/me/preferred-categories").status_code == 401


def test_other_users_not_affected(auth_client, user):
    other = UserFactory()
    UserPreferredCategoryFactory(user=other)
    auth_client.put("/api/me/preferred-categories", {"category_ids": []})
    assert User.objects.get(pk=other.pk).preferred_categories.count() == 1


# ===== Quyền theo vai trò (03-api.md mục 1.3) =====


def test_admin_can_use_me(client):
    from accounts.factories import AdminFactory

    admin = AdminFactory()
    client.force_authenticate(admin)

    assert client.get("/api/me").status_code == 200
    assert client.patch("/api/me", {"full_name": "Quản trị"}).status_code == 200


@pytest.mark.parametrize("method", ["get", "put"])
def test_admin_forbidden_on_preferred_categories(client, method):
    from accounts.factories import AdminFactory

    client.force_authenticate(AdminFactory())

    response = getattr(client, method)("/api/me/preferred-categories", {"category_ids": []})

    assert response.status_code == 403
    assert error_code(response) == "PERMISSION_DENIED"
