"""Nghiệp vụ tài khoản: đăng ký, đăng nhập, token, đổi mật khẩu, thể loại quan tâm.

Refresh token chỉ được trả cho view để đặt vào cookie httpOnly, không đưa vào body.
"""

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User, UserPreferredCategory, normalize_email
from config.exceptions import ApiError
from recommendations.services import invalidate_user_recommendations


def lock_user(user_id: int) -> None:
    """Khóa dòng users của người dùng tới hết transaction (select_for_update).

    Thứ tự khóa cố định để tránh deadlock: users → orders → books (theo id tăng dần).
    Các thao tác ghi giỏ hàng, đặt hàng, hủy đơn của cùng một người vì vậy chạy tuần tự.
    """
    User.objects.select_for_update().only("id").get(pk=user_id)


def ensure_active(user: User) -> None:
    """Tài khoản bị khóa → 403 ACCOUNT_LOCKED (BR02)."""
    if not user.is_active:
        raise ApiError("ACCOUNT_LOCKED", status_code=status.HTTP_403_FORBIDDEN)


def issue_refresh_token(user: User) -> RefreshToken:
    """Cấp refresh token mới (đồng thời ghi vào outstanding token để blacklist được)."""
    return RefreshToken.for_user(user)


def email_exists(email: str) -> bool:
    return User.objects.filter(email__iexact=normalize_email(email)).exists()


@transaction.atomic
def register_user(
    *, email: str, password: str, full_name: str, category_ids: list[int] | None = None
) -> User:
    """Tạo tài khoản khách hàng kèm thể loại quan tâm của khách vãng lai (BR01, BR13)."""
    if email_exists(email):
        raise ApiError("EMAIL_EXISTS")
    try:
        # Savepoint riêng: hai request đăng ký cùng email đồng thời thì request sau
        # vấp ràng buộc UNIQUE(LOWER(email)) ở DB, vẫn trả EMAIL_EXISTS
        with transaction.atomic():
            user = User.objects.create_user(email=email, password=password, full_name=full_name)
    except IntegrityError as exc:
        raise ApiError("EMAIL_EXISTS") from exc
    _replace_preferred_categories(user, category_ids or [])
    return user


def login(*, email: str, password: str) -> tuple[User, RefreshToken]:
    """Không dùng authenticate(): ModelBackend âm thầm từ chối người dùng bị khóa,
    trong khi tài liệu yêu cầu trả 403 ACCOUNT_LOCKED.
    """
    user = User.objects.filter(email__iexact=normalize_email(email)).first()
    if user is None:
        # Vẫn băm mật khẩu để thời gian phản hồi giống trường hợp email tồn tại
        make_password(password)
        raise ApiError("INVALID_CREDENTIALS", status_code=status.HTTP_401_UNAUTHORIZED)
    if not user.check_password(password):
        raise ApiError("INVALID_CREDENTIALS", status_code=status.HTTP_401_UNAUTHORIZED)
    # Chỉ báo "bị khóa" khi mật khẩu đúng, để không lộ trạng thái tài khoản
    ensure_active(user)
    return user, issue_refresh_token(user)


def _token_invalid() -> ApiError:
    # Không dùng InvalidToken: view refresh không có lớp xác thực nên DRF tự đổi
    # AuthenticationFailed từ 401 sang 403; ApiError giữ đúng 401 TOKEN_INVALID
    return ApiError("TOKEN_INVALID", status_code=status.HTTP_401_UNAUTHORIZED)


def _parse_refresh_token(raw: str) -> RefreshToken:
    """Hết hạn, sai chữ ký hoặc đã blacklist → 401 TOKEN_INVALID."""
    try:
        return RefreshToken(raw)
    except TokenError as exc:
        raise _token_invalid() from exc


def rotate_refresh_token(raw: str | None) -> RefreshToken:
    """Xoay vòng refresh token: kiểm tra người dùng còn hoạt động, blacklist token cũ, cấp mới."""
    if not raw:
        raise ApiError("NOT_AUTHENTICATED", status_code=status.HTTP_401_UNAUTHORIZED)
    old = _parse_refresh_token(raw)
    user_id = old.payload.get(jwt_settings.USER_ID_CLAIM)
    user = User.objects.filter(pk=user_id).first() if user_id is not None else None
    if user is None:
        raise _token_invalid()
    # Kiểm tra trước khi xoay vòng: tài khoản bị khóa không được cấp token mới
    ensure_active(user)
    old.blacklist()
    return issue_refresh_token(user)


def logout(raw: str | None) -> None:
    """Blacklist refresh token trong cookie; token hỏng hoặc không có thì bỏ qua."""
    if not raw:
        return
    try:
        RefreshToken(raw).blacklist()
    except TokenError:
        pass


def blacklist_all_refresh_tokens(user: User) -> None:
    """Vô hiệu hóa mọi refresh token của người dùng.

    Dùng khi đổi mật khẩu (B04) và khi quản trị viên khóa tài khoản (B09).
    """
    outstanding = OutstandingToken.objects.filter(user=user).exclude(
        id__in=BlacklistedToken.objects.values("token_id")
    )
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in outstanding], ignore_conflicts=True
    )


@transaction.atomic
def change_password(user: User, *, old_password: str, new_password: str) -> RefreshToken:
    """Đổi mật khẩu, blacklist các refresh token khác, cấp token mới cho phiên hiện tại.

    Trình duyệt không gửi cookie tới /api/me/... (khác Path), nên không biết token nào
    là của phiên hiện tại: blacklist tất cả rồi cấp token mới.
    """
    if not user.check_password(old_password):
        raise ApiError("WRONG_PASSWORD")
    user.set_password(new_password)
    user.save(update_fields=["password"])
    blacklist_all_refresh_tokens(user)
    return issue_refresh_token(user)


def _replace_preferred_categories(user: User, category_ids: list[int]) -> None:
    UserPreferredCategory.objects.filter(user=user).delete()
    UserPreferredCategory.objects.bulk_create(
        [UserPreferredCategory(user=user, category_id=cid) for cid in category_ids]
    )


def set_preferred_categories(user: User, category_ids: list[int]) -> None:
    """Thay toàn bộ thể loại quan tâm (UC11), rồi xóa bộ nhớ đệm gợi ý."""
    with transaction.atomic():
        _replace_preferred_categories(user, category_ids)
    invalidate_user_recommendations(user.id)
