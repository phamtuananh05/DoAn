"""URL chỉ dùng trong test, gồm các view thử để kiểm tra cấu hình chung."""

from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.urls import include, path
from rest_framework import serializers, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.routers import SimpleRouter
from rest_framework.views import APIView

from accounts.permissions import RequireXRequestedWith
from config.exceptions import ApiError
from config.pagination import StandardPagination


class PublicView(APIView):
    permission_classes = [AllowAny]


class BusinessErrorView(PublicView):
    def get(self, request):
        raise ApiError("OUT_OF_STOCK", details={"book_id": 5, "available": 2})


class SampleSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class ValidateView(PublicView):
    def post(self, request):
        SampleSerializer(data=request.data).is_valid(raise_exception=True)
        return Response({"ok": True})


class ProtectedView(APIView):
    # Dùng quyền mặc định IsAuthenticated
    def get(self, request):
        return Response({"ok": True})


class DeniedView(PublicView):
    def get(self, request):
        raise PermissionDenied


class MissingView(PublicView):
    def get(self, request):
        raise Http404


class CrashView(PublicView):
    def get(self, request):
        raise RuntimeError("chi tiết nội bộ không được lộ ra")


class NumbersView(PublicView):
    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(list(range(250)), request, view=self)
        return paginator.get_paginated_response(page)


class CsrfProtectedView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny, RequireXRequestedWith]

    def post(self, request):
        return Response({"ok": True})


class ItemViewSet(viewsets.ViewSet):
    permission_classes = [AllowAny]

    def list(self, request):
        return Response([])


router = SimpleRouter(trailing_slash=False)
router.register("items", ItemViewSet, basename="item")

urlpatterns = [
    path("test/business-error", BusinessErrorView.as_view()),
    path("test/validate", ValidateView.as_view()),
    path("test/protected", ProtectedView.as_view()),
    path("test/denied", DeniedView.as_view()),
    path("test/missing", MissingView.as_view()),
    path("test/crash", CrashView.as_view()),
    path("test/numbers", NumbersView.as_view()),
    path("test/csrf", CsrfProtectedView.as_view()),
    path("test/", include(router.urls)),
]

handler404 = "config.exceptions.json_page_not_found"
handler500 = "config.exceptions.json_server_error"
