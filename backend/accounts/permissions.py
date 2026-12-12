from rest_framework import status
from rest_framework.permissions import BasePermission

from config.exceptions import ApiError


class RequireXRequestedWith(BasePermission):
    """Chống CSRF cho /api/auth/refresh và /api/auth/logout (03-api.md mục 1.2).

    Trình duyệt không cho trang web khác tự gắn header tùy ý khi gửi request chéo nguồn,
    nên thiếu header này thì từ chối với 403 CSRF_HEADER_MISSING.
    """

    def has_permission(self, request, view):
        if request.headers.get("X-Requested-With") != "XMLHttpRequest":
            raise ApiError("CSRF_HEADER_MISSING", status_code=status.HTTP_403_FORBIDDEN)
        return True
