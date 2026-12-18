"""Nghiệp vụ tài khoản: đăng ký, đăng nhập, token, đổi mật khẩu, thể loại quan tâm.

Refresh token chỉ được trả cho view để đặt vào cookie httpOnly, không đưa vào body.
"""

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken, UntypedToken

from accounts.models import User, UserPreferredCategory, normalize_email
from accounts.validators import validate_password_rule, validate_person_name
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


class DemoCustomerError(Exception):
    """Thông tin tài khoản khách demo trong biến môi trường không hợp lệ."""


def ensure_demo_customer(*, email: str, password: str, full_name: str) -> tuple[User, bool]:
    """Tạo tài khoản khách hàng demo (lệnh setup_demo, B23). Trả về (user, created).

    Email đã tồn tại (ví dụ đã tự đăng ký khi chạy kịch bản kiểm thử) thì giữ nguyên tài khoản:
    không đổi mật khẩu, họ tên, vai trò và không báo lỗi.
    """
    email = normalize_email(email)
    existing = User.objects.filter(email__iexact=email).first()
    if existing is not None:
        return existing, False
    try:
        full_name = validate_person_name(full_name)
        validate_password_rule(password)
    except ValidationError as exc:
        messages = exc.detail if isinstance(exc.detail, list) else [exc.detail]
        raise DemoCustomerError(" ".join(str(m) for m in messages)) from exc
    user = User.objects.create_user(email=email, password=password, full_name=full_name)
    return user, True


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


def _raise_if_owner_locked(raw: str) -> None:
    """Token bị từ chối nhưng chữ ký đúng, chưa hết hạn và thuộc tài khoản bị khóa → 403.

    Khi quản trị viên khóa tài khoản, mọi refresh token bị blacklist (B09). Mục 1.2 vẫn yêu
    cầu /api/auth/refresh trả ACCOUNT_LOCKED để frontend báo "tài khoản bị khóa".
    UntypedToken kiểm tra chữ ký và hạn nhưng không kiểm tra blacklist.
    """
    try:
        token = UntypedToken(raw)
    except TokenError:
        return
    if token.get(jwt_settings.TOKEN_TYPE_CLAIM) != RefreshToken.token_type:
        return
    user = User.objects.filter(pk=token.get(jwt_settings.USER_ID_CLAIM)).first()
    if user is not None:
        ensure_active(user)


def _parse_refresh_token(raw: str) -> RefreshToken:
    """Hết hạn, sai chữ ký hoặc đã blacklist → 401 TOKEN_INVALID.

    Riêng token đã blacklist của tài khoản bị khóa → 403 ACCOUNT_LOCKED.
    """
    try:
        return RefreshToken(raw)
    except TokenError as exc:
        _raise_if_owner_locked(raw)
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


# ===== Quản trị (03-api.md mục 10.2, UC23) =====


def filter_admin_users(params: dict):
    """Mọi người dùng, mới nhất trước. Lọc vai trò, trạng thái; tìm email, họ tên không dấu, SĐT."""
    users = User.objects.all()
    if params.get("role"):
        users = users.filter(role=params["role"])
    if "is_active" in params:
        users = users.filter(is_active=params["is_active"])
    keyword = params.get("search", "").strip()
    if keyword:
        users = users.filter(
            Q(email__icontains=keyword)
            | Q(full_name__unaccent__icontains=keyword)
            | Q(phone__icontains=keyword)
        )
    return users.order_by("-date_joined", "-id")


@transaction.atomic
def set_user_active(actor: User, user_id: int, is_active: bool) -> User:
    """Khóa hoặc mở khóa tài khoản (BR02).

    - Tự khóa chính mình → CANNOT_LOCK_SELF; quản trị viên khóa được quản trị viên khác.
    - Khóa thì blacklist mọi refresh token của người đó trong cùng transaction; access token
      cũ bị lớp xác thực chặn ngay (ACCOUNT_LOCKED). Mở khóa không khôi phục token cũ.
    """
    if user_id == actor.pk and not is_active:
        raise ApiError("CANNOT_LOCK_SELF")
    user = User.objects.select_for_update().filter(pk=user_id).first()
    if user is None:
        raise NotFound("Không tìm thấy người dùng.")
    if user.is_active != is_active:
        user.is_active = is_active
        user.save(update_fields=["is_active"])
    if not is_active:
        blacklist_all_refresh_tokens(user)
    return user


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
