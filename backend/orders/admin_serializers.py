"""Serializer cho API quản trị đơn hàng (03-api.md mục 10.2)."""

from rest_framework import serializers

from accounts.admin_serializers import UserBriefSerializer
from config.dates import DateRangeQuerySerializer
from orders.models import Order
from orders.serializers import OrderDetailSerializer, OrderListSerializer

STATUS_ERRORS = {
    "required": "Trường này là bắt buộc.",
    "null": "Trường này là bắt buộc.",
    "invalid_choice": "Trạng thái đơn hàng không hợp lệ.",
}


class AdminOrderQuerySerializer(DateRangeQuerySerializer):
    status = serializers.ChoiceField(
        choices=Order.Status.values, required=False, error_messages=STATUS_ERRORS
    )
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)


class AdminOrderListSerializer(OrderListSerializer):
    """Dòng đơn ở trang quản trị: định dạng lịch sử đơn, thêm người nhận và chủ đơn."""

    user = UserBriefSerializer()

    class Meta(OrderListSerializer.Meta):
        fields = [*OrderListSerializer.Meta.fields, "recipient_name", "recipient_phone", "user"]


class AdminOrderDetailSerializer(OrderDetailSerializer):
    """Chi tiết đơn (snapshot lúc đặt) kèm chủ đơn."""

    user = UserBriefSerializer()

    class Meta(OrderDetailSerializer.Meta):
        fields = [*OrderDetailSerializer.Meta.fields, "user"]


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.values, error_messages=STATUS_ERRORS)
