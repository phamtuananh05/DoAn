"""Tạo tài khoản khách demo cho lệnh setup_demo (B23)."""

import pytest

from accounts.factories import UserFactory
from accounts.models import User
from accounts.services import DemoCustomerError, ensure_demo_customer

pytestmark = pytest.mark.django_db


def test_creates_customer():
    user, created = ensure_demo_customer(
        email=" KhachThu@Example.com ", password="MatKhau@123", full_name=" Khách Thử "
    )
    assert created is True
    assert (user.email, user.full_name, user.role) == (
        "khachthu@example.com",
        "Khách Thử",
        User.Role.CUSTOMER,
    )
    assert user.check_password("MatKhau@123")
    assert user.is_simulated is False


def test_existing_account_is_kept_unchanged():
    existing = UserFactory(email="khachthu@example.com", password="CuMatKhau@1", full_name="Cũ")
    user, created = ensure_demo_customer(
        email="KHACHTHU@example.com", password="MoiMatKhau@1", full_name="Mới"
    )
    assert created is False
    assert user.pk == existing.pk
    user.refresh_from_db()
    assert user.check_password("CuMatKhau@1")
    assert user.full_name == "Cũ"


@pytest.mark.parametrize(
    ("password", "full_name"), [("1234", "Khách"), ("12345678", "Khách"), ("MatKhau@1", " ")]
)
def test_invalid_values_rejected(password, full_name):
    with pytest.raises(DemoCustomerError):
        ensure_demo_customer(email="a@example.com", password=password, full_name=full_name)
    assert not User.objects.exists()
