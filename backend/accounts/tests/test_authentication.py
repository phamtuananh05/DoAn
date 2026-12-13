"""Lớp xác thực kiểm tra is_active ở mỗi request (BR02) và hàm blacklist toàn bộ token."""

from datetime import timedelta

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.utils import aware_utcnow

from accounts.factories import UserFactory
from accounts.models import User
from accounts.services import blacklist_all_refresh_tokens
from accounts.tests.helpers import COOKIE_NAME, XRW, do_login, error_code, refresh_cookie_value

pytestmark = pytest.mark.django_db


def bearer(client, token):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def test_valid_access_token_authenticates(user):
    client = bearer(APIClient(), AccessToken.for_user(user))
    assert client.get("/api/me").status_code == 200


def test_locked_user_with_valid_access_token_gets_403(user):
    """Access token còn hạn nhưng tài khoản vừa bị khóa → 403 ACCOUNT_LOCKED ngay."""
    client = bearer(APIClient(), AccessToken.for_user(user))
    User.objects.filter(pk=user.pk).update(is_active=False)
    response = client.get("/api/me")
    assert response.status_code == 403
    assert error_code(response) == "ACCOUNT_LOCKED"


def test_deleted_user_token_is_invalid(user):
    token = AccessToken.for_user(user)
    user.delete()
    response = bearer(APIClient(), token).get("/api/me")
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def test_token_without_user_claim_is_invalid(user):
    token = AccessToken.for_user(user)
    del token["user_id"]
    response = bearer(APIClient(), token).get("/api/me")
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def test_garbage_token_is_invalid():
    response = bearer(APIClient(), "token-rac").get("/api/me")
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def issued_ahead(token, seconds):
    """Giả lập đồng hồ server bị lùi sau khi cấp token: iat nằm sau thời điểm hiện tại."""
    token.set_iat(at_time=aware_utcnow() + timedelta(seconds=seconds))
    return token


def test_access_token_tolerates_clock_stepping_back(user):
    """Đồng hồ VM lùi ~1 giây giữa lúc cấp và lúc dùng token không được gây 401 (LEEWAY)."""
    client = bearer(APIClient(), issued_ahead(AccessToken.for_user(user), 2))
    assert client.get("/api/me").status_code == 200


def test_access_token_iat_beyond_leeway_is_invalid(user):
    client = bearer(APIClient(), issued_ahead(AccessToken.for_user(user), 60))
    response = client.get("/api/me")
    assert response.status_code == 401
    assert error_code(response) == "TOKEN_INVALID"


def test_refresh_token_tolerates_clock_stepping_back(user):
    client = APIClient()
    client.cookies[COOKIE_NAME] = str(issued_ahead(RefreshToken.for_user(user), 2))
    assert client.post("/api/auth/refresh", **XRW).status_code == 200


def test_blacklist_all_refresh_tokens_revokes_every_session(user):
    """Chuẩn bị cho B09: khóa tài khoản phải vô hiệu hóa mọi refresh token."""
    clients = [APIClient(), APIClient()]
    tokens = [refresh_cookie_value(do_login(c)) for c in clients]
    other = UserFactory()
    other_token = RefreshToken.for_user(other)

    blacklist_all_refresh_tokens(user)
    blacklist_all_refresh_tokens(user)  # gọi lại không lỗi

    for client, token in zip(clients, tokens, strict=True):
        client.cookies[COOKIE_NAME] = token
        response = client.post("/api/auth/refresh", **XRW)
        assert response.status_code == 401
        assert error_code(response) == "TOKEN_INVALID"

    # Người dùng khác không bị ảnh hưởng
    other_client = APIClient()
    other_client.cookies[COOKIE_NAME] = str(other_token)
    assert other_client.post("/api/auth/refresh", **XRW).status_code == 200
