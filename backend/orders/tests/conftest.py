import pytest
from rest_framework.test import APIClient

from accounts.factories import AdminFactory, UserFactory
from catalog.tests.conftest import auth_client


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def customer(db):
    return UserFactory(
        email="khach@example.com",
        full_name="Trần Thị Khách",
        phone="0912345678",
        address="12 Trần Phú, Hà Đông, Hà Nội",
    )


@pytest.fixture
def customer_client(customer):
    return auth_client(customer)


@pytest.fixture
def admin_client(db):
    return auth_client(AdminFactory())
