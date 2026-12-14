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
    from recommendations.content_based import clear_loaded_model

    settings.ARTIFACTS_DIR = tmp_path / "artifacts"
    clear_loaded_model()
    yield settings.ARTIFACTS_DIR
    clear_loaded_model()


@pytest.fixture(autouse=True)
def _disable_throttle(request, monkeypatch):
    """Tắt giới hạn tần suất mặc định; test đánh dấu @pytest.mark.throttle thì bật lại."""
    if request.node.get_closest_marker("throttle") is None:
        monkeypatch.setattr(SimpleRateThrottle, "allow_request", lambda self, req, view: True)
