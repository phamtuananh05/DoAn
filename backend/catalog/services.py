"""Nghiệp vụ danh mục sách: nhập sách từ CSV (B03), truy vấn cho API (B05), quản trị (B09)."""

import csv
import shutil
import uuid
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.postgres.lookups import Unaccent
from django.core.files import File
from django.core.files.storage import default_storage
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import Count, Exists, OuterRef, Prefetch, ProtectedError, Q, Sum
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import NotFound

from config.exceptions import ApiError
from orders.models import Order, OrderItem
from recommendations.services import notify_books_content_changed_on_commit
from reviews.models import Review
from reviews.services import RATING_PRECISION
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
    # Sách đã có, không thay đổi (mặc định không cập nhật sách đã có)
    skipped: int = 0
    # Id sách đã có được cập nhật nội dung (--update), để báo tính lại TF-IDF
    updated_ids: list[int] = field(default_factory=list)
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


def _find_book(data):
    """Nhận diện sách đã có theo title + tác giả đầu tiên."""
    return (
        Book.objects.filter(title=data.title, authors__name=data.authors[0]).order_by("id").first()
    )


def _create_book(data, cover_path):
    slug_max = Book._meta.get_field("slug").max_length
    book = Book(
        title=data.title,
        slug=make_slug(data.title, Book, slug_max),
        publisher=Publisher.objects.get_or_create(name=data.publisher)[0],
        price=data.price,
        stock=data.stock,
        description=data.description,
        publish_year=data.publish_year,
        pages=data.pages,
        cover_image=cover_path,
    )
    book.save()
    set_book_authors(book, [_get_author(name).id for name in data.authors])
    book.categories.set([_get_category(name) for name in data.categories])
    return book


def _update_book_content(book, data) -> bool:
    """Cập nhật nội dung sách đã có theo CSV (--update). Trả True nếu có thay đổi.

    Chỉ ghi mô tả, NXB, năm, số trang, tác giả, thể loại. Không bao giờ đổi giá, tồn kho, ảnh bìa,
    trạng thái bán: các trường này do quản trị viên quản lý sau khi nhập.
    """
    publisher, _ = Publisher.objects.get_or_create(name=data.publisher)
    changed_fields = []
    for name, value in (
        ("description", data.description),
        ("publisher_id", publisher.id),
        ("publish_year", data.publish_year),
        ("pages", data.pages),
    ):
        if getattr(book, name) != value:
            setattr(book, name, value)
            changed_fields.append(name)

    authors_changed = set_book_authors(book, [_get_author(name).id for name in data.authors])
    categories = [_get_category(name) for name in data.categories]
    current_categories = set(book.categories.values_list("id", flat=True))
    categories_changed = current_categories != {category.id for category in categories}
    if categories_changed:
        book.categories.set(categories)

    changed = bool(changed_fields) or authors_changed or categories_changed
    if changed:
        book.updated_at = timezone.now()
        book.save(update_fields=[*changed_fields, "updated_at"])
    return changed


def import_books_from_csv(path, covers_dir=None, update: bool = False):
    """Nhập sách từ CSV. Dòng lỗi bị bỏ qua và ghi vào result.errors kèm số dòng.

    Chạy lại nhiều lần không tạo sách trùng. Sách đã có mặc định giữ nguyên hoàn toàn (giá, tồn
    kho, ảnh bìa có thể đã được quản trị viên sửa); `update=True` chỉ cập nhật nội dung (xem
    `_update_book_content`) và báo tính lại TF-IDF cho các sách đã đổi.
    """
    path = Path(path)
    covers_dir = Path(covers_dir) if covers_dir else path.parent / "covers"
    result = ImportResult()
    for line, row in _iter_csv_rows(path):
        _import_row(row, line, covers_dir, result, update)
    if result.updated_ids:
        notify_books_content_changed_on_commit(result.updated_ids)
    return result


@dataclass
class AuthorOrderSyncResult:
    rows: int = 0
    matched: int = 0
    unchanged: int = 0
    # Id sách đã (hoặc, khi dry_run, sẽ) được sắp lại thứ tự tác giả
    changed_ids: list[int] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def _iter_csv_rows(path):
    """Đọc CSV sách, trả về (số dòng bắt đầu của bản ghi, dict dòng); lỗi định dạng file thì báo."""
    path = Path(path)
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
                yield line, row
        except UnicodeDecodeError as exc:
            raise ImportFormatError("File không phải UTF-8.") from exc


@transaction.atomic
def sync_author_order_from_csv(path, dry_run: bool = False) -> AuthorOrderSyncResult:
    """Sắp lại thứ tự tác giả của sách đã có theo file CSV; không đổi dữ liệu nào khác.

    Sách được nhận diện theo tên sách và **tập** tên tác giả (không dựa vào tác giả đầu tiên vì
    chính thứ tự có thể đang sai). Không tìm thấy, tìm thấy nhiều sách hoặc tập tác giả khác
    (quản trị viên đã sửa) thì bỏ qua. Sách không có trong CSV giữ nguyên.
    """
    result = AuthorOrderSyncResult()
    for line, row in _iter_csv_rows(path):
        result.rows += 1
        try:
            data = _parse_row(row)
        except RowError as exc:
            result.skipped.append(f"Dòng {line}: {exc}")
            continue

        wanted_names = data.authors
        matches = []
        candidates = Book.objects.filter(title=data.title).prefetch_related(authors_prefetch())
        for book in candidates.order_by("id"):
            links = list(book.bookauthor_set.all())
            if sorted(link.author.name for link in links) == sorted(wanted_names):
                matches.append((book, links))
        if len(matches) != 1:
            reason = "không tìm thấy sách" if not matches else "nhiều sách trùng"
            result.skipped.append(f"Dòng {line}: {reason} '{data.title}'")
            continue

        result.matched += 1
        book, links = matches[0]
        if [link.author.name for link in links] == wanted_names:
            result.unchanged += 1
            continue

        result.changed_ids.append(book.id)
        if not dry_run:
            id_by_name = {link.author.name: link.author_id for link in links}
            set_book_authors(book, [id_by_name[name] for name in wanted_names])

    if result.changed_ids and not dry_run:
        # Đổi thứ tự tác giả là đổi nội dung (như API quản trị): cập nhật updated_at, báo TF-IDF
        Book.objects.filter(id__in=result.changed_ids).update(updated_at=timezone.now())
        notify_books_content_changed_on_commit(result.changed_ids)
    return result


def _import_row(row, line, covers_dir, result, update):
    try:
        data = _parse_row(row)
    except RowError as exc:
        result.errors.append(f"Dòng {line}: {exc}")
        return

    if len(data.description.split()) < MIN_DESCRIPTION_WORDS:
        result.warnings.append(f"Dòng {line}: mô tả ngắn hơn {MIN_DESCRIPTION_WORDS} từ")

    book = _find_book(data)
    if book is not None and not update:
        result.skipped += 1
        return

    try:
        # Mỗi dòng một transaction: dòng lỗi không ảnh hưởng các dòng khác
        with transaction.atomic():
            if book is not None:
                changed = _update_book_content(book, data)
            else:
                _create_book(data, _cover_for_new_book(data, line, covers_dir, result))
    except DatabaseError as exc:
        result.errors.append(f"Dòng {line}: lỗi khi lưu ({exc.__class__.__name__})")
        return

    if book is None:
        result.created += 1
    elif changed:
        result.updated += 1
        result.updated_ids.append(book.id)
    else:
        result.skipped += 1


def _cover_for_new_book(data, line, covers_dir, result):
    """Ảnh bìa chỉ chép khi tạo sách mới; sách đã có giữ ảnh bìa hiện tại."""
    if not data.cover_image:
        return None
    cover_path = _copy_cover(data.cover_image, covers_dir)
    if cover_path is None:
        result.warnings.append(
            f"Dòng {line}: không tìm thấy ảnh bìa '{data.cover_image}', dùng ảnh mặc định"
        )
    return cover_path


# ===== Truy vấn sách cho API danh mục (03-api.md mục 3) =====

DEFAULT_BOOK_ORDERING = "-created_at"
# Sắp xếp theo tên đã bỏ dấu: thứ tự byte mặc định đặt "Tuổi" trước "Tâm"
BY_NAME = (Lower(Unaccent("name")), "id")
BOOK_ORDERINGS = ("-created_at", "price", "-price", "-sold_count", "-avg_rating")


def authors_prefetch(prefix: str = "") -> Prefetch:
    """Prefetch tác giả của sách (theo `position`) cho BookListSerializer.

    prefix dùng khi đi từ bảng khác tới sách, ví dụ "book__" cho giỏ hàng, yêu thích.
    """
    return Prefetch(
        f"{prefix}bookauthor_set",
        queryset=BookAuthor.objects.select_related("author").order_by("position"),
    )


def book_list_queryset():
    """Sách đang hiển thị, kèm tác giả (theo `position`) để tránh truy vấn N+1."""
    return Book.objects.filter(is_active=True).prefetch_related(authors_prefetch())


def categories_prefetch() -> Prefetch:
    """Prefetch thể loại của sách (theo tên) cho chi tiết sách."""
    return Prefetch(
        "bookcategory_set",
        queryset=BookCategory.objects.select_related("category").order_by("category__name"),
    )


def book_detail_queryset():
    return book_list_queryset().select_related("publisher").prefetch_related(categories_prefetch())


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


# ===== Quản trị sách (03-api.md mục 10.1) =====
#
# "Nội dung" sách là các phần ghép vào văn bản TF-IDF (04-goi-y.md mục 3.1): tên, mô tả,
# tác giả, thể loại, nhà xuất bản; ẩn/hiện cũng tính vì chỉ sách đang hiển thị vào mô hình.
# Thay đổi nội dung thì báo on_book_content_changed (sau khi commit) và cập nhật updated_at;
# giá, tồn kho, năm xuất bản, số trang, ảnh bìa không phải nội dung.

BOOK_FIELDS = (
    "title",
    "description",
    "price",
    "stock",
    "publisher_id",
    "publish_year",
    "pages",
    "is_active",
)
BOOK_CONTENT_FIELDS = frozenset({"title", "description", "publisher_id", "is_active"})
SLUG_ATTEMPTS = 3


def _related_changed_error() -> ApiError:
    return ApiError(
        "VALIDATION_ERROR",
        details={
            "non_field_errors": [
                "Tác giả, thể loại hoặc nhà xuất bản vừa bị xóa. Vui lòng tải lại và thử lại."
            ]
        },
    )


def _check_constraints_immediately() -> None:
    """Kiểm tra khóa ngoại ngay ở từng câu lệnh thay vì lúc commit (Django mặc định DEFERRED).

    Thêm sách và xóa tác giả/thể loại/NXB chạy đồng thời: bên ghi sau chờ khóa của bên kia
    rồi vấp IntegrityError ngay trong savepoint, nên trả được lỗi nghiệp vụ thay vì 500.
    """
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


def admin_book_queryset():
    """Mọi sách (kể cả bị ẩn) kèm NXB, tác giả, thể loại để tránh truy vấn N+1."""
    return Book.objects.select_related("publisher").prefetch_related(
        authors_prefetch(), categories_prefetch()
    )


def filter_admin_books(params: dict):
    qs = admin_book_queryset()
    if params.get("is_active") is not None:
        qs = qs.filter(is_active=params["is_active"])
    if params.get("low_stock"):
        qs = qs.filter(stock__lte=settings.LOW_STOCK_THRESHOLD)
    if params.get("search"):
        keyword = params["search"]
        qs = qs.filter(
            Q(title__unaccent__icontains=keyword)
            | Exists(
                BookAuthor.objects.filter(
                    book=OuterRef("pk"), author__name__unaccent__icontains=keyword
                )
            )
        )
    return qs.order_by("-created_at", "-id")


def get_admin_book(book_id: int) -> Book:
    book = admin_book_queryset().filter(pk=book_id).first()
    if book is None:
        raise NotFound("Không tìm thấy sách.")
    return book


def set_book_authors(book: Book, author_ids: list[int]) -> bool:
    """Ghi tác giả theo đúng thứ tự `author_ids` (position = 0, 1, 2...). Trả True nếu đổi.

    Đổi thứ tự thì xóa hết rồi chèn lại, để không vướng UNIQUE (book, position) khi hoán đổi.
    Gọi trong transaction của nơi dùng.
    """
    current = list(
        BookAuthor.objects.filter(book=book)
        .order_by("position")
        .values_list("author_id", flat=True)
    )
    if current == list(author_ids):
        return False
    BookAuthor.objects.filter(book=book).delete()
    BookAuthor.objects.bulk_create(
        BookAuthor(book=book, author_id=pk, position=index) for index, pk in enumerate(author_ids)
    )
    return True


def _set_book_categories(book: Book, category_ids: list[int]) -> bool:
    """Thể loại không có thứ tự: chỉ thêm, bớt phần chênh lệch. Trả True nếu đổi."""
    current = set(BookCategory.objects.filter(book=book).values_list("category_id", flat=True))
    wanted = set(category_ids)
    if current == wanted:
        return False
    BookCategory.objects.filter(book=book, category_id__in=current - wanted).delete()
    BookCategory.objects.bulk_create(
        BookCategory(book=book, category_id=pk) for pk in sorted(wanted - current)
    )
    return True


@transaction.atomic
def create_book(data: dict) -> Book:
    """Thêm sách (UC18). Slug tạo một lần từ tên sách, sau này đổi tên vẫn giữ nguyên."""
    _check_constraints_immediately()
    fields = {name: data[name] for name in BOOK_FIELDS if name in data}
    slug_max = Book._meta.get_field("slug").max_length

    for _ in range(SLUG_ATTEMPTS):
        slug = make_slug(data["title"], Book, slug_max)
        try:
            with transaction.atomic():
                book = Book.objects.create(slug=slug, **fields)
                set_book_authors(book, data["author_ids"])
                _set_book_categories(book, data["category_ids"])
            break
        except IntegrityError as exc:
            # Trùng slug do thêm sách cùng tên đồng thời thì tạo slug khác; lỗi khác là
            # tác giả/thể loại/NXB vừa bị xóa
            if not Book.objects.filter(slug=slug).exists():
                raise _related_changed_error() from exc
    else:
        raise ApiError(
            "VALIDATION_ERROR", details={"title": ["Không tạo được đường dẫn cho sách."]}
        )

    notify_books_content_changed_on_commit([book.id])
    return book


@transaction.atomic
def update_book(book_id: int, data: dict) -> Book:
    """Sửa sách, ẩn hoặc hiện (UC18, BR12). Chỉ ghi các trường gửi lên và thực sự đổi.

    Khóa dòng sách: đặt hàng, hủy đơn đang trừ/hoàn tồn kho thì chờ nhau, nên tồn kho
    quản trị viên gửi lên (giá trị tuyệt đối) không bị ghi đè bởi dữ liệu cũ, và không gửi
    `stock` thì không ghi cột này.
    """
    _check_constraints_immediately()
    book = Book.objects.select_for_update().filter(pk=book_id).first()
    if book is None:
        raise NotFound("Không tìm thấy sách.")

    changed = [name for name in BOOK_FIELDS if name in data and getattr(book, name) != data[name]]
    for name in changed:
        setattr(book, name, data[name])
    content_changed = bool(BOOK_CONTENT_FIELDS.intersection(changed))

    try:
        with transaction.atomic():
            if "author_ids" in data and set_book_authors(book, data["author_ids"]):
                content_changed = True
            if "category_ids" in data and _set_book_categories(book, data["category_ids"]):
                content_changed = True
            # updated_at chỉ đổi khi nội dung đổi (cột báo nội dung sách thay đổi cho TF-IDF)
            update_fields = [*changed, *(["updated_at"] if content_changed else [])]
            if update_fields:
                book.save(update_fields=update_fields)
    except IntegrityError as exc:
        raise _related_changed_error() from exc

    if content_changed:
        notify_books_content_changed_on_commit([book.id])
    return book


# ===== Ảnh bìa =====

COVER_MAX_BYTES = 2 * 1024 * 1024
# Định dạng thật của ảnh (Pillow đọc từ nội dung file) → đuôi file khi lưu
COVER_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
# Chặn ảnh nén nhỏ nhưng giải nén ra rất lớn (decompression bomb)
COVER_MAX_PIXELS = 25_000_000


def _invalid_cover(message: str) -> ApiError:
    return ApiError("INVALID_FILE", message=message, details={"file": [message]})


def validate_cover_image(file) -> str:
    """Kiểm tra ảnh bìa theo nội dung thật, không tin đuôi tên file hay Content-Type.

    Trả về đuôi file theo định dạng thật (jpg, png, webp).
    """
    if file.size > COVER_MAX_BYTES:
        raise _invalid_cover("Ảnh bìa tối đa 2 MB.")
    try:
        file.seek(0)
        with Image.open(file) as image:
            image_format = image.format
            width, height = image.size
            if image_format not in COVER_FORMATS:
                raise _invalid_cover("Ảnh bìa phải có định dạng JPG, PNG hoặc WebP.")
            if width * height > COVER_MAX_PIXELS:
                raise _invalid_cover("Kích thước ảnh bìa quá lớn.")
            image.verify()
        # verify() không giải mã dữ liệu ảnh: mở lại và đọc hết để phát hiện file hỏng
        file.seek(0)
        with Image.open(file) as image:
            image.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise _invalid_cover("Tệp không phải ảnh hợp lệ.") from None
    finally:
        file.seek(0)
    return COVER_FORMATS[image_format]


def _delete_cover_if_unused(name: str | None) -> None:
    """Xóa file ảnh cũ trong covers/ nếu không còn sách nào dùng (ảnh nhập từ CSV có thể trùng)."""
    if not name or not name.startswith(f"{COVERS_SUBDIR}/"):
        return
    if Book.objects.filter(cover_image=name).exists():
        return
    default_storage.delete(name)


def set_book_cover(book_id: int, file) -> Book:
    """Tải ảnh bìa (UC18): lưu với tên không trùng, sau khi commit thì xóa ảnh cũ."""
    if not Book.objects.filter(pk=book_id).exists():
        raise NotFound("Không tìm thấy sách.")
    extension = validate_cover_image(file)
    name = default_storage.save(f"{COVERS_SUBDIR}/{book_id}-{uuid.uuid4().hex}.{extension}", file)

    try:
        with transaction.atomic():
            book = Book.objects.select_for_update().filter(pk=book_id).first()
            if book is None:
                raise NotFound("Không tìm thấy sách.")
            old_name = book.cover_image.name if book.cover_image else None
            # update() không chạm updated_at: ảnh bìa không phải nội dung cho TF-IDF
            Book.objects.filter(pk=book_id).update(cover_image=name)
            transaction.on_commit(lambda: _delete_cover_if_unused(old_name))
    except BaseException:
        # Không ghi được vào DB thì bỏ file vừa lưu
        default_storage.delete(name)
        raise
    return get_admin_book(book_id)


# ===== Nhập ảnh bìa hàng loạt (lệnh import_covers) =====

COVER_SOURCE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class CoverImportResult:
    assigned: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def list_cover_files(covers_dir) -> list[Path]:
    """File ảnh (theo đuôi) trong thư mục, sắp theo tên; thư mục không có thì trả []."""
    covers_dir = Path(covers_dir)
    if not covers_dir.is_dir():
        return []
    return sorted(
        path
        for path in covers_dir.iterdir()
        if path.is_file() and path.suffix.lower() in COVER_SOURCE_EXTENSIONS
    )


def import_covers_from_dir(covers_dir, *, force: bool = False, dry_run: bool = False):
    """Gán ảnh bìa theo tên file = slug sách (kể cả sách đang ẩn).

    Chỉ gán cho sách chưa có ảnh, trừ khi `force`. Lưu qua `set_book_cover` nên cùng kiểm tra
    định dạng, dung lượng và cách đặt tên như API quản trị. Chỉ đọc thư mục nguồn (data/ chỉ đọc
    ở môi trường chạy thật), ảnh được ghi vào MEDIA_ROOT. `dry_run` vẫn kiểm tra ảnh, không ghi gì.
    """
    covers_dir = Path(covers_dir)
    if not covers_dir.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục ảnh bìa: {covers_dir}")

    result = CoverImportResult()
    by_slug: dict[str, list[Path]] = {}
    for path in list_cover_files(covers_dir):
        by_slug.setdefault(path.stem, []).append(path)

    books = Book.objects.in_bulk(list(by_slug), field_name="slug")
    for slug, paths in by_slug.items():
        if len(paths) > 1:
            names = ", ".join(p.name for p in paths)
            result.errors.append(f"{names}: nhiều file cùng slug '{slug}', bỏ qua")
            continue
        path = paths[0]
        book = books.get(slug)
        if book is None:
            result.not_found.append(path.name)
            continue
        if book.cover_image and not force:
            result.skipped.append(path.name)
            continue
        try:
            with path.open("rb") as handle:
                file = File(handle, name=path.name)
                if dry_run:
                    validate_cover_image(file)
                else:
                    set_book_cover(book.id, file)
        except ApiError as exc:
            result.errors.append(f"{path.name}: {exc.message}")
            continue
        except OSError as exc:
            result.errors.append(f"{path.name}: không đọc được file ({exc.strerror or exc})")
            continue
        result.assigned.append(path.name)
    return result


# ===== Quản trị thể loại, tác giả, nhà xuất bản (UC19–UC21) =====

TAXONOMY_NOT_FOUND = {
    Category: "Không tìm thấy thể loại.",
    Author: "Không tìm thấy tác giả.",
    Publisher: "Không tìm thấy nhà xuất bản.",
}
# Tên thể loại, NXB là UNIQUE; tên tác giả được trùng (02-database.md mục 3.2)
UNIQUE_NAME_MODELS = (Category, Publisher)


def taxonomy_queryset(model, search: str = ""):
    """Danh sách kèm số sách liên kết (kể cả sách bị ẩn), sắp theo tên bỏ dấu."""
    qs = model.objects.annotate(book_count=Count("books")).order_by(*BY_NAME)
    search = " ".join(search.split())
    if search:
        qs = qs.filter(name__unaccent__icontains=search)
    return qs


def get_taxonomy(model, pk: int):
    obj = taxonomy_queryset(model).filter(pk=pk).first()
    if obj is None:
        raise NotFound(TAXONOMY_NOT_FOUND[model])
    return obj


def _duplicate_name_error() -> ApiError:
    return ApiError("VALIDATION_ERROR", details={"name": ["Tên này đã tồn tại."]})


def _check_unique_name(model, name: str, exclude_pk: int | None = None) -> None:
    if model not in UNIQUE_NAME_MODELS:
        return
    qs = model.objects.filter(name__iexact=name)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise _duplicate_name_error()


@transaction.atomic
def create_taxonomy(model, data: dict):
    """Thêm thể loại (kèm slug tạo từ tên), tác giả hoặc NXB."""
    _check_unique_name(model, data["name"])
    for _ in range(SLUG_ATTEMPTS):
        extra = {}
        if model is Category:
            slug_max = Category._meta.get_field("slug").max_length
            extra["slug"] = make_slug(data["name"], Category, slug_max)
        try:
            with transaction.atomic():
                obj = model.objects.create(**data, **extra)
            break
        except IntegrityError as exc:
            # Trùng tên do thêm đồng thời → lỗi tên; trùng slug → thử slug khác
            if model in UNIQUE_NAME_MODELS and model.objects.filter(name=data["name"]).exists():
                raise _duplicate_name_error() from exc
            if model is not Category:
                raise
    else:
        raise _duplicate_name_error()
    return get_taxonomy(model, obj.pk)


@transaction.atomic
def update_taxonomy(model, pk: int, data: dict):
    """Sửa; slug thể loại giữ nguyên khi đổi tên. Đổi tên thì báo nội dung các sách đổi."""
    obj = model.objects.select_for_update().filter(pk=pk).first()
    if obj is None:
        raise NotFound(TAXONOMY_NOT_FOUND[model])
    if "name" in data:
        _check_unique_name(model, data["name"], exclude_pk=pk)

    changed = [name for name, value in data.items() if getattr(obj, name) != value]
    if changed:
        for name in changed:
            setattr(obj, name, data[name])
        try:
            with transaction.atomic():
                obj.save(update_fields=changed)
        except IntegrityError as exc:
            raise _duplicate_name_error() from exc

    if "name" in changed:
        # Tên được ghép vào văn bản TF-IDF của các sách đang hiển thị (sách bị ẩn không vào
        # mô hình; khi hiện lại đã được báo)
        notify_books_content_changed_on_commit(
            obj.books.filter(is_active=True).values_list("id", flat=True)
        )
    return get_taxonomy(model, pk)


@transaction.atomic
def delete_taxonomy(model, pk: int) -> None:
    """Chỉ xóa khi không còn sách liên kết, kể cả sách bị ẩn (02-database.md mục 6)."""
    obj = model.objects.select_for_update().filter(pk=pk).first()
    if obj is None:
        raise NotFound(TAXONOMY_NOT_FOUND[model])

    book_count = obj.books.count()
    if book_count:
        raise ApiError("IN_USE", details={"book_count": book_count})

    _check_constraints_immediately()
    try:
        with transaction.atomic():
            obj.delete()
    except (ProtectedError, IntegrityError) as exc:
        # Sách vừa được gắn vào đồng thời
        raise ApiError("IN_USE", details={"book_count": obj.books.count()}) from exc


# ===== Tính lại trường tính sẵn (B13) =====


@transaction.atomic
def recalculate_all_book_stats() -> int:
    """Tính lại `sold_count`, `avg_rating`, `rating_count` của **mọi** sách từ dữ liệu trong DB.

    Dùng sau khi tạo hoặc xóa dữ liệu mô phỏng (02-database.md mục 3.2, 04-goi-y.md mục 10):
    - `sold_count` = tổng `quantity` của các dòng đơn thuộc đơn `completed`.
    - `avg_rating`, `rating_count` chỉ tính đánh giá `is_visible = TRUE`; làm tròn như
      `reviews/services.py::recalculate_book_rating`.
    Khóa mọi sách theo id tăng dần (cùng thứ tự khóa với đặt hàng, đánh giá) để không ghi đè
    kết quả của thao tác đang chạy song song. Ghi bằng bulk_update chỉ ba trường, không chạm
    `updated_at` (cột báo nội dung sách thay đổi cho TF-IDF). Trả về số sách đã cập nhật.
    """
    books = list(
        Book.objects.select_for_update()
        .order_by("id")
        .only("id", "sold_count", "avg_rating", "rating_count")
    )
    sold = dict(
        OrderItem.objects.filter(order__status=Order.Status.COMPLETED)
        .values("book_id")
        .annotate(total=Sum("quantity"))
        .values_list("book_id", "total")
    )
    ratings = {
        row["book_id"]: (row["total"], row["count"])
        for row in Review.objects.filter(is_visible=True)
        .values("book_id")
        .annotate(total=Sum("rating"), count=Count("id"))
    }
    for book in books:
        book.sold_count = sold.get(book.id, 0)
        total, count = ratings.get(book.id, (0, 0))
        book.rating_count = count
        book.avg_rating = (
            (Decimal(total) / count).quantize(RATING_PRECISION, rounding=ROUND_HALF_UP)
            if count
            else Decimal("0.0")
        )
    Book.objects.bulk_update(books, ["sold_count", "avg_rating", "rating_count"], batch_size=500)
    return len(books)
