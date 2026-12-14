"""Tham số của API gợi ý (03-api.md mục 9)."""

from rest_framework import serializers

from catalog.serializers import MAX_IDS, IdListField
from recommendations.popularity import POPULAR_TYPES


class CategoryIdListField(IdListField):
    """Danh sách id thể loại dạng "1,4,7" (thể loại quan tâm lưu trên trình duyệt)."""

    default_error_messages = {
        "invalid": "Danh sách id thể loại phải là các số nguyên dương, cách nhau bởi dấu phẩy.",
        "max_items": f"Chỉ gửi được tối đa {MAX_IDS} thể loại.",
    }


class HomeQuerySerializer(serializers.Serializer):
    # Rỗng hoặc thiếu: khách vãng lai chưa chọn thể loại; id không tồn tại bị bỏ qua khi lọc
    category_ids = CategoryIdListField(required=False)

    def to_internal_value(self, data):
        if data.get("category_ids", None) == "":
            data = {k: v for k, v in data.items() if k != "category_ids"}
        return super().to_internal_value(data)


class CartQuerySerializer(serializers.Serializer):
    # Giỏ trên trình duyệt của khách vãng lai; rỗng hoặc thiếu là giỏ rỗng. Khách hàng: bỏ qua
    book_ids = IdListField(required=False)

    def to_internal_value(self, data):
        if data.get("book_ids", None) == "":
            data = {k: v for k, v in data.items() if k != "book_ids"}
        return super().to_internal_value(data)


class PopularQuerySerializer(serializers.Serializer):
    type = serializers.ChoiceField(
        choices=POPULAR_TYPES,
        error_messages={
            "invalid_choice": "Loại danh sách phải là bestseller hoặc top_rated.",
            "required": "Thiếu loại danh sách (bestseller hoặc top_rated).",
        },
    )
