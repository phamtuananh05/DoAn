import pytest
from rest_framework.test import APIClient

from accounts.factories import UserFactory


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def user(db):
    return UserFactory(email="an@example.com", full_name="Nguyễn Văn An")
