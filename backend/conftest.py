"""Cấu hình pytest dùng chung cho mọi app."""

import pytest
from django.core.cache import cache
from rest_framework.throttling import SimpleRateThrottle


@pytest.fixture(autouse=True)
def _locmem_cache(settings):
    """Test dùng bộ nhớ đệm trong tiến trình, không phụ thuộc Redis; xóa sạch giữa các test."""
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    }
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _artifacts_dir(settings, tmp_path):
    """Mô hình gợi ý trong test ghi vào thư mục tạm; bỏ mô hình đang giữ trong bộ nhớ tiến trình."""
    from recommendations.artifacts import clear_loaded_models

    settings.ARTIFACTS_DIR = tmp_path / "artifacts"
    clear_loaded_models()
    yield settings.ARTIFACTS_DIR
    clear_loaded_models()


@pytest.fixture(autouse=True)
def _disable_throttle(request, monkeypatch):
    """Tắt giới hạn tần suất mặc định; test đánh dấu @pytest.mark.throttle thì bật lại."""
    if request.node.get_closest_marker("throttle") is None:
        monkeypatch.setattr(SimpleRateThrottle, "allow_request", lambda self, req, view: True)


@pytest.fixture(autouse=True)
def _celery_eager():
    """Tác vụ Celery chạy đồng bộ trong test, không gửi vào broker Redis đang chạy."""
    from config.celery import app

    old = (app.conf.task_always_eager, app.conf.task_eager_propagates)
    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True
    yield
    app.conf.task_always_eager, app.conf.task_eager_propagates = old


@pytest.fixture(autouse=True)
def _no_tfidf_debounce(request, monkeypatch):
    """Sửa sách trong test không lên lịch tính lại TF-IDF; test đánh dấu @pytest.mark.debounce
    thì dùng hàm thật."""
    if request.node.get_closest_marker("debounce") is None:
        monkeypatch.setattr("recommendations.training.schedule_tfidf_retrain", lambda: False)
