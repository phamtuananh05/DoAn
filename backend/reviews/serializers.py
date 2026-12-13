"""Dữ liệu gửi lên khi tạo, sửa đánh giá (03-api.md mục 8, 1.7).

Kết quả trả về dùng catalog/serializers.py::MyReviewSerializer (cùng định dạng `my_review`).
"""

from rest_framework import serializers

from accounts.validators import validate_review_comment
from config.fields import StrictIntegerField

RATING_ERRORS = {
    "invalid": "Số sao phải là số nguyên từ 1 đến 5.",
    "min_value": "Số sao phải từ 1 đến 5.",
    "max_value": "Số sao phải từ 1 đến 5.",
    "required": "Vui lòng chọn số sao.",
    "null": "Vui lòng chọn số sao.",
}


def rating_field(**kwargs):
    return StrictIntegerField(min_value=1, max_value=5, error_messages=RATING_ERRORS, **kwargs)


def comment_field():
    # null hoặc "" đều lưu thành "" (cột comment không nhận NULL)
    return serializers.CharField(
        required=False, allow_null=True, allow_blank=True, trim_whitespace=False
    )


class ReviewCreateSerializer(serializers.Serializer):
    rating = rating_field()
    comment = comment_field()

    def validate_comment(self, value):
        return validate_review_comment(value)

    def validate(self, attrs):
        attrs.setdefault("comment", "")
        return attrs


class ReviewUpdateSerializer(serializers.Serializer):
    """Sửa một phần: gửi `rating`, `comment` hoặc cả hai. Không nhận `is_visible`."""

    rating = rating_field(required=False)
    comment = comment_field()

    def validate_comment(self, value):
        return validate_review_comment(value)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Cần gửi ít nhất một trong hai trường rating, comment."
            )
        return attrs
