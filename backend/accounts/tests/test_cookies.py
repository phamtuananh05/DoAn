"""Cookie refresh token theo 03-api.md mục 1.2."""

from django.http import HttpResponse
from django.test import RequestFactory

from accounts.cookies import clear_refresh_cookie, get_refresh_cookie, set_refresh_cookie


def test_set_refresh_cookie_attributes(settings):
    # Môi trường phát triển (HTTP): REFRESH_COOKIE_SECURE=0
    settings.REFRESH_COOKIE = {**settings.REFRESH_COOKIE, "SECURE": False}
    response = HttpResponse()
    set_refresh_cookie(response, "abc.def.ghi")

    morsel = response.cookies["refresh_token"]
    assert morsel.value == "abc.def.ghi"
    assert morsel["httponly"] is True
    assert morsel["samesite"] == "Strict"
    assert morsel["path"] == "/api/auth/"
    assert morsel["max-age"] == 7 * 24 * 3600
    assert not morsel["secure"]


def test_set_refresh_cookie_secure_in_production(settings):
    settings.REFRESH_COOKIE = {**settings.REFRESH_COOKIE, "SECURE": True}
    response = HttpResponse()
    set_refresh_cookie(response, "token")
    assert response.cookies["refresh_token"]["secure"] is True


def test_clear_refresh_cookie_uses_same_path():
    response = HttpResponse()
    clear_refresh_cookie(response)

    morsel = response.cookies["refresh_token"]
    assert morsel.value == ""
    assert morsel["max-age"] == 0
    assert morsel["path"] == "/api/auth/"
    assert morsel["samesite"] == "Strict"


def test_get_refresh_cookie():
    request = RequestFactory().post("/api/auth/refresh")
    assert get_refresh_cookie(request) is None
    request.COOKIES["refresh_token"] = "token"
    assert get_refresh_cookie(request) == "token"
