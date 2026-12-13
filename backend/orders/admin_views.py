"""API quản trị đơn hàng (03-api.md mục 10.2, UC22). Logic nằm trong orders/services.py."""

from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ADMIN_PERMISSIONS
from orders import services
from orders.admin_serializers import (
    AdminOrderDetailSerializer,
    AdminOrderListSerializer,
    AdminOrderQuerySerializer,
    OrderStatusSerializer,
)


class AdminOrderListView(ListAPIView):
    permission_classes = ADMIN_PERMISSIONS
    serializer_class = AdminOrderListSerializer

    def get_queryset(self):
        params = AdminOrderQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.filter_admin_orders(params.validated_data)


class AdminOrderDetailView(APIView):
    permission_classes = ADMIN_PERMISSIONS

    def get(self, request, code):
        return Response(AdminOrderDetailSerializer(services.get_admin_order(code)).data)


class AdminOrderStatusView(APIView):
    permission_classes = ADMIN_PERMISSIONS

    def patch(self, request, code):
        # Mã đơn lạ → 404 trước khi kiểm tra dữ liệu gửi lên
        services.get_admin_order(code)
        serializer = OrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.admin_update_order_status(code, serializer.validated_data["status"])
        return Response(AdminOrderDetailSerializer(order).data)
