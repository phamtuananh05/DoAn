"""Sách, thể loại, tác giả, nhà xuất bản (02-database.md mục 3.2)."""

from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Author(models.Model):
    name = models.CharField(max_length=150)
    bio = models.TextField(blank=True)

    class Meta:
        db_table = "authors"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Publisher(models.Model):
    name = models.CharField(max_length=150, unique=True)

    class Meta:
        db_table = "publishers"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True)
    # Mô tả sách, dùng cho TF-IDF
    description = models.TextField()
    price = models.DecimalField(max_digits=12, decimal_places=0)
    stock = models.IntegerField()
    # Ảnh bìa trong media/covers/; NULL thì frontend hiển thị ảnh giữ chỗ
    cover_image = models.ImageField(upload_to="covers/", max_length=255, null=True, blank=True)
    publisher = models.ForeignKey(Publisher, on_delete=models.PROTECT, related_name="books")
    publish_year = models.SmallIntegerField(null=True, blank=True)
    pages = models.IntegerField(null=True, blank=True)
    # FALSE = bị ẩn (BR12); sách không bao giờ bị xóa
    is_active = models.BooleanField(default=True)
    # Trường tính sẵn cho gợi ý bán chạy, đánh giá cao
    sold_count = models.IntegerField(default=0)
    avg_rating = models.DecimalField(max_digits=2, decimal_places=1, default=0)
    rating_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    authors = models.ManyToManyField(Author, through="BookAuthor", related_name="books")
    categories = models.ManyToManyField(Category, through="BookCategory", related_name="books")

    class Meta:
        db_table = "books"
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="books_price_gte_0"),
            models.CheckConstraint(condition=models.Q(stock__gte=0), name="books_stock_gte_0"),
        ]

    def __str__(self):
        return self.title


class BookAuthor(models.Model):
    """Bảng nối sách – tác giả; tác giả còn sách thì không xóa được (mục 6).

    `position` (0, 1, 2...) là thứ tự hiển thị tác giả của sách. Ghi qua
    `catalog.services.set_book_authors`, không dùng `book.authors.set/add` (thiếu thứ tự).
    """

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    author = models.ForeignKey(Author, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "book_authors"
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["book", "author"], name="uniq_book_author"),
            models.UniqueConstraint(fields=["book", "position"], name="uniq_book_author_position"),
        ]

    def __str__(self):
        return f"{self.book_id} - {self.author_id}"


class BookCategory(models.Model):
    """Bảng nối sách – thể loại; thể loại còn sách thì không xóa được (mục 6)."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)

    class Meta:
        db_table = "book_categories"
        constraints = [
            models.UniqueConstraint(fields=["book", "category"], name="uniq_book_category"),
        ]

    def __str__(self):
        return f"{self.book_id} - {self.category_id}"
