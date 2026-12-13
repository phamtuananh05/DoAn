import pytest
from rest_framework.test import APIClient

from accounts.factories import AdminFactory, UserFactory
from catalog.tests.conftest import auth_client


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def customer(db):
    return UserFactory(full_name="Trần Thị Khách")


@pytest.fixture
def customer_client(customer):
    return auth_client(customer)


@pytest.fixture
def admin_client(db):
    return auth_client(AdminFactory())
