import pytest
from django.db import IntegrityError

from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction

pytestmark = pytest.mark.django_db

RATING = UserInteraction.Type.RATING


def test_only_one_rating_row_per_user_book():
    row = UserInteractionFactory(type=RATING, value=4)
    with pytest.raises(IntegrityError):
        UserInteractionFactory(user=row.user, book=row.book, type=RATING, value=5)


def test_other_types_can_repeat():
    row = UserInteractionFactory()
    UserInteractionFactory(user=row.user, book=row.book)
    UserInteractionFactory(user=row.user, book=row.book, type=UserInteraction.Type.PURCHASE)
    UserInteractionFactory(user=row.user, book=row.book, type=RATING, value=5)
    assert UserInteraction.objects.count() == 4


def test_defaults():
    row = UserInteractionFactory()
    assert row.is_simulated is False
    assert row.value is None


def test_delete_user_cascades():
    row = UserInteractionFactory()
    row.user.delete()
    assert not UserInteraction.objects.exists()


def test_delete_book_cascades():
    row = UserInteractionFactory()
    row.book.delete()
    assert not UserInteraction.objects.exists()
