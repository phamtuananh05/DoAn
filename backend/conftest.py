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
def _disable_throttle(request, monkeypatch):
    """Tắt giới hạn tần suất mặc định; test đánh dấu @pytest.mark.throttle thì bật lại."""
    if request.node.get_closest_marker("throttle") is None:
        monkeypatch.setattr(SimpleRateThrottle, "allow_request", lambda self, req, view: True)
