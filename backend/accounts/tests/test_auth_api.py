"""Đăng ký, đăng nhập, refresh, đăng xuất (03-api.md mục 1.2, 2; BR01, BR02, BR13)."""

from datetime import timedelta

import pytest
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from accounts.factories import UserFactory
from accounts.models import User
from accounts.tests.helpers import (
    COOKIE_NAME,
    XRW,
    do_login,
    error_code,
    is_cookie_cleared,
    refresh_cookie_value,
)
from catalog.factories import CategoryFactory

pytestmark = pytest.mark.django_db


# ===== Đăng ký =====


def register(client, **overrides):
    payload = {"email": "moi@example.com", "password": "matkhau123", "full_name": "Trần Thị Bình"}
    payload.update(overrides)
    return client.post("/api/auth/register", payload)


def test_register_creates_customer_without_tokens(client):
    response = register(client, email="  Moi@Example.COM ")
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "moi@example.com"
    assert body["role"] == "customer"
    assert "access" not in body and "refresh" not in body and "password" not in body
    assert COOKIE_NAME not in response.cookies
    user = User.objects.get(email="moi@example.com")
    assert user.check_password("matkhau123")
    assert user.full_name == "Trần Thị Bình"


def test_register_strips_full_name(client):
    register(client, full_name="  Trần Thị Bình  ")
    assert User.objects.get(email="moi@example.com").full_name == "Trần Thị Bình"


def test_register_with_preferred_categories(client):
    """BR13: thể loại quan tâm của khách vãng lai được chuyển vào tài khoản."""
    c1, c2 = CategoryFactory(), CategoryFactory()
    response = register(client, preferred_category_ids=[c1.id, c2.id, c1.id])
    assert response.status_code == 201
    user = User.objects.get(email="moi@example.com")
    assert set(user.preferred_categories.values_list("id", flat=True)) == {c1.id, c2.id}


def test_register_with_unknown_category_is_rejected(client):
    c1 = CategoryFactory()
    response = register(client, preferred_category_ids=[c1.id, 99999])
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert "preferred_category_ids" in response.json()["error"]["details"]
    assert not User.objects.filter(email="moi@example.com").exists()


def test_register_duplicate_email_case_insensitive(client, user):
    """BR01: email duy nhất, không phân biệt hoa thường."""
    response = register(client, email="AN@Example.com")
    assert response.status_code == 400
    assert error_code(response) == "EMAIL_EXISTS"
    assert User.objects.filter(email__iexact="an@example.com").count() == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("password", "abc1234"),  # 7 ký tự
        ("password", "12345678"),  # toàn chữ số
        ("full_name", "   "),
        ("full_name", "a" * 101),
        ("email", "khong-phai-email"),
    ],
)
def test_register_validation(client, field, value):
    response = register(client, **{field: value})
    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert field in response.json()["error"]["details"]


@pytest.mark.parametrize("field", ["email", "password", "full_name"])
def test_register_required_fields(client, field):
    payload = {"email": "moi@example.com", "password": "matkhau123", "full_name": "Bình"}
    del payload[field]
    response = client.post("/api/auth/register", payload)
    assert response.status_code == 400
    assert field in response.json()["error"]["details"]


# ===== Đăng nhập =====


def test_login_sets_httponly_cookie_and_no_refresh_in_body(client, user):
    response = do_login(client)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access", "user"}
    assert body["user"]["email"] == "an@example.com"
    assert body["user"]["role"] == "customer"
    assert "refresh" not in response.content.decode()

    cookie = response.cookies[COOKIE_NAME]
    assert cookie.value
    assert cookie["httponly"]
    assert cookie["samesite"] == "Strict"
    assert cookie["path"] == "/api/auth/"
    assert int(cookie["max-age"]) == 7 * 24 * 3600
    # Refresh token không bao giờ xuất hiện trong body
    assert cookie.value not in response.content.decode()


def test_login_access_token_works(client, user):
    access = do_login(client).json()["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    response = client.get("/api/me")
    assert response.status_code == 200
    assert response.json()["email"] == "an@example.com"


def test_login_email_case_insensitive(client, user):
    assert do_login(client, email="  AN@EXAMPLE.com ").status_code == 200


def test_login_wrong_password(client, user):
    response = do_login(client, password="saimatkhau1")
    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"
    assert COOKIE_NAME not in response.cookies


def test_login_unknown_email(client):
    response = do_login(client, email="khongco@example.com")
    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"


def test_login_locked_account(client):
    """BR02: tài khoản bị khóa không đăng nhập được."""
    UserFactory(email="an@example.com", is_active=False)
    response = do_login(client)
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert COOKIE_NAME not in response.cookies


def test_login_locked_account_wrong_password_does_not_reveal_lock(client):
    UserFactory(email="an@example.com", is_active=False)
    response = do_login(client, password="saimatkhau1")
    assert response.status_code == 401
    assert error_code(response) == "INVALID_CREDENTIALS"


def test_login_admin_returns_role(client):
    from accounts.factories import AdminFactory

    AdminFactory(email="admin@example.com")
    response = do_login(client, email="admin@example.com")
    assert response.json()["user"]["role"] == "admin"


def test_login_ignores_expired_authorization_header(client, user):
    """API công khai đăng nhập không đọc header Authorization."""
    client.credentials(HTTP_AUTHORIZATION="Bearer token-rac")
    assert do_login(client).status_code == 200


# ===== Refresh =====


def test_refresh_rotates_token_and_old_one_is_rejected(client, user):
    old = refresh_cookie_value(do_login(client))

    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 200
    assert set(response.json()) == {"access"}
    new = refresh_cookie_value(response)
    assert new and new != old
    assert response.cookies[COOKIE_NAME]["httponly"]
    assert response.cookies[COOKIE_NAME]["path"] == "/api/auth/"

    # Dùng lại token cũ: đã bị blacklist sau khi xoay vòng
    client.cookies[COOKIE_NAME] = old
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"
    assert is_cookie_cleared(response)

    # Token mới vẫn dùng được
    client.cookies[COOKIE_NAME] = new
    assert client.post("/api/auth/refresh", **XRW).status_code == 200


def test_refresh_new_access_token_works(client, user):
    do_login(client)
    access = client.post("/api/auth/refresh", **XRW).json()["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert client.get("/api/me").status_code == 200


def test_refresh_without_header_is_rejected_and_cookie_kept(client, user):
    do_login(client)
    response = client.post("/api/auth/refresh")
    assert response.status_code == 403
    assert error_code(response) == "CSRF_HEADER_MISSING"
    # Không xóa cookie: request có thể do trang web lạ gửi
    assert COOKIE_NAME not in response.cookies
    # Phiên vẫn còn dùng được
    assert client.post("/api/auth/refresh", **XRW).status_code == 200


def test_refresh_without_cookie(client):
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 401
    assert error_code(response) == "NOT_AUTHENTICATED"


def test_refresh_with_garbage_cookie(client):
    client.cookies[COOKIE_NAME] = "khong-phai-token"
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"
    assert is_cookie_cleared(response)


def test_refresh_locked_account(client, user):
    """BR02: tài khoản bị khóa không làm mới được token, cookie bị xóa."""
    do_login(client)
    User.objects.filter(pk=user.pk).update(is_active=False)
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert is_cookie_cleared(response)


def test_refresh_ignores_expired_access_token_in_header(client, user):
    do_login(client)
    expired = AccessToken.for_user(user)
    expired.set_exp(lifetime=-timedelta(minutes=1))
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {expired}")
    assert client.post("/api/auth/refresh", **XRW).status_code == 200


# ===== Đăng xuất =====


def test_logout_blacklists_token_and_clears_cookie(client, user):
    token = refresh_cookie_value(do_login(client))
    response = client.post("/api/auth/logout", **XRW)
    assert response.status_code == 204
    assert is_cookie_cleared(response)
    assert response.cookies[COOKIE_NAME]["path"] == "/api/auth/"

    client.cookies[COOKIE_NAME] = token
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def test_logout_without_header_is_rejected_and_cookie_kept(client, user):
    do_login(client)
    response = client.post("/api/auth/logout")
    assert response.status_code == 403
    assert error_code(response) == "CSRF_HEADER_MISSING"
    assert COOKIE_NAME not in response.cookies
    assert client.post("/api/auth/refresh", **XRW).status_code == 200


def test_logout_without_cookie_still_succeeds(client):
    response = client.post("/api/auth/logout", **XRW)
    assert response.status_code == 204
    assert is_cookie_cleared(response)


def test_logout_with_garbage_cookie_still_succeeds(client):
    client.cookies[COOKIE_NAME] = "khong-phai-token"
    response = client.post("/api/auth/logout", **XRW)
    assert response.status_code == 204
    assert is_cookie_cleared(response)


def test_refresh_blacklisted_token_of_locked_account(client, user):
    """Quản trị viên khóa thì mọi refresh token bị blacklist; refresh vẫn báo ACCOUNT_LOCKED."""
    raw = refresh_cookie_value(do_login(client))
    User.objects.filter(pk=user.pk).update(is_active=False)
    RefreshToken(raw).blacklist()
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"
    assert is_cookie_cleared(response)


@pytest.mark.parametrize("kind", ["bad_signature", "access_token"])
def test_refresh_forged_token_of_locked_account_does_not_reveal_lock(client, user, kind):
    token = RefreshToken.for_user(user)
    User.objects.filter(pk=user.pk).update(is_active=False)
    raw = str(token)[:-4] + "abcd" if kind == "bad_signature" else str(token.access_token)
    client.cookies[COOKIE_NAME] = raw
    response = client.post("/api/auth/refresh", **XRW)
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"
