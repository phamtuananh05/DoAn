"""API gợi ý (03-api.md mục 9). Không ghi hành vi."""

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.serializers import BookListSerializer
from recommendations.lists import home_books, popular_books
from recommendations.serializers import HomeQuerySerializer, PopularQuerySerializer


def _response(request, source, books):
    results = BookListSerializer(books, many=True, context={"request": request}).data
    return Response({"source": source, "results": results})


class HomeRecommendationView(APIView):
    """ "Dành cho bạn": Preference → Popularity (B15); Hybrid cho khách hàng có tương tác ở B17."""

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
