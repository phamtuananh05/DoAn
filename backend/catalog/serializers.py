"""Serializer cho API danh mục sách (03-api.md mục 3)."""

from rest_framework import serializers

from catalog.models import Author, Book, Category, Publisher
from catalog.services import BOOK_ORDERINGS
from config.fields import MoneyField
from reviews.models import Review

MAX_IDS = 100


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class AuthorBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ["id", "name"]


class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = ["id", "name"]


# ===== Tham số của GET /api/books =====


class IdListField(serializers.Field):
    """Danh sách id dạng "5,9,14": số nguyên dương, loại trùng, tối đa MAX_IDS id."""

    default_error_messages = {
        "invalid": "Danh sách id phải là các số nguyên dương, cách nhau bởi dấu phẩy.",
        "max_items": f"Chỉ lấy được tối đa {MAX_IDS} sách một lần.",
    }

    def to_internal_value(self, data):
        ids = []
        for part in str(data).split(","):
            part = part.strip()
            if not part:
                continue
            if not part.isdigit() or int(part) < 1:
                self.fail("invalid")
            if int(part) not in ids:
                ids.append(int(part))
        if not ids:
            self.fail("invalid")
        if len(ids) > MAX_IDS:
            self.fail("max_items")
        return ids


class BookQuerySerializer(serializers.Serializer):
    """Kiểm tra query string; tham số sai trả 400 VALIDATION_ERROR."""

    category = serializers.CharField(required=False, max_length=120)
    author = serializers.IntegerField(
        required=False,
        min_value=1,
        error_messages={
            "invalid": "Mã tác giả phải là số nguyên.",
            "min_value": "Mã tác giả không hợp lệ.",
        },
    )
    publisher = serializers.IntegerField(
        required=False,
        min_value=1,
        error_messages={
            "invalid": "Mã nhà xuất bản phải là số nguyên.",
            "min_value": "Mã nhà xuất bản không hợp lệ.",
        },
    )
    min_price = MoneyField(required=False)
    max_price = MoneyField(required=False)
    in_stock = serializers.ChoiceField(
        required=False,
        choices=["true", "false"],
        error_messages={"invalid_choice": "Giá trị phải là true hoặc false."},
    )
    ids = IdListField(required=False)
    q = serializers.CharField(
        required=False, allow_blank=True, max_length=255, trim_whitespace=True
    )
    ordering = serializers.ChoiceField(
        required=False,
        choices=BOOK_ORDERINGS,
        error_messages={"invalid_choice": "Cách sắp xếp không hợp lệ."},
    )

    def validate_q(self, value):
        # Gộp khoảng trắng thừa; chuỗi rỗng coi như không tìm
        return " ".join(value.split())

    def validate_in_stock(self, value):
        return value == "true"


# ===== Dữ liệu sách =====


def _authors_of(book):
    # Đọc từ bookauthor_set đã prefetch (giữ thứ tự nhập), không sinh thêm truy vấn
    return [{"id": link.author.id, "name": link.author.name} for link in book.bookauthor_set.all()]


class BookListSerializer(serializers.ModelSerializer):
    """Định dạng sách chung cho mọi danh sách sách, kể cả gợi ý (03-api.md mục 3)."""

    authors = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()
    price = MoneyField()
    avg_rating = serializers.FloatField()

    class Meta:
        model = Book
        fields = [
            "id",
            "slug",
            "title",
            "authors",
            "cover_image",
            "price",
            "stock",
            "avg_rating",
            "rating_count",
            "sold_count",
        ]

    def get_authors(self, book):
        return _authors_of(book)

    def get_cover_image(self, book):
        # Đường dẫn tương đối /media/covers/...; NULL thì frontend dùng ảnh giữ chỗ
        return book.cover_image.url if book.cover_image else None


class MyReviewSerializer(serializers.ModelSerializer):
    """Đánh giá của chính khách hàng; is_visible = false nghĩa là đang bị quản trị viên ẩn."""

    class Meta:
        model = Review
        fields = ["id", "rating", "comment", "is_visible", "created_at", "updated_at"]


class BookDetailSerializer(BookListSerializer):
    publisher = PublisherSerializer()
    categories = serializers.SerializerMethodField()
    is_in_wishlist = serializers.SerializerMethodField()
    can_review = serializers.SerializerMethodField()
    my_review = serializers.SerializerMethodField()

    class Meta(BookListSerializer.Meta):
        fields = [
            *BookListSerializer.Meta.fields,
            "description",
            "publisher",
            "categories",
            "publish_year",
            "pages",
            "is_in_wishlist",
            "can_review",
            "my_review",
        ]

    def get_categories(self, book):
        return [CategorySerializer(link.category).data for link in book.bookcategory_set.all()]

    def _personal(self):
        return self.context["personal"]

    def get_is_in_wishlist(self, book):
        return self._personal()["is_in_wishlist"]

    def get_can_review(self, book):
        return self._personal()["can_review"]

    def get_my_review(self, book):
        review = self._personal()["my_review"]
        return MyReviewSerializer(review).data if review else None


class ReviewPublicSerializer(serializers.ModelSerializer):
    """Đánh giá hiển thị công khai: chỉ họ tên người viết, không lộ email."""

    user_name = serializers.CharField(source="user.full_name")

    class Meta:
        model = Review
        fields = ["id", "user_name", "rating", "comment", "created_at", "updated_at"]
