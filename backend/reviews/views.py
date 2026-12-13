"""API sửa đánh giá (03-api.md mục 8). Tạo đánh giá nằm ở catalog/views.py::BookReviewListView
vì dùng chung đường dẫn /api/books/{slug}/reviews với danh sách đánh giá công khai.
"""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from catalog.serializers import MyReviewSerializer
from reviews import services
from reviews.serializers import ReviewUpdateSerializer


class ReviewDetailView(APIView):
    permission_classes = [IsAuthenticated, IsCustomer]

    def patch(self, request, pk):
        serializer = ReviewUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = services.update_review(request.user, pk, serializer.validated_data)
        return Response(MyReviewSerializer(review).data)
