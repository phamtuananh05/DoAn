"""Cookie httpOnly chứa refresh token (03-api.md mục 1.2).

Refresh token CHỈ nằm trong cookie, không bao giờ trả trong body.
Mọi thao tác đặt, đọc, xóa cookie đều đi qua các hàm ở đây để thuộc tính luôn nhất quán.
"""

from django.conf import settings


def _config() -> dict:
    return settings.REFRESH_COOKIE


def set_refresh_cookie(response, refresh_token: str) -> None:
    cfg = _config()
    response.set_cookie(
        cfg["NAME"],
        refresh_token,
        max_age=cfg["MAX_AGE"],
        path=cfg["PATH"],
        secure=cfg["SECURE"],
        httponly=True,  # cố định: JavaScript không được đọc refresh token
        samesite=cfg["SAMESITE"],
    )


def clear_refresh_cookie(response) -> None:
    # Phải trùng path với lúc đặt, nếu không trình duyệt coi là cookie khác và không xóa
    cfg = _config()
    response.delete_cookie(cfg["NAME"], path=cfg["PATH"], samesite=cfg["SAMESITE"])


def get_refresh_cookie(request) -> str | None:
    return request.COOKIES.get(_config()["NAME"]) or None
