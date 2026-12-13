import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.factories import AdminFactory, UserFactory


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def customer(db):
    return UserFactory(email="khach@example.com", full_name="Trần Thị Khách")


@pytest.fixture
def admin(db):
    return AdminFactory(email="admin@example.com")


def auth_client(user) -> APIClient:
    """Client gửi access token thật, đi qua lớp xác thực ActiveUserJWTAuthentication."""
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


@pytest.fixture
def customer_client(customer):
    return auth_client(customer)


@pytest.fixture
def admin_client(admin):
    return auth_client(admin)


@pytest.fixture
def content_changes(monkeypatch):
    """Ghi lại các lần gọi on_book_content_changed (hàm thật để rỗng tới B19)."""
    calls = []
    monkeypatch.setattr("recommendations.services.on_book_content_changed", calls.append)
    return calls


@pytest.fixture
def media_root(settings, tmp_path):
    """Ảnh bìa trong test lưu vào thư mục tạm, không đụng media/ thật."""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path
