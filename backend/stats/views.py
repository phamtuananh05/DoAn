"""API thống kê cho quản trị viên (03-api.md mục 10.4, UC26). Logic nằm trong stats/services.py."""

from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ADMIN_PERMISSIONS
from stats import services
from stats.serializers import (
    OverviewQuerySerializer,
    RevenueQuerySerializer,
    TopBookSerializer,
    TopBooksQuerySerializer,
)


def _params(serializer_class, request) -> dict:
    params = serializer_class(data=request.query_params)
    params.is_valid(raise_exception=True)
    return params.validated_data


class StatsView(APIView):
    permission_classes = ADMIN_PERMISSIONS


class OverviewView(StatsView):
    def get(self, request):
        params = _params(OverviewQuerySerializer, request)
        return Response(services.overview(params["from"], params["to"]))


class RevenueView(StatsView):
    def get(self, request):
        params = _params(RevenueQuerySerializer, request)
        return Response(services.revenue(params["from"], params["to"], params["group_by"]))


class TopBooksView(StatsView):
    def get(self, request):
        params = _params(TopBooksQuerySerializer, request)
        books = services.top_books(params["from"], params["to"], params["limit"])
        return Response(
            [
                {
                    "book": TopBookSerializer(book).data,
                    "quantity": book.quantity,
                    "revenue": int(book.revenue),
                }
                for book in books
            ]
        )


class OrdersByStatusView(StatsView):
    def get(self, request):
        return Response(services.orders_by_status())
