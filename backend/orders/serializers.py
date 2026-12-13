"""Serializer cho đặt hàng và đơn hàng (03-api.md mục 7)."""

from rest_framework import serializers

from accounts.validators import (
    validate_order_note,
    validate_person_name,
    validate_phone,
    validate_shipping_address,
)
from config.fields import MoneyField
from orders.models import Order
from shopping.serializers import CartLineSerializer

REQUIRED_ERRORS = {"required": "Trường này là bắt buộc.", "null": "Trường này là bắt buộc."}


class CheckoutSummarySerializer(serializers.Serializer):
    items = CartLineSerializer(many=True)
    subtotal = MoneyField()
    shipping_fee = MoneyField()
    total_amount = MoneyField()
    recipient_name = serializers.CharField()
    recipient_phone = serializers.CharField()
    shipping_address = serializers.CharField()


class PlaceOrderSerializer(serializers.Serializer):
    """Thông tin nhận hàng bắt buộc; backend không tự lấy từ hồ sơ."""

    recipient_name = serializers.CharField(
        trim_whitespace=False, allow_blank=True, error_messages=REQUIRED_ERRORS
    )
    recipient_phone = serializers.CharField(
        trim_whitespace=False, allow_blank=True, error_messages=REQUIRED_ERRORS
    )
    shipping_address = serializers.CharField(
        trim_whitespace=False, allow_blank=True, error_messages=REQUIRED_ERRORS
    )
    note = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, trim_whitespace=False
    )

    def validate_recipient_name(self, value):
        return validate_person_name(value)

    def validate_recipient_phone(self, value):
        return validate_phone(value)

    def validate_shipping_address(self, value):
        return validate_shipping_address(value)

    def validate_note(self, value):
        return validate_order_note(value)


class OrderItemSerializer(serializers.Serializer):
    """Tên sách, đơn giá lấy từ snapshot; ảnh bìa, slug lấy từ sách hiện tại."""

    book_id = serializers.IntegerField()
    book_title = serializers.CharField()
    unit_price = MoneyField()
    quantity = serializers.IntegerField()
    line_total = serializers.SerializerMethodField()
    book_slug = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()

    def get_line_total(self, item) -> int:
        return int(item.unit_price) * item.quantity

    def get_book_slug(self, item) -> str | None:
        # Sách đã bị ẩn thì không có liên kết
        return item.book.slug if item.book.is_active else None

    def get_cover_image(self, item) -> str | None:
        return item.book.cover_image.url if item.book.cover_image else None


class OrderListSerializer(serializers.ModelSerializer):
    total_amount = MoneyField()
    total_quantity = serializers.SerializerMethodField()
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = ["code", "status", "created_at", "total_amount", "total_quantity", "items"]

    def get_total_quantity(self, order) -> int:
        return sum(item.quantity for item in order.items.all())


class OrderDetailSerializer(serializers.ModelSerializer):
    """Chi tiết đơn, dùng chung cho khách hàng và quản trị viên (B09)."""

    subtotal = MoneyField()
    shipping_fee = MoneyField()
    total_amount = MoneyField()
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = [
            "code",
            "status",
            "recipient_name",
            "recipient_phone",
            "shipping_address",
            "note",
            "payment_method",
            "subtotal",
            "shipping_fee",
            "total_amount",
            "created_at",
            "completed_at",
            "cancelled_at",
            "items",
        ]


class OrderListQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=Order.Status.values,
        required=False,
        error_messages={"invalid_choice": "Trạng thái đơn hàng không hợp lệ."},
    )
