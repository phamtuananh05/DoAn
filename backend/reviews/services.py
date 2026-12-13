"""Nghiệp vụ đánh giá sách (03-api.md mục 8; BR11).

Thứ tự khóa theo thứ tự chung của hệ thống `users` → `orders` → `books` (theo id tăng dần);
đánh giá không khóa `orders` (đơn `completed` là trạng thái cuối, chỉ cần đọc).
- Khóa dòng `users`: hai lần gửi đánh giá của cùng một người chạy tuần tự, lần sau thấy
  đánh giá đã có (ALREADY_REVIEWED); dòng `rating` cũng không bị ghi đồng thời.
- Khóa dòng `books`: các thao tác làm đổi điểm của cùng một sách chạy tuần tự. Điểm luôn
  được tính lại từ DB khi đang giữ khóa, nên không mất đánh giá của người khác.
"""

from decimal import ROUND_HALF_UP, Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from rest_framework.exceptions import NotFound

from accounts.services import lock_user
from catalog.models import Book
from config.exceptions import ApiError
from interactions.services import record_rating
from orders.models import Order, OrderItem
from recommendations.services import invalidate_user_recommendations_on_commit
from reviews.models import Review

RATING_PRECISION = Decimal("0.1")


def _lock_active_book(book_id: int) -> Book:
    """Khóa dòng sách; sách bị ẩn coi như không tồn tại ở phía khách hàng (404)."""
    book = Book.objects.select_for_update().filter(pk=book_id).first()
    if book is None or not book.is_active:
        raise NotFound("Không tìm thấy sách.")
    return book


@transaction.atomic
def recalculate_book_rating(book_id: int) -> tuple[Decimal, int]:
    """Tính lại `avg_rating`, `rating_count` của sách từ các đánh giá đang hiển thị.

    Dùng chung cho tạo, sửa đánh giá (B08) và quản trị viên ẩn, hiện đánh giá (B09).
    Gọi **sau khi** đã ghi đánh giá, trong cùng transaction:
    - Hàm khóa dòng sách tới hết transaction (đã khóa từ trước thì không chờ thêm).
    - Ở mức READ COMMITTED, câu tính tổng chạy sau khi có khóa nên thấy mọi đánh giá đã
      commit của transaction khác; transaction commit sau cùng ghi kết quả đầy đủ.
    - Ghi bằng update() để không chạm `books.updated_at` (cột báo nội dung sách thay đổi
      cho TF-IDF).
    """
    list(Book.objects.select_for_update().filter(pk=book_id).values_list("id", flat=True))
    totals = Review.objects.filter(book_id=book_id, is_visible=True).aggregate(
        total=Sum("rating"), count=Count("id")
    )
    count = totals["count"]
    # Chia bằng Decimal để làm tròn chính xác (4.25 → 4.3), không qua số thực
    avg = (
        (Decimal(totals["total"]) / count).quantize(RATING_PRECISION, rounding=ROUND_HALF_UP)
        if count
        else Decimal("0.0")
    )
    Book.objects.filter(pk=book_id).update(avg_rating=avg, rating_count=count)
    return avg, count


def _has_completed_order(user, book_id: int) -> bool:
    return OrderItem.objects.filter(
        order__user=user, order__status=Order.Status.COMPLETED, book_id=book_id
    ).exists()


@transaction.atomic
def create_review(user, book_id: int, *, rating: int, comment: str) -> Review:
    """Tạo đánh giá (UC15, BR11): ghi `rating`, tính lại điểm sách, xóa bộ nhớ đệm gợi ý.

    - Chưa có đơn `completed` của chính mình chứa sách → NOT_PURCHASED.
    - Đã đánh giá (kể cả đánh giá đang bị ẩn) → ALREADY_REVIEWED.
    """
    lock_user(user.pk)
    book = _lock_active_book(book_id)

    if not _has_completed_order(user, book.id):
        raise ApiError("NOT_PURCHASED")
    if Review.objects.filter(user=user, book=book).exists():
        raise ApiError("ALREADY_REVIEWED")

    try:
        # Savepoint riêng: nếu vẫn vấp UNIQUE (user, book) thì báo lỗi nghiệp vụ, không 500
        with transaction.atomic():
            review = Review.objects.create(user=user, book=book, rating=rating, comment=comment)
    except IntegrityError as exc:
        raise ApiError("ALREADY_REVIEWED") from exc

    record_rating(user, book, rating)
    recalculate_book_rating(book.id)
    invalidate_user_recommendations_on_commit(user.pk)
    return review


def filter_admin_reviews(params: dict):
    """Mọi đánh giá (cả của sách bị ẩn), mới nhất trước. Lọc ẩn/hiện, theo sách."""
    reviews = Review.objects.select_related("user", "book")
    if "is_visible" in params:
        reviews = reviews.filter(is_visible=params["is_visible"])
    if params.get("book"):
        reviews = reviews.filter(book_id=params["book"])
    return reviews.order_by("-created_at", "-id")


@transaction.atomic
def set_review_visibility(review_id: int, is_visible: bool) -> Review:
    """Quản trị viên ẩn, hiện đánh giá (UC24), rồi tính lại điểm sách.

    - Khóa dòng `books` trước khi ghi đánh giá, cùng thứ tự với update_review (khách giữ
      khóa sách rồi mới ghi đánh giá); làm ngược lại có thể deadlock.
    - Không khóa `users`; không xóa bộ nhớ đệm gợi ý (dòng `rating` vẫn giữ).
    - Áp dụng cả với đánh giá của sách bị ẩn.
    """
    book_id = Review.objects.filter(pk=review_id).values_list("book_id", flat=True).first()
    if book_id is None:
        raise NotFound("Không tìm thấy đánh giá.")
    list(Book.objects.select_for_update().filter(pk=book_id).values_list("id", flat=True))

    review = Review.objects.select_related("user", "book").get(pk=review_id)
    if review.is_visible != is_visible:
        review.is_visible = is_visible
        review.save(update_fields=["is_visible", "updated_at"])
    recalculate_book_rating(book_id)
    return review


@transaction.atomic
def update_review(user, review_id: int, changes: dict) -> Review:
    """Sửa đánh giá của chính mình (UC15).

    - Đánh giá của người khác, không tồn tại, hoặc của sách bị ẩn → 404.
    - Chỉ ghi `rating`, `comment`: không bao giờ ghi `is_visible`, nên đánh giá đang bị
      quản trị viên ẩn vẫn bị ẩn sau khi sửa.
    - Cập nhật dòng `rating` đã có (không thêm dòng), tính lại điểm sách, xóa bộ nhớ đệm.
    """
    book_id = (
        Review.objects.filter(pk=review_id, user=user).values_list("book_id", flat=True).first()
    )
    if book_id is None:
        raise NotFound("Không tìm thấy đánh giá.")

    lock_user(user.pk)
    book = _lock_active_book(book_id)
    # Đọc lại sau khi khóa: có giá trị mới nhất (kể cả is_visible quản trị viên vừa đổi)
    review = Review.objects.get(pk=review_id)

    fields = []
    for name in ("rating", "comment"):
        if name in changes:
            setattr(review, name, changes[name])
            fields.append(name)
    review.save(update_fields=[*fields, "updated_at"])

    record_rating(user, book, review.rating)
    recalculate_book_rating(book.id)
    invalidate_user_recommendations_on_commit(user.pk)
    return review
