import pytest

from catalog.factories import CategoryFactory
from search.factories import SearchLogFactory
from search.models import SearchLog

pytestmark = pytest.mark.django_db


def test_guest_search_log_without_user():
    log = SearchLogFactory(user=None)
    assert log.user is None


def test_delete_user_sets_null():
    log = SearchLogFactory()
    log.user.delete()
    log.refresh_from_db()
    assert log.user is None
    assert SearchLog.objects.count() == 1


def test_delete_category_sets_null():
    log = SearchLogFactory(category=CategoryFactory())
    log.category.delete()
    log.refresh_from_db()
    assert log.category is None
