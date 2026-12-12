"""Hàm hỗ trợ dùng chung cho test API tài khoản."""

from accounts.factories import DEFAULT_PASSWORD

XRW = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
COOKIE_NAME = "refresh_token"


def do_login(client, email="an@example.com", password=DEFAULT_PASSWORD):
    return client.post("/api/auth/login", {"email": email, "password": password})


def refresh_cookie_value(response) -> str:
    return response.cookies[COOKIE_NAME].value


def is_cookie_cleared(response) -> bool:
    morsel = response.cookies.get(COOKIE_NAME)
    return morsel is not None and morsel.value == "" and str(morsel["max-age"]) == "0"


def error_code(response) -> str:
    return response.json()["error"]["code"]
