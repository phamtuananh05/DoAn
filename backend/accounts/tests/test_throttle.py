"""Giới hạn tần suất đăng nhập, đăng ký theo IP (01-yeu-cau.md mục 6)."""

import pytest
from rest_framework.test import APIClient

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
