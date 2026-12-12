"""Định dạng lỗi chung (03-api.md mục 1.5)."""

import logging
from datetime import timedelta

import pytest
from rest_framework_simplejwt.tokens import AccessToken

pytestmark = pytest.mark.urls("config.tests.urls")


def assert_error(response, status_code, code):
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]
    return body["error"]


def test_business_error_has_code_message_details(api_client):
    error = assert_error(api_client.get("/test/business-error"), 400, "OUT_OF_STOCK")
    assert error["message"] == "Sách đã hết hàng"
    assert error["details"] == {"book_id": 5, "available": 2}


def test_validation_error_lists_field_errors(api_client):
    error = assert_error(
        api_client.post("/test/validate", {"quantity": 0}), 400, "VALIDATION_ERROR"
    )
    assert "quantity" in error["details"]
    assert isinstance(error["details"]["quantity"], list)


def test_malformed_json_is_validation_error(api_client):
    response = api_client.post(
        "/test/validate", data="{khong phai json", content_type="application/json"
    )
    assert_error(response, 400, "VALIDATION_ERROR")


def test_missing_token_is_not_authenticated(api_client):
    response = api_client.get("/test/protected")
    assert_error(response, 401, "NOT_AUTHENTICATED")
    assert response.headers["WWW-Authenticate"].startswith("Bearer")


def test_garbage_token_is_token_invalid(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer khong-phai-token")
    assert_error(api_client.get("/test/protected"), 401, "TOKEN_INVALID")


def test_expired_token_is_token_invalid(api_client):
    token = AccessToken()
    token.set_exp(lifetime=-timedelta(minutes=1))
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert_error(api_client.get("/test/protected"), 401, "TOKEN_INVALID")


def test_permission_denied(api_client):
    assert_error(api_client.get("/test/denied"), 403, "PERMISSION_DENIED")


def test_http404_in_view_is_not_found(api_client):
    assert_error(api_client.get("/test/missing"), 404, "NOT_FOUND")


def test_wrong_method(api_client):
    assert_error(api_client.get("/test/validate"), 405, "METHOD_NOT_ALLOWED")


def test_unsupported_media_type(api_client):
    response = api_client.post("/test/validate", data="quantity=1", content_type="text/plain")
    assert_error(response, 415, "UNSUPPORTED_MEDIA_TYPE")


def test_unexpected_error_logs_traceback_and_hides_details(api_client, caplog):
    with caplog.at_level(logging.ERROR, logger="config.exceptions"):
        response = api_client.get("/test/crash")

    error = assert_error(response, 500, "INTERNAL_ERROR")
    assert "nội bộ" not in error["message"]
    assert error["details"] == {}

    records = [r for r in caplog.records if r.name == "config.exceptions"]
    assert records and records[0].exc_info is not None
    assert "chi tiết nội bộ không được lộ ra" in caplog.text
    assert "Traceback" in caplog.text


def test_unknown_url_returns_json_404(api_client):
    assert_error(api_client.get("/api/khong-ton-tai"), 404, "NOT_FOUND")


@pytest.mark.urls("config.urls")
def test_unknown_api_url_in_real_urlconf(api_client):
    assert_error(api_client.get("/api/khong-ton-tai"), 404, "NOT_FOUND")
