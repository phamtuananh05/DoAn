from rest_framework import status
from rest_framework.permissions import BasePermission, IsAuthenticated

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


class IsCustomer(BasePermission):
    """API ký hiệu 👤 (03-api.md mục 1.3): chỉ khách hàng (role = customer).

    Đặt sau IsAuthenticated: chưa đăng nhập vẫn trả 401; quản trị viên nhận 403 PERMISSION_DENIED.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == user.Role.CUSTOMER)


class IsAdmin(BasePermission):
    """API quản trị (🛠, 03-api.md mục 10): chỉ quản trị viên (role = admin).

    Đặt sau IsAuthenticated: chưa đăng nhập vẫn trả 401; khách hàng nhận 403 PERMISSION_DENIED.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == user.Role.ADMIN)


# Bộ quyền dùng cho mọi view quản trị
ADMIN_PERMISSIONS = [IsAuthenticated, IsAdmin]
