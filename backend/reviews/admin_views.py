"""API quản trị đánh giá (03-api.md mục 10.2, UC24). Logic nằm trong reviews/services.py."""

from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ADMIN_PERMISSIONS
from reviews import services
from reviews.admin_serializers import (
    AdminReviewQuerySerializer,
    AdminReviewSerializer,
    ReviewVisibilitySerializer,
)


class AdminReviewListView(ListAPIView):
    permission_classes = ADMIN_PERMISSIONS
    serializer_class = AdminReviewSerializer

    def get_queryset(self):
        params = AdminReviewQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.filter_admin_reviews(params.validated_data)


class AdminReviewDetailView(APIView):
    """PATCH {is_visible}: ẩn hoặc hiện, tính lại avg_rating, rating_count."""

    permission_classes = ADMIN_PERMISSIONS

    def patch(self, request, pk):
        serializer = ReviewVisibilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = services.set_review_visibility(pk, serializer.validated_data["is_visible"])
        return Response(AdminReviewSerializer(review).data)
