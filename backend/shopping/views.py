"""API giỏ hàng và yêu thích (03-api.md mục 5, 6). Logic nằm trong shopping/services.py.

Chỉ dành cho khách hàng (👤): chưa đăng nhập trả 401, quản trị viên trả 403.
"""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from catalog.serializers import BookListSerializer
from shopping import services
from shopping.serializers import (
    CartAddSerializer,
    CartMergeSerializer,
    CartSerializer,
    CartUpdateSerializer,
    WishlistAddSerializer,
    WishlistItemSerializer,
)


class CustomerView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]


def cart_response(user, status_code=status.HTTP_200_OK):
    return Response(CartSerializer(services.get_cart(user)).data, status=status_code)


class CartView(CustomerView):
    def get(self, request):
        return cart_response(request.user)


class CartItemsView(CustomerView):
    def post(self, request):
        serializer = CartAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = services.add_to_cart(request.user, **serializer.validated_data)
        return cart_response(
            request.user, status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class CartItemDetailView(CustomerView):
    def patch(self, request, book_id):
        serializer = CartUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.update_cart_item(request.user, book_id, serializer.validated_data["quantity"])
        return cart_response(request.user)

    def delete(self, request, book_id):
        services.remove_cart_item(request.user, book_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartMergeView(CustomerView):
    def post(self, request):
        serializer = CartMergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.merge_cart(request.user, serializer.validated_data["items"])
        return cart_response(request.user)


class WishlistView(ListAPIView):
    permission_classes = [IsAuthenticated, IsCustomer]
    serializer_class = WishlistItemSerializer

    def get_queryset(self):
        return services.wishlist_items(self.request.user)

    def post(self, request):
        serializer = WishlistAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry, created = services.add_to_wishlist(
            request.user, serializer.validated_data["book_id"]
        )
        return Response(
            {"book": BookListSerializer(entry.book).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WishlistItemView(CustomerView):
    def delete(self, request, book_id):
        services.remove_from_wishlist(request.user, book_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
