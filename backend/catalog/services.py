"""Nghiệp vụ danh mục sách: nhập sách từ file CSV (B03), truy vấn sách cho API (B05)."""

import csv
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404

from orders.models import Order, OrderItem
from reviews.models import Review
from shopping.models import Wishlist

from .models import Author, Book, BookAuthor, BookCategory, Category, Publisher
from .utils import make_slug

REQUIRED_COLUMNS = ("title", "authors", "categories", "publisher", "price", "stock", "description")
OPTIONAL_COLUMNS = ("publish_year", "pages", "cover_image")
LIST_SEPARATOR = ";"
MIN_DESCRIPTION_WORDS = 50
COVERS_SUBDIR = "covers"


class ImportFormatError(Exception):
    """File CSV sai định dạng chung (không đọc được, thiếu cột ở dòng tiêu đề)."""


class RowError(Exception):
    """Một dòng dữ liệu không hợp lệ; dòng này bị bỏ qua."""


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class BookRow:
    title: str
    authors: list[str]
    categories: list[str]
    publisher: str
    price: int
    stock: int
    description: str
    publish_year: int | None
    pages: int | None
    cover_image: str


def _clean(value):
    """Bỏ khoảng trắng đầu cuối và khoảng trắng thừa ở giữa."""
    return " ".join((value or "").split())


def _split_list(value):
    items = []
    for part in (value or "").split(LIST_SEPARATOR):
        name = _clean(part)
        if name and name not in items:
            items.append(name)
    return items


def _parse_int(value, column, *, required, min_value=None, max_value=None):
    text = (value or "").strip()
    if not text:
        if required:
            raise RowError(f"thiếu giá trị cột {column}")
        return None
    try:
        number = int(text)
    except ValueError:
        raise RowError(f"cột {column} phải là số nguyên (nhận được '{text}')") from None
    if min_value is not None and number < min_value:
        raise RowError(f"cột {column} phải lớn hơn hoặc bằng {min_value}")
    if max_value is not None and number > max_value:
        raise RowError(f"cột {column} phải nhỏ hơn hoặc bằng {max_value}")
    return number


def _check_length(value, column, max_length):
    if len(value) > max_length:
        raise RowError(f"cột {column} dài quá {max_length} ký tự")


def _parse_row(row):
    if None in row:
        raise RowError("số cột nhiều hơn dòng tiêu đề")

    for column in ("title", "authors", "categories", "publisher", "description"):
        if not _clean(row.get(column)):
            raise RowError(f"thiếu giá trị cột {column}")

    title = _clean(row["title"])
    publisher = _clean(row["publisher"])
    authors = _split_list(row["authors"])
    categories = _split_list(row["categories"])
    if not authors:
        raise RowError("thiếu giá trị cột authors")
    if not categories:
        raise RowError("thiếu giá trị cột categories")

    _check_length(title, "title", Book._meta.get_field("title").max_length)
    _check_length(publisher, "publisher", Publisher._meta.get_field("name").max_length)
    for name in authors:
        _check_length(name, "authors", Author._meta.get_field("name").max_length)
    for name in categories:
        _check_length(name, "categories", Category._meta.get_field("name").max_length)

    return BookRow(
        title=title,
        authors=authors,
        categories=categories,
        publisher=publisher,
        price=_parse_int(row.get("price"), "price", required=True, min_value=0),
        stock=_parse_int(row.get("stock"), "stock", required=True, min_value=0),
        # Giữ nguyên xuống dòng trong mô tả, chỉ bỏ khoảng trắng đầu cuối
        description=row["description"].strip(),
        publish_year=_parse_int(
            row.get("publish_year"), "publish_year", required=False, min_value=1, max_value=9999
        ),
        pages=_parse_int(row.get("pages"), "pages", required=False, min_value=1),
        cover_image=(row.get("cover_image") or "").strip(),
    )


def _get_author(name):
    # Tên tác giả không UNIQUE: dùng bản ghi đầu tiên nếu đã có
    author = Author.objects.filter(name=name).order_by("id").first()
    return author or Author.objects.create(name=name)


def _get_category(name):
    category = Category.objects.filter(name=name).first()
    if category:
        return category
    slug = make_slug(name, Category, Category._meta.get_field("slug").max_length)
    return Category.objects.create(name=name, slug=slug)


def _copy_cover(file_name, covers_dir):
    """Chép ảnh bìa vào media/covers/; trả về đường dẫn lưu trong DB, None nếu không có file."""
    # Chỉ lấy tên file, không cho phép đường dẫn ra ngoài thư mục ảnh
    name = Path(file_name).name
    source = Path(covers_dir) / name
    if not name or not source.is_file():
        return None
    target_dir = Path(settings.MEDIA_ROOT) / COVERS_SUBDIR
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target_dir / name)
    return f"{COVERS_SUBDIR}/{name}"


def _save_book(data, cover_path):
    """Tạo mới hoặc cập nhật sách. Trả về True nếu tạo mới."""
    # Nhận diện sách đã có theo title + tác giả đầu tiên
    book = (
        Book.objects.filter(title=data.title, authors__name=data.authors[0]).order_by("id").first()
    )
    created = book is None
    if created:
        slug_max = Book._meta.get_field("slug").max_length
        book = Book(title=data.title, slug=make_slug(data.title, Book, slug_max))

    book.publisher, _ = Publisher.objects.get_or_create(name=data.publisher)
    book.price = data.price
    book.stock = data.stock
    book.description = data.description
    book.publish_year = data.publish_year
    book.pages = data.pages
    book.cover_image = cover_path
    book.save()

    book.authors.set([_get_author(name) for name in data.authors])
    book.categories.set([_get_category(name) for name in data.categories])
    return created


def import_books_from_csv(path, covers_dir=None):
    """Nhập sách từ CSV. Dòng lỗi bị bỏ qua và ghi vào result.errors kèm số dòng.

    Chạy lại nhiều lần không tạo sách trùng: sách đã có thì cập nhật (giữ nguyên slug).
    """
    path = Path(path)
    covers_dir = Path(covers_dir) if covers_dir else path.parent / "covers"
    result = ImportResult()

    try:
        # utf-8-sig: chấp nhận cả file có BOM do Excel lưu
        handle = path.open(encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise ImportFormatError(f"Không mở được file {path}: {exc.strerror}") from exc

    with handle:
        reader = csv.DictReader(handle)
        try:
            header = [(name or "").strip() for name in (reader.fieldnames or [])]
        except UnicodeDecodeError as exc:
            raise ImportFormatError("File không phải UTF-8.") from exc
        missing = [column for column in REQUIRED_COLUMNS if column not in header]
        if missing:
            raise ImportFormatError("Thiếu cột bắt buộc ở dòng tiêu đề: " + ", ".join(missing))
        reader.fieldnames = header

        previous_line = reader.line_num
        try:
            for row in reader:
                # Số dòng bắt đầu của bản ghi (mô tả có thể xuống dòng trong dấu ngoặc kép)
                line = previous_line + 1
                previous_line = reader.line_num
                _import_row(row, line, covers_dir, result)
        except UnicodeDecodeError as exc:
            raise ImportFormatError("File không phải UTF-8.") from exc

    return result


def _import_row(row, line, covers_dir, result):
    try:
        data = _parse_row(row)
    except RowError as exc:
        result.errors.append(f"Dòng {line}: {exc}")
        return

    cover_path = None
    if data.cover_image:
        cover_path = _copy_cover(data.cover_image, covers_dir)
        if cover_path is None:
            result.warnings.append(
                f"Dòng {line}: không tìm thấy ảnh bìa '{data.cover_image}', dùng ảnh mặc định"
            )

    if len(data.description.split()) < MIN_DESCRIPTION_WORDS:
        result.warnings.append(f"Dòng {line}: mô tả ngắn hơn {MIN_DESCRIPTION_WORDS} từ")

    try:
        # Mỗi dòng một transaction: dòng lỗi không ảnh hưởng các dòng khác
        with transaction.atomic():
            created = _save_book(data, cover_path)
    except DatabaseError as exc:
        result.errors.append(f"Dòng {line}: lỗi khi lưu ({exc.__class__.__name__})")
        return

    if created:
        result.created += 1
    else:
        result.updated += 1


# ===== Truy vấn sách cho API danh mục (03-api.md mục 3) =====

DEFAULT_BOOK_ORDERING = "-created_at"
BOOK_ORDERINGS = ("-created_at", "price", "-price", "-sold_count", "-avg_rating")


def authors_prefetch(prefix: str = "") -> Prefetch:
    """Prefetch tác giả của sách (giữ thứ tự nhập) cho BookListSerializer.

    prefix dùng khi đi từ bảng khác tới sách, ví dụ "book__" cho giỏ hàng, yêu thích.
    """
    return Prefetch(
        f"{prefix}bookauthor_set",
        queryset=BookAuthor.objects.select_related("author").order_by("id"),
    )


def book_list_queryset():
    """Sách đang hiển thị, kèm tác giả (theo thứ tự nhập) để tránh truy vấn N+1."""
    return Book.objects.filter(is_active=True).prefetch_related(authors_prefetch())


def book_detail_queryset():
    return (
        book_list_queryset()
        .select_related("publisher")
        .prefetch_related(
            Prefetch(
                "bookcategory_set",
                queryset=BookCategory.objects.select_related("category").order_by("category__name"),
            )
        )
    )


def filter_books(params: dict):
    """Lọc, sắp xếp danh sách sách theo tham số đã kiểm tra (BookQuerySerializer).

    Sách bị ẩn không bao giờ được trả về, kể cả khi lấy theo `ids`.
    Lọc qua bảng nối dùng Exists để không sinh dòng trùng (không cần distinct).
    """
    qs = book_list_queryset()

    if params.get("category"):
        qs = qs.filter(
            Exists(
                BookCategory.objects.filter(book=OuterRef("pk"), category__slug=params["category"])
            )
        )
    if params.get("author") is not None:
        qs = qs.filter(
            Exists(BookAuthor.objects.filter(book=OuterRef("pk"), author_id=params["author"]))
        )
    if params.get("publisher") is not None:
        qs = qs.filter(publisher_id=params["publisher"])
    if params.get("min_price") is not None:
        qs = qs.filter(price__gte=params["min_price"])
    if params.get("max_price") is not None:
        qs = qs.filter(price__lte=params["max_price"])
    if params.get("in_stock"):
        qs = qs.filter(stock__gt=0)
    if params.get("ids"):
        qs = qs.filter(id__in=params["ids"])
    if params.get("q"):
        # Tìm đơn giản: unaccent + ILIKE trên tên sách và tên tác giả (dùng tới khi có B18).
        # Lookup unaccent bỏ dấu cả hai vế; icontains tự thoát ký tự %, _
        keyword = params["q"]
        qs = qs.filter(
            Q(title__unaccent__icontains=keyword)
            | Exists(
                BookAuthor.objects.filter(
                    book=OuterRef("pk"), author__name__unaccent__icontains=keyword
                )
            )
        )

    ordering = params.get("ordering") or DEFAULT_BOOK_ORDERING
    # id làm khóa phụ để phân trang ổn định khi giá trị sắp xếp bằng nhau
    return qs.order_by(ordering, "-id")


def get_active_book_or_404(slug: str, queryset=None) -> Book:
    """Sách bị ẩn coi như không tồn tại ở phía khách hàng (trả 404)."""
    base = queryset if queryset is not None else Book.objects.filter(is_active=True)
    return get_object_or_404(base, slug=slug, is_active=True)


def personal_book_info(user, book: Book) -> dict:
    """Các trường cá nhân của chi tiết sách; khách vãng lai nhận false/false/null."""
    if user is None or not user.is_authenticated:
        return {"is_in_wishlist": False, "can_review": False, "my_review": None}

    # Trả cả đánh giá đã bị quản trị viên ẩn, để khách hàng biết đánh giá đang bị ẩn
    my_review = Review.objects.filter(user=user, book=book).first()
    has_completed_order = OrderItem.objects.filter(
        order__user=user, order__status=Order.Status.COMPLETED, book=book
    ).exists()
    return {
        "is_in_wishlist": Wishlist.objects.filter(user=user, book=book).exists(),
        # BR11: đã có đơn completed chứa sách và chưa đánh giá
        "can_review": has_completed_order and my_review is None,
        "my_review": my_review,
    }


def visible_reviews(book: Book):
    """Đánh giá đang hiển thị của sách, mới nhất trước."""
    return (
        Review.objects.filter(book=book, is_visible=True)
        .select_related("user")
        .order_by("-created_at", "-id")
    )
