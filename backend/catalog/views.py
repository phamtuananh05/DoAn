"""API danh mục sách (03-api.md mục 3). Logic truy vấn nằm trong catalog/services.py.

Mọi API công khai nhưng vẫn đọc token nếu có: có token thì cá nhân hóa; token hết hạn trả
401 TOKEN_INVALID để frontend refresh (mục 1.2).
"""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from catalog import services
from catalog.models import Author, Category, Publisher
from catalog.serializers import (
    AuthorBriefSerializer,
    BookDetailSerializer,
    BookListSerializer,
    BookQuerySerializer,
    CategorySerializer,
    MyReviewSerializer,
    PublisherSerializer,
    ReviewPublicSerializer,
)
from interactions.models import UserInteraction
from interactions.services import record_interaction
from recommendations.lists import also_liked_books, similar_books
from reviews import services as review_services
from reviews.serializers import ReviewCreateSerializer


class CategoryListView(ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = None
    serializer_class = CategorySerializer
    queryset = Category.objects.order_by(*services.BY_NAME)


class AuthorListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = AuthorBriefSerializer

    def get_queryset(self):
        qs = Author.objects.order_by(*services.BY_NAME)
        search = " ".join(self.request.query_params.get("search", "").split())
        if search:
            qs = qs.filter(name__unaccent__icontains=search)
        return qs


class PublisherListView(ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = None
    serializer_class = PublisherSerializer
    queryset = Publisher.objects.order_by(*services.BY_NAME)


class BookListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = BookListSerializer

    def get_queryset(self):
        params = BookQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.filter_books(params.validated_data)


class BookDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        book = services.get_active_book_or_404(slug, queryset=services.book_detail_queryset())
        # Chỉ ghi cho khách hàng (có chống đếm trùng); không ghi cho quản trị viên, khách vãng lai
        record_interaction(request.user, book, UserInteraction.Type.VIEW)
        personal = services.personal_book_info(request.user, book)
        return Response(BookDetailSerializer(book, context={"personal": personal}).data)


class BookSimilarView(APIView):
    """ "Sách tương tự" (CB sách – sách, 03-api.md mục 9). Không ghi hành vi."""

    permission_classes = [AllowAny]

    def get(self, request, slug):
        book = services.get_active_book_or_404(slug)
        source, books = similar_books(book, request.user)
        results = BookListSerializer(books, many=True, context={"request": request}).data
        return Response({"source": source, "results": results})


class BookAlsoLikedView(APIView):
    """ "Người đọc sách này cũng thích" (CF sách – sách, dự phòng CB; 03-api.md mục 9).

    Không ghi hành vi.
    """

    permission_classes = [AllowAny]

    def get(self, request, slug):
        book = services.get_active_book_or_404(slug)
        source, books = also_liked_books(book, request.user)
        results = BookListSerializer(books, many=True, context={"request": request}).data
        return Response({"source": source, "results": results})


class BookReviewListView(ListAPIView):
    """GET: đánh giá đang hiển thị (🌐). POST: khách hàng tạo đánh giá (👤, 03-api.md mục 8)."""

    serializer_class = ReviewPublicSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsCustomer()]
        return [AllowAny()]

    def get_queryset(self):
        book = services.get_active_book_or_404(self.kwargs["slug"])
        return services.visible_reviews(book)

    def post(self, request, slug):
        # Sách bị ẩn hoặc không tồn tại → 404, trước khi kiểm tra dữ liệu gửi lên
        book = services.get_active_book_or_404(slug)
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = review_services.create_review(request.user, book.id, **serializer.validated_data)
        return Response(MyReviewSerializer(review).data, status=status.HTTP_201_CREATED)
