import pytest

from accounts.factories import AdminFactory
from catalog.tests.conftest import auth_client


@pytest.fixture
def admin_client(db):
    return auth_client(AdminFactory())
