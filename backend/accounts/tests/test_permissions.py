"""Header X-Requested-With bắt buộc cho /api/auth/refresh, /api/auth/logout (03-api.md mục 1.2)."""

import pytest
from rest_framework.test import APIClient

pytestmark = pytest.mark.urls("config.tests.urls")


def test_missing_header_is_rejected():
    response = APIClient().post("/test/csrf")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_HEADER_MISSING"


def test_wrong_header_value_is_rejected():
    response = APIClient().post("/test/csrf", HTTP_X_REQUESTED_WITH="fetch")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_HEADER_MISSING"


def test_correct_header_is_accepted():
    response = APIClient().post("/test/csrf", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    assert response.status_code == 200
