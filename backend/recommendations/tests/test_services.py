import pytest
from django.core.cache import cache
from django.db import transaction

from recommendations.services import (
    invalidate_user_recommendations,
    invalidate_user_recommendations_on_commit,
    notify_books_content_changed_on_commit,
    on_book_content_changed,
    user_home_cache_key,
)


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


@pytest.mark.django_db
def test_invalidate_on_commit_waits_for_commit(django_capture_on_commit_callbacks):
    cache.set(user_home_cache_key(1), [10])
    with django_capture_on_commit_callbacks(execute=True):
        invalidate_user_recommendations_on_commit(1)
        # Chưa commit thì bộ nhớ đệm vẫn còn
        assert cache.get(user_home_cache_key(1)) == [10]
    assert cache.get(user_home_cache_key(1)) is None


@pytest.mark.django_db
def test_invalidate_on_commit_skipped_on_rollback(django_capture_on_commit_callbacks):
    cache.set(user_home_cache_key(1), [10])
    with django_capture_on_commit_callbacks(execute=True):
        try:
            with transaction.atomic():
                invalidate_user_recommendations_on_commit(1)
                raise RuntimeError
        except RuntimeError:
            pass
    assert cache.get(user_home_cache_key(1)) == [10]


@pytest.mark.django_db
def test_notify_books_content_changed_waits_for_commit(
    monkeypatch, django_capture_on_commit_callbacks
):
    calls = []
    monkeypatch.setattr("recommendations.services.on_book_content_changed", calls.append)

    with django_capture_on_commit_callbacks(execute=True):
        notify_books_content_changed_on_commit([3, 1, 3])
        # Chưa commit thì chưa báo
        assert calls == []

    # Loại trùng, báo theo id tăng dần
    assert calls == [1, 3]


@pytest.mark.django_db
def test_notify_books_content_changed_skipped_on_rollback(
    monkeypatch, django_capture_on_commit_callbacks
):
    calls = []
    monkeypatch.setattr("recommendations.services.on_book_content_changed", calls.append)

    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                notify_books_content_changed_on_commit([1])
                raise RuntimeError

    assert calls == []


def test_notify_with_no_books_registers_nothing():
    # Không có sách thì không đăng ký callback (không cần DB)
    notify_books_content_changed_on_commit([])


def test_on_book_content_changed_schedules_tfidf_retrain(monkeypatch):
    # B19: báo thay đổi thì lên lịch tính lại TF-IDF (gộp thay đổi), không huấn luyện ngay
    calls = []
    monkeypatch.setattr(
        "recommendations.training.schedule_tfidf_retrain", lambda: calls.append(1) or True
    )
    assert on_book_content_changed(1) is None
    assert calls == [1]
