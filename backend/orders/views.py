"""API đặt hàng và đơn hàng của khách (03-api.md mục 7). Logic nằm trong orders/services.py.

Chỉ dành cho khách hàng (👤): chưa đăng nhập trả 401, quản trị viên trả 403.
"""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from orders import services
from orders.serializers import (
    CheckoutSummarySerializer,
    OrderDetailSerializer,
    OrderListQuerySerializer,
    OrderListSerializer,
    PlaceOrderSerializer,
)


class CustomerView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]


def order_response(user, code, status_code=status.HTTP_200_OK):
    order = services.get_customer_order(user, code)
    return Response(OrderDetailSerializer(order).data, status=status_code)


class CheckoutSummaryView(CustomerView):
    def get(self, request):
        summary = services.checkout_summary(request.user)
        return Response(CheckoutSummarySerializer(summary).data)


class OrdersView(ListAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        query = OrderListQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        return services.customer_orders(self.request.user, query.validated_data.get("status"))

    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = services.place_order(request.user, **serializer.validated_data)
        return order_response(request.user, order.code, status.HTTP_201_CREATED)


class OrderDetailView(CustomerView):
    def get(self, request, code):
        return order_response(request.user, code)


class OrderCancelView(CustomerView):
    def post(self, request, code):
        order = services.cancel_customer_order(request.user, code)
        return Response(OrderDetailSerializer(order).data)
