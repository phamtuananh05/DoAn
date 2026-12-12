"""Định dạng lỗi chung của API (03-api.md mục 1.5).

Mọi lỗi trả về dạng: {"error": {"code": "...", "message": "...", "details": {...}}}
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.views import set_rollback
from rest_framework_simplejwt.exceptions import InvalidToken

logger = logging.getLogger(__name__)

# Thông báo mặc định cho từng mã lỗi; lỗi nghiệp vụ có thể truyền thông báo riêng
ERROR_MESSAGES = {
    "VALIDATION_ERROR": "Dữ liệu không hợp lệ",
    "EMAIL_EXISTS": "Email đã được sử dụng",
    "INVALID_CREDENTIALS": "Email hoặc mật khẩu không đúng",
    "WRONG_PASSWORD": "Mật khẩu hiện tại không đúng",
    "NOT_AUTHENTICATED": "Vui lòng đăng nhập",
    "TOKEN_INVALID": "Phiên đăng nhập đã hết hạn hoặc không hợp lệ",
    "ACCOUNT_LOCKED": "Tài khoản đã bị khóa",
    "PERMISSION_DENIED": "Bạn không có quyền thực hiện thao tác này",
    "CSRF_HEADER_MISSING": "Yêu cầu không hợp lệ",
    "NOT_FOUND": "Không tìm thấy",
    "METHOD_NOT_ALLOWED": "Phương thức không được hỗ trợ",
    "UNSUPPORTED_MEDIA_TYPE": "Định dạng dữ liệu không được hỗ trợ",
    "BOOK_UNAVAILABLE": "Sách hiện không còn bán",
    "OUT_OF_STOCK": "Sách đã hết hàng",
    "CART_EMPTY": "Giỏ hàng đang trống",
    "CANNOT_CANCEL": "Không thể hủy đơn hàng ở trạng thái hiện tại",
    "INVALID_STATUS_TRANSITION": "Không thể chuyển sang trạng thái này",
    "NOT_PURCHASED": "Bạn chỉ có thể đánh giá sách đã mua",
    "ALREADY_REVIEWED": "Bạn đã đánh giá sách này",
    "IN_USE": "Không thể xóa vì vẫn còn sách liên kết",
    "CANNOT_LOCK_SELF": "Không thể tự khóa tài khoản của chính mình",
    "INVALID_FILE": "Tệp không hợp lệ",
    "TRAINING_RUNNING": "Đang có lần huấn luyện chạy",
    "TOO_MANY_REQUESTS": "Bạn thao tác quá nhiều lần, vui lòng thử lại sau",
    "INTERNAL_ERROR": "Đã có lỗi xảy ra, vui lòng thử lại sau",
}


class ApiError(exceptions.APIException):
    """Lỗi nghiệp vụ có mã `code` riêng. Ví dụ: raise ApiError("OUT_OF_STOCK", details={...})."""

    def __init__(
        self,
        code: str,
        message: str | None = None,
        details: dict | None = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ):
        self.status_code = status_code
        self.error_code = code
        self.message = message or ERROR_MESSAGES.get(code, ERROR_MESSAGES["INTERNAL_ERROR"])
        self.details = details or {}
        super().__init__(detail=self.message, code=code)


def error_body(code: str, message: str | None = None, details: dict | None = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message or ERROR_MESSAGES.get(code, ERROR_MESSAGES["INTERNAL_ERROR"]),
            "details": details or {},
        }
    }


def _validation_details(data) -> dict:
    """Lỗi theo trường giữ nguyên; lỗi không gắn trường đưa vào non_field_errors."""
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {"non_field_errors": data}
    return {"non_field_errors": [data]}


def _classify(exc, data) -> tuple[str, str | None, dict]:
    """Trả về (code, message, details) cho một ngoại lệ DRF đã được xử lý."""
    if isinstance(exc, ApiError):
        return exc.error_code, exc.message, exc.details
    if isinstance(exc, exceptions.ValidationError):
        return "VALIDATION_ERROR", None, _validation_details(data)
    if isinstance(exc, exceptions.ParseError):
        return "VALIDATION_ERROR", "Dữ liệu gửi lên không đúng định dạng", {}
    # InvalidToken là lớp con của AuthenticationFailed nên phải xét trước
    if isinstance(exc, InvalidToken):
        return "TOKEN_INVALID", None, {}
    if isinstance(exc, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
        return "NOT_AUTHENTICATED", None, {}
    if isinstance(exc, exceptions.PermissionDenied | DjangoPermissionDenied):
        return "PERMISSION_DENIED", None, {}
    if isinstance(exc, exceptions.NotFound | Http404):
        return "NOT_FOUND", None, {}
    if isinstance(exc, exceptions.MethodNotAllowed):
        return "METHOD_NOT_ALLOWED", None, {}
    if isinstance(exc, exceptions.UnsupportedMediaType):
        return "UNSUPPORTED_MEDIA_TYPE", None, {}
    if isinstance(exc, exceptions.Throttled):
        # Header Retry-After do DRF đặt; details lặp lại số giây để frontend hiển thị
        retry_after = int(exc.wait) if exc.wait is not None else None
        return "TOO_MANY_REQUESTS", None, {"retry_after": retry_after}
    # Các APIException khác (ít gặp): dùng mã mặc định của DRF
    code = getattr(exc, "default_code", "error").upper()
    return code, str(getattr(exc, "detail", "")) or None, {}


def api_exception_handler(exc, context):
    """EXCEPTION_HANDLER của DRF: chuyển mọi lỗi về định dạng chung."""
    response = drf_exception_handler(exc, context)

    if response is None:
        # Lỗi không lường trước: ghi đầy đủ traceback, chỉ trả thông báo chung
        view = context.get("view")
        logger.error(
            "Lỗi không xử lý được tại %s", view.__class__.__name__ if view else "?", exc_info=exc
        )
        set_rollback()
        return Response(error_body("INTERNAL_ERROR"), status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    code, message, details = _classify(exc, response.data)
    response.data = error_body(code, message, details)
    return response


# ===== Lỗi ngoài DRF (đường dẫn không tồn tại, lỗi 500 của Django), chỉ dùng khi DEBUG=False =====


def json_page_not_found(request, exception):
    return JsonResponse(error_body("NOT_FOUND"), status=404)


def json_server_error(request):
    # Django đã ghi traceback qua logger django.request
    return JsonResponse(error_body("INTERNAL_ERROR"), status=500)
