"""API gợi ý (03-api.md mục 9). Không ghi hành vi."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.serializers import BookListSerializer
from recommendations.lists import cart_books, home_books, popular_books
from recommendations.serializers import (
    CartQuerySerializer,
    HomeQuerySerializer,
    PopularQuerySerializer,
)


def _response(request, source, books):
    results = BookListSerializer(books, many=True, context={"request": request}).data
    return Response({"source": source, "results": results})


class HomeRecommendationView(APIView):
    """ "Dành cho bạn": Hybrid cho khách hàng có tương tác; còn lại Preference → Popularity."""

    permission_classes = [AllowAny]

    def get(self, request):
        params = HomeQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        source, books = home_books(request.user, params.validated_data.get("category_ids"))
        return _response(request, source, books)


class PopularRecommendationView(APIView):
    """ "Bán chạy" (`type=bestseller`), "Đánh giá cao" (`type=top_rated`)."""

    permission_classes = [AllowAny]

    def get(self, request):
        params = PopularQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        source, books = popular_books(params.validated_data["type"], request.user)
        return _response(request, source, books)


class CartRecommendationView(APIView):
    """ "Có thể bạn cần thêm": khách hàng dùng giỏ trên server, khách vãng lai gửi `book_ids`."""

    permission_classes = [AllowAny]

    def get(self, request):
        params = CartQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        source, books = cart_books(request.user, params.validated_data.get("book_ids"))
        return _response(request, source, books)
