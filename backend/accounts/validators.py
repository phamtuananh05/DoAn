"""Quy tắc kiểm tra dữ liệu dùng chung (03-api.md mục 1.7).

Viết thành hàm để B07 dùng lại cho recipient_name, recipient_phone.
"""

import re

from rest_framework import serializers

PHONE_PATTERN = re.compile(r"^0\d{9}$")
PASSWORD_MIN_LENGTH = 8
NAME_MAX_LENGTH = 100


def validate_password_rule(value: str) -> str:
    """Mật khẩu tối thiểu 8 ký tự, không được toàn chữ số."""
    if len(value) < PASSWORD_MIN_LENGTH:
        raise serializers.ValidationError(f"Mật khẩu phải có ít nhất {PASSWORD_MIN_LENGTH} ký tự.")
    if value.isdigit():
        raise serializers.ValidationError("Mật khẩu không được chỉ gồm chữ số.")
    return value


def validate_person_name(value: str) -> str:
    """Họ tên bắt buộc, không rỗng sau khi bỏ khoảng trắng đầu cuối, tối đa 100 ký tự."""
    value = (value or "").strip()
    if not value:
        raise serializers.ValidationError("Họ tên không được để trống.")
    if len(value) > NAME_MAX_LENGTH:
        raise serializers.ValidationError(f"Họ tên tối đa {NAME_MAX_LENGTH} ký tự.")
    return value


def validate_phone(value: str) -> str:
    """Số điện thoại Việt Nam: đúng 10 chữ số, bắt đầu bằng 0."""
    value = (value or "").strip()
    if not PHONE_PATTERN.match(value):
        raise serializers.ValidationError(
            "Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0."
        )
    return value
