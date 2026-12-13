"""Serializer cho API quản trị danh mục và sách (03-api.md mục 10.1)."""

from rest_framework import serializers

from catalog.models import Author, Category, Publisher
from catalog.serializers import BookListSerializer, CategorySerializer, PublisherSerializer
from config.fields import (
    BIGINT_MAX,
    BooleanQueryField,
    ExistingIdListField,
    MoneyField,
    StrictIntegerField,
)

INT_MAX = 2**31 - 1
SMALLINT_MAX = 2**15 - 1
EMPTY_LIST_ERRORS = {"empty": "Cần chọn ít nhất một mục."}


def collapse_spaces(value: str) -> str:
    """Bỏ khoảng trắng đầu cuối và khoảng trắng thừa ở giữa (giống khi nhập sách từ CSV)."""
    return " ".join(value.split())


# ===== Sách =====


class AdminBookQuerySerializer(serializers.Serializer):
    is_active = BooleanQueryField(required=False)
    low_stock = BooleanQueryField(required=False)
    search = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate_search(self, value):
        return collapse_spaces(value)


class AdminBookListSerializer(BookListSerializer):
    """Dòng sách ở trang quản trị: định dạng sách chung, thêm NXB, thể loại, trạng thái."""

    publisher = PublisherSerializer()
    categories = serializers.SerializerMethodField()

    class Meta(BookListSerializer.Meta):
        fields = [
            *BookListSerializer.Meta.fields,
            "publisher",
            "categories",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def get_categories(self, book):
        # Đọc từ bookcategory_set đã prefetch, không sinh thêm truy vấn
        return [CategorySerializer(link.category).data for link in book.bookcategory_set.all()]


class AdminBookDetailSerializer(AdminBookListSerializer):
    class Meta(AdminBookListSerializer.Meta):
        fields = [*AdminBookListSerializer.Meta.fields, "description", "publish_year", "pages"]


class AdminBookWriteSerializer(serializers.Serializer):
    """Thêm (đủ trường bắt buộc) hoặc sửa một phần (partial=True) sách.

    slug, ảnh bìa và các trường tính sẵn (sold_count, avg_rating, rating_count) không sửa
    được ở đây; gửi lên thì bị bỏ qua.
    """

    title = serializers.CharField(max_length=255)
    description = serializers.CharField()
    price = MoneyField()
    stock = StrictIntegerField(min_value=0, max_value=INT_MAX)
    publisher_id = StrictIntegerField(min_value=1, max_value=BIGINT_MAX)
    author_ids = ExistingIdListField(
        model=Author,
        missing_message="Tác giả không tồn tại",
        allow_empty=False,
        error_messages=EMPTY_LIST_ERRORS,
    )
    category_ids = ExistingIdListField(
        model=Category,
        missing_message="Thể loại không tồn tại",
        allow_empty=False,
        error_messages=EMPTY_LIST_ERRORS,
    )
    publish_year = StrictIntegerField(
        min_value=1, max_value=min(9999, SMALLINT_MAX), required=False, allow_null=True
    )
    pages = StrictIntegerField(min_value=1, max_value=INT_MAX, required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)

    def validate_title(self, value):
        return collapse_spaces(value)

    def validate_publisher_id(self, value):
        if not Publisher.objects.filter(pk=value).exists():
            raise serializers.ValidationError("Nhà xuất bản không tồn tại.")
        return value

    def validate(self, attrs):
        if self.partial and not attrs:
            raise serializers.ValidationError("Cần gửi ít nhất một trường cần sửa.")
        return attrs


# ===== Thể loại, tác giả, nhà xuất bản =====


class TaxonomyQuerySerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=255)


class AdminCategorySerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "book_count"]


class AdminAuthorSerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Author
        fields = ["id", "name", "bio", "book_count"]


class AdminPublisherSerializer(serializers.ModelSerializer):
    book_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Publisher
        fields = ["id", "name", "book_count"]


class _NameWriteSerializer(serializers.Serializer):
    def validate_name(self, value):
        return collapse_spaces(value)

    def validate(self, attrs):
        if self.partial and not attrs:
            raise serializers.ValidationError("Cần gửi ít nhất một trường cần sửa.")
        return attrs


class CategoryWriteSerializer(_NameWriteSerializer):
    """slug tạo từ tên khi thêm, giữ nguyên khi đổi tên; gửi slug lên thì bị bỏ qua."""

    name = serializers.CharField(max_length=100)
    description = serializers.CharField(required=False, allow_blank=True)


class AuthorWriteSerializer(_NameWriteSerializer):
    name = serializers.CharField(max_length=150)
    bio = serializers.CharField(required=False, allow_blank=True)


class PublisherWriteSerializer(_NameWriteSerializer):
    name = serializers.CharField(max_length=150)
