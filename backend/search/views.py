"""API tìm kiếm (03-api.md mục 4). Không ghi hành vi; `/api/search` ghi `search_logs`."""

from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from catalog.models import Category
from catalog.serializers import BookListSerializer
from config.pagination import StandardPagination
from recommendations.lists import books_in_order
from search import services
from search.serializers import SearchQuerySerializer, SuggestionQuerySerializer


def _books(request, books):
    return BookListSerializer(books, many=True, context={"request": request}).data


class SearchSuggestionView(APIView):
    """Trạng thái 1 (`q` rỗng) và trạng thái 2 (`q` từ 2 ký tự). Không ghi `search_logs`."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "search_suggestions"

    def get(self, request):
        params = SuggestionQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        keyword = params.validated_data.get("q", "")
        if not keyword:
            data = services.empty_box_suggestions(
                request.user, params.validated_data.get("category_ids")
            )
            data["recommended_books"] = _books(request, data["recommended_books"])
            return Response(data)
        data = services.typing_suggestions(keyword, request.user)
        data["books"] = _books(request, data["books"])
        return Response(data)


class SearchView(APIView):
    """Trạng thái 3 (có kết quả) và 4 (không có kết quả). Trang 1 ghi một dòng `search_logs`."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "search"

    def get(self, request):
        params = SearchQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        keyword = params.validated_data["q"]
        slug = params.validated_data.get("category") or None

        result = services.search(keyword, request.user, slug)
        paginator: PageNumberPagination = StandardPagination()
        page_ids = paginator.paginate_queryset(result.ids, request, view=self)
        if paginator.page.number == 1:
            # Trang 2, 3... là cùng một lượt tìm: không ghi trùng
            category = Category.objects.filter(slug=slug).first() if slug else None
            services.log_search(request.user, keyword, category, len(result.ids))

        fallback = None
        if result.fallback_source is not None:
            fallback = {
                "source": result.fallback_source,
                "results": _books(request, result.fallback_books),
            }
        return Response(
            {
                "count": paginator.page.paginator.count,
                "next": paginator.get_next_link(),
                "previous": paginator.get_previous_link(),
                "results": _books(request, books_in_order(page_ids)),
                "did_you_mean": result.did_you_mean,
                "fallback": fallback,
                "recommendations_source": result.recommendations_source,
                "recommendations": _books(request, result.recommendations),
            }
        )
