from django.core.cache import cache

from recommendations.services import invalidate_user_recommendations, user_home_cache_key


def test_cache_key_format():
    assert user_home_cache_key(7) == "rec:user:7:home"


def test_invalidate_only_that_user():
    cache.set(user_home_cache_key(1), [10, 11])
    cache.set(user_home_cache_key(2), [12])
    invalidate_user_recommendations(1)
    assert cache.get(user_home_cache_key(1)) is None
    assert cache.get(user_home_cache_key(2)) == [12]


def test_invalidate_missing_key_is_noop():
    invalidate_user_recommendations(999)
