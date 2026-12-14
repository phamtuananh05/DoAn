from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.factories import UserFactory
from catalog.factories import BookFactory
from interactions.factories import UserInteractionFactory
from recommendations.scoring import interest_scores

pytestmark = pytest.mark.django_db


def add(user, book, kind, value=None, minutes_ago=0):
    return UserInteractionFactory(
        user=user,
        book=book,
        type=kind,
        value=value,
        created_at=timezone.now() - timedelta(minutes=minutes_ago),
    )


def scores_by_book(user):
    return {s.book_id: s for s in interest_scores([user.id])}


def test_view_once_or_twice_is_1_three_times_is_2():
    user = UserFactory()
    once, twice, thrice = BookFactory(), BookFactory(), BookFactory()
    add(user, once, "view")
    for book, count in ((twice, 2), (thrice, 3)):
        for k in range(count):
            add(user, book, "view", minutes_ago=40 * k)

    result = scores_by_book(user)
    assert (result[once.id].score, result[twice.id].score, result[thrice.id].score) == (1, 1, 2)


@pytest.mark.parametrize(("kind", "expected"), [("wishlist", 3), ("cart", 3), ("purchase", 5)])
def test_takes_max_of_behaviours(kind, expected):
    user, book = UserFactory(), BookFactory()
    add(user, book, "view")
    add(user, book, kind)
    assert scores_by_book(user)[book.id].score == expected


def test_rating_overrides_other_behaviours():
    user, book = UserFactory(), BookFactory()
    add(user, book, "purchase")
    add(user, book, "rating", value=2)
    score = scores_by_book(user)[book.id]
    assert (score.score, score.rating) == (2, 2)


def test_last_at_is_latest_interaction():
    user, book = UserFactory(), BookFactory()
    add(user, book, "view", minutes_ago=100)
    latest = add(user, book, "cart", minutes_ago=5)
    assert scores_by_book(user)[book.id].last_at == latest.created_at


def test_filters_by_user_and_is_deterministic():
    alice, bob = UserFactory(), UserFactory()
    books = [BookFactory() for _ in range(3)]
    for book in reversed(books):
        add(alice, book, "view")
        add(bob, book, "wishlist")

    result = interest_scores([alice.id])
    assert {s.user_id for s in result} == {alice.id}
    assert [s.book_id for s in result] == sorted(b.id for b in books)
    assert len(interest_scores()) == 6


def test_scores_from_settings(settings):
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "INTERACTION_SCORES": {**settings.RECOMMENDER["INTERACTION_SCORES"], "cart": 4},
        "VIEW_REPEAT_THRESHOLD": 2,
    }
    user, carted, viewed = UserFactory(), BookFactory(), BookFactory()
    add(user, carted, "cart")
    add(user, viewed, "view")
    add(user, viewed, "view", minutes_ago=40)
    result = scores_by_book(user)
    assert (result[carted.id].score, result[viewed.id].score) == (4, 2)
