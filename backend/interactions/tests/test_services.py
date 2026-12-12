"""record_interaction: chỉ ghi cho khách hàng; chống đếm trùng lượt xem."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.utils import timezone

from accounts.factories import AdminFactory, UserFactory
from catalog.factories import BookFactory
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from interactions.services import record_interaction, view_dedup_cache_key

pytestmark = pytest.mark.django_db


@pytest.fixture
def customer():
    return UserFactory()


@pytest.fixture
def book():
    return BookFactory()


def count(user, book, kind="view"):
    return UserInteraction.objects.filter(user=user, book=book, type=kind).count()


def test_records_for_customer(customer, book):
    row = record_interaction(customer, book, "view")

    assert row is not None
    assert count(customer, book) == 1


@pytest.mark.parametrize("user", [None, AnonymousUser()])
def test_skips_guest(book, user):
    assert record_interaction(user, book, "view") is None
    assert UserInteraction.objects.count() == 0


def test_skips_admin(book):
    admin = AdminFactory()
    for kind in ("view", "wishlist", "cart", "purchase"):
        assert record_interaction(admin, book, kind) is None
    assert UserInteraction.objects.count() == 0


def test_view_twice_records_once(customer, book):
    record_interaction(customer, book, "view")
    assert record_interaction(customer, book, "view") is None
    assert count(customer, book) == 1


def test_existing_cache_key_blocks_view(customer, book):
    """Mô phỏng request đồng thời: request kia đã giữ khóa, request này không ghi."""
    cache.add(view_dedup_cache_key(customer.id, book.id), 1, timeout=60)

    assert record_interaction(customer, book, "view") is None
    assert record_interaction(customer, book, "view") is None
    assert count(customer, book) == 0


def test_recent_db_row_blocks_view_when_cache_lost(customer, book):
    """Redis bị xóa dữ liệu nhưng DB đã có lượt xem trong 30 phút: không ghi."""
    UserInteractionFactory(user=customer, book=book, type="view")
    cache.clear()

    assert record_interaction(customer, book, "view") is None
    assert count(customer, book) == 1


def test_old_view_allows_new_row(customer, book):
    old = UserInteractionFactory(user=customer, book=book, type="view")
    old.created_at = timezone.now() - timedelta(minutes=31)
    old.save()

    assert record_interaction(customer, book, "view") is not None
    assert count(customer, book) == 2


def test_cache_key_timeout_from_settings(customer, book, settings, monkeypatch):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "VIEW_DEDUP_MINUTES": 7}
    calls = []
    original_add = cache.add

    def spy(key, value, timeout=None, **kwargs):
        calls.append((key, timeout))
        return original_add(key, value, timeout=timeout, **kwargs)

    monkeypatch.setattr(cache, "add", spy)
    record_interaction(customer, book, "view")

    assert calls == [(view_dedup_cache_key(customer.id, book.id), 7 * 60)]


def test_dedup_is_per_user_and_book(customer, book):
    other_user = UserFactory()
    other_book = BookFactory()

    record_interaction(customer, book, "view")
    record_interaction(other_user, book, "view")
    record_interaction(customer, other_book, "view")

    assert UserInteraction.objects.filter(type="view").count() == 3


@pytest.mark.parametrize("kind", ["wishlist", "cart", "purchase"])
def test_other_types_not_deduplicated(customer, book, kind):
    record_interaction(customer, book, kind)
    record_interaction(customer, book, kind)

    assert count(customer, book, kind) == 2


def test_rating_records_value(customer, book):
    row = record_interaction(customer, book, "rating", value=4)
    assert (row.type, row.value) == ("rating", 4)
