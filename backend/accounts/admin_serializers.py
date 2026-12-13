"""Serializer cho API quản trị người dùng (03-api.md mục 10.2)."""

from rest_framework import serializers

from accounts.models import User
from config.fields import BooleanQueryField

REQUIRED_ERRORS = {"required": "Trường này là bắt buộc.", "null": "Trường này là bắt buộc."}


class UserBriefSerializer(serializers.ModelSerializer):
    """Người dùng rút gọn, gắn vào đơn hàng và đánh giá ở trang quản trị."""

    class Meta:
        model = User
        fields = ["id", "email", "full_name"]


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "role", "is_active", "date_joined"]


class AdminUserQuerySerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=User.Role.values,
        required=False,
        error_messages={"invalid_choice": "Vai trò không hợp lệ."},
    )
    is_active = BooleanQueryField(required=False)
    search = serializers.CharField(required=False, allow_blank=True, max_length=255)


class UserActiveSerializer(serializers.Serializer):
    is_active = serializers.BooleanField(error_messages=REQUIRED_ERRORS)
