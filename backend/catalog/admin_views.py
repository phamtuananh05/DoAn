"""API quản trị danh mục và sách (03-api.md mục 10.1). Chỉ quản trị viên (role = admin).

Logic nằm trong catalog/services.py. Không có API xóa sách (BR12): sách chỉ ẩn bằng is_active.
"""

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import ADMIN_PERMISSIONS
from catalog import services
from catalog.admin_serializers import (
    AdminAuthorSerializer,
    AdminBookDetailSerializer,
    AdminBookListSerializer,
    AdminBookQuerySerializer,
    AdminBookWriteSerializer,
    AdminCategorySerializer,
    AdminPublisherSerializer,
    AuthorWriteSerializer,
    CategoryWriteSerializer,
    PublisherWriteSerializer,
    TaxonomyQuerySerializer,
)
from catalog.models import Author, Category, Publisher

# ===== Sách =====


class AdminBookListView(ListAPIView):
    """GET: danh sách mọi sách (kể cả bị ẩn). POST: thêm sách."""

    permission_classes = ADMIN_PERMISSIONS
    serializer_class = AdminBookListSerializer

    def get_queryset(self):
        params = AdminBookQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.filter_admin_books(params.validated_data)

    def post(self, request):
        serializer = AdminBookWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        book = services.create_book(serializer.validated_data)
        return Response(
            AdminBookDetailSerializer(services.get_admin_book(book.id)).data,
            status=status.HTTP_201_CREATED,
        )


class AdminBookDetailView(APIView):
    """GET: xem sách. PATCH: sửa, ẩn hoặc hiện. Không có DELETE (405)."""

    permission_classes = ADMIN_PERMISSIONS

    def get(self, request, pk):
        return Response(AdminBookDetailSerializer(services.get_admin_book(pk)).data)

    def patch(self, request, pk):
        # Sách không tồn tại → 404 trước khi kiểm tra dữ liệu gửi lên
        services.get_admin_book(pk)
        serializer = AdminBookWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        services.update_book(pk, serializer.validated_data)
        return Response(AdminBookDetailSerializer(services.get_admin_book(pk)).data)


class AdminBookCoverView(APIView):
    """Tải ảnh bìa (multipart/form-data, trường `file`): JPG/PNG/WebP, tối đa 2 MB."""

    permission_classes = ADMIN_PERMISSIONS
    parser_classes = [MultiPartParser]

    def post(self, request, pk):
        services.get_admin_book(pk)
        file = request.FILES.get("file")
        if file is None:
            raise ValidationError({"file": ["Vui lòng chọn ảnh bìa."]})
        book = services.set_book_cover(pk, file)
        return Response(AdminBookDetailSerializer(book).data)


# ===== Thể loại, tác giả, nhà xuất bản =====


class _TaxonomyListView(ListAPIView):
    """GET: danh sách kèm book_count, ?search= không dấu. POST: thêm."""

    permission_classes = ADMIN_PERMISSIONS
    model = None
    write_serializer_class = None

    def get_queryset(self):
        params = TaxonomyQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        return services.taxonomy_queryset(self.model, params.validated_data.get("search", ""))

    def post(self, request):
        serializer = self.write_serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = services.create_taxonomy(self.model, serializer.validated_data)
        return Response(self.get_serializer(obj).data, status=status.HTTP_201_CREATED)


class _TaxonomyDetailView(APIView):
    """PATCH: sửa. DELETE: xóa khi không còn sách liên kết, còn thì 400 IN_USE."""

    permission_classes = ADMIN_PERMISSIONS
    model = None
    serializer_class = None
    write_serializer_class = None

    def patch(self, request, pk):
        services.get_taxonomy(self.model, pk)
        serializer = self.write_serializer_class(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        obj = services.update_taxonomy(self.model, pk, serializer.validated_data)
        return Response(self.serializer_class(obj).data)

    def delete(self, request, pk):
        services.delete_taxonomy(self.model, pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCategoryListView(_TaxonomyListView):
    model = Category
    serializer_class = AdminCategorySerializer
    write_serializer_class = CategoryWriteSerializer


class AdminCategoryDetailView(_TaxonomyDetailView):
    model = Category
    serializer_class = AdminCategorySerializer
    write_serializer_class = CategoryWriteSerializer


class AdminAuthorListView(_TaxonomyListView):
    model = Author
    serializer_class = AdminAuthorSerializer
    write_serializer_class = AuthorWriteSerializer


class AdminAuthorDetailView(_TaxonomyDetailView):
    model = Author
    serializer_class = AdminAuthorSerializer
    write_serializer_class = AuthorWriteSerializer


class AdminPublisherListView(_TaxonomyListView):
    model = Publisher
    serializer_class = AdminPublisherSerializer
    write_serializer_class = PublisherWriteSerializer


class AdminPublisherDetailView(_TaxonomyDetailView):
    model = Publisher
    serializer_class = AdminPublisherSerializer
    write_serializer_class = PublisherWriteSerializer
