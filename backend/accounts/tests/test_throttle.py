"""Giới hạn tần suất đăng nhập, đăng ký theo IP (01-yeu-cau.md mục 6)."""

import pytest
from rest_framework.test import APIClient

from accounts.factories import DEFAULT_PASSWORD
from accounts.tests.helpers import do_login, error_code

pytestmark = [pytest.mark.django_db, pytest.mark.throttle]


def test_login_limited_to_10_per_minute(user):
    client = APIClient()
    for _ in range(10):
        assert do_login(client, password="saimatkhau1").status_code == 401
    response = do_login(client)
    assert response.status_code == 429
    assert error_code(response) == "TOO_MANY_REQUESTS"
    assert response.json()["error"]["details"]["retry_after"] > 0
    assert "Retry-After" in response.headers


def test_login_limit_is_per_ip(user):
    for _ in range(10):
        do_login(APIClient(), password="saimatkhau1")
    other_ip = APIClient(REMOTE_ADDR="10.0.0.2")
    assert do_login(other_ip).status_code == 200


def test_register_limited_to_5_per_minute():
    client = APIClient()
    for i in range(5):
        response = client.post(
            "/api/auth/register",
            {"email": f"u{i}@example.com", "password": "matkhau123", "full_name": "Bình"},
        )
        assert response.status_code == 201
    response = client.post(
        "/api/auth/register",
        {"email": "u9@example.com", "password": "matkhau123", "full_name": "Bình"},
    )
    assert response.status_code == 429
    assert error_code(response) == "TOO_MANY_REQUESTS"


def test_login_and_register_counted_separately(user):
    client = APIClient()
    for _ in range(10):
        do_login(client, password="saimatkhau1")
    response = client.post(
        "/api/auth/register",
        {"email": "moi@example.com", "password": "matkhau123", "full_name": "Bình"},
    )
    assert response.status_code == 201


# ===== IP sau Nginx (B23): Nginx ghi đè X-Forwarded-For bằng $remote_addr, DRF_NUM_PROXIES=1 =====


@pytest.fixture
def behind_nginx(settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}


def login_from(xff, password="saimatkhau1"):
    """Request đi qua Nginx: REMOTE_ADDR luôn là IP của Nginx."""
    client = APIClient(REMOTE_ADDR="172.18.0.10", HTTP_X_FORWARDED_FOR=xff)
    return do_login(client, password=password)


def test_behind_nginx_limit_is_per_client_ip(user, behind_nginx):
    for _ in range(10):
        assert login_from("1.1.1.1").status_code == 401
    assert login_from("1.1.1.1").status_code == 429
    # Khách khác sau cùng Nginx không bị chặn chung
    assert login_from("2.2.2.2", password=DEFAULT_PASSWORD).status_code == 200


def test_behind_nginx_spoofed_prefix_does_not_bypass_limit(user, behind_nginx):
    for _ in range(10):
        login_from("1.1.1.1")
    # Client tự thêm IP giả phía trước; DRF chỉ tin phần tử cuối do proxy đặt
    assert login_from("9.9.9.9, 1.1.1.1").status_code == 429


def test_without_proxy_forwarded_header_is_ignored(user):
    # DRF_NUM_PROXIES=0 (phát triển): đổi X-Forwarded-For không lách được giới hạn
    for i in range(10):
        do_login(APIClient(HTTP_X_FORWARDED_FOR=f"10.0.0.{i}"), password="saimatkhau1")
    response = do_login(APIClient(HTTP_X_FORWARDED_FOR="10.9.9.9"), password="saimatkhau1")
    assert response.status_code == 429
