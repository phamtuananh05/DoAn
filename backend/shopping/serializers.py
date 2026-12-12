"""Serializer cho giỏ hàng và yêu thích (03-api.md mục 5, 6)."""

from rest_framework import serializers

from catalog.serializers import BookListSerializer
from config.fields import MoneyField

MAX_MERGE_ITEMS = 100

QUANTITY_ERRORS = {
    "invalid": "Số lượng phải là số nguyên.",
    "min_value": "Số lượng phải lớn hơn hoặc bằng 1.",
    "max_value": "Số lượng quá lớn.",
    "required": "Vui lòng nhập số lượng.",
    "null": "Vui lòng nhập số lượng.",
}
BOOK_ID_ERRORS = {
    "invalid": "Mã sách phải là số nguyên.",
    "min_value": "Mã sách không hợp lệ.",
    "max_value": "Mã sách không hợp lệ.",
    "required": "Vui lòng chọn sách.",
    "null": "Vui lòng chọn sách.",
}


class StrictIntegerField(serializers.IntegerField):
    """Số nguyên thật: từ chối 1.5 và giá trị bool (IntegerField của DRF chấp nhận 1.0, true)."""

    def to_internal_value(self, data):
        if isinstance(data, bool) or (isinstance(data, float) and not data.is_integer()):
            self.fail("invalid")
        if isinstance(data, str) and not data.strip().lstrip("-").isdigit():
            self.fail("invalid")
        return super().to_internal_value(data)


def book_id_field():
    # Giới hạn theo BIGINT để id quá lớn không gây lỗi truy vấn
    return StrictIntegerField(min_value=1, max_value=2**63 - 1, error_messages=BOOK_ID_ERRORS)


def quantity_field():
    # Giới hạn theo INTEGER của cột quantity
    return StrictIntegerField(min_value=1, max_value=2**31 - 1, error_messages=QUANTITY_ERRORS)


class CartAddSerializer(serializers.Serializer):
    book_id = book_id_field()
    quantity = quantity_field()


class CartUpdateSerializer(serializers.Serializer):
    quantity = quantity_field()


class CartMergeItemSerializer(serializers.Serializer):
    book_id = book_id_field()
    quantity = quantity_field()


class CartMergeSerializer(serializers.Serializer):
    items = serializers.ListField(
        child=CartMergeItemSerializer(),
        allow_empty=True,
        max_length=MAX_MERGE_ITEMS,
        error_messages={
            "required": "Thiếu danh sách sách cần gộp.",
            "not_a_list": "Danh sách sách cần gộp không hợp lệ.",
            "max_length": f"Chỉ gộp được tối đa {MAX_MERGE_ITEMS} sách một lần.",
        },
    )


class WishlistAddSerializer(serializers.Serializer):
    book_id = book_id_field()


class CartLineSerializer(serializers.Serializer):
    book = BookListSerializer()
    quantity = serializers.IntegerField()
    line_total = MoneyField()
    # Sách còn hiển thị không; sách bị ẩn vẫn nằm trong giỏ để khách thấy và xóa
    is_available = serializers.BooleanField()
    # Tồn kho hiện tại, để frontend cảnh báo khi số lượng trong giỏ vượt tồn kho
    stock = serializers.IntegerField(source="book.stock")


class CartSerializer(serializers.Serializer):
    items = CartLineSerializer(source="lines", many=True)
    subtotal = MoneyField()


class WishlistItemSerializer(serializers.Serializer):
    """Một mục yêu thích, trả về theo định dạng sách chung."""

    def to_representation(self, instance):
        return BookListSerializer(instance.book).data
