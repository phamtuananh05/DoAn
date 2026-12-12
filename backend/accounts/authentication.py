"""Xác thực JWT có kiểm tra tài khoản bị khóa ở mỗi request (03-api.md mục 1.2, BR02)."""

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.settings import api_settings


class ActiveUserJWTAuthentication(JWTAuthentication):
    """Giống JWTAuthentication nhưng:

    - Người dùng không còn tồn tại → 401 TOKEN_INVALID (frontend thử refresh rồi đăng xuất).
    - Tài khoản bị khóa → 403 ACCOUNT_LOCKED, kể cả khi access token còn hạn.
    """

    def get_user(self, validated_token):
        # Import trong hàm: DRF nạp lớp này khi đang khởi tạo rest_framework.views, còn
        # accounts.services → config.exceptions lại import rest_framework.views (vòng tròn)
        from accounts.services import ensure_active

        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError as exc:
            raise InvalidToken("Token không chứa thông tin người dùng") from exc

        user = self.user_model.objects.filter(**{api_settings.USER_ID_FIELD: user_id}).first()
        if user is None:
            raise InvalidToken("Người dùng không tồn tại")
        ensure_active(user)
        return user
