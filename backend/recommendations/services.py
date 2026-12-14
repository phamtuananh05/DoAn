"""Dịch vụ gợi ý dùng chung cho các app khác (04-goi-y.md mục 9)."""

from django.core.cache import cache
from django.db import transaction

# Khóa bộ nhớ đệm danh sách "Dành cho bạn" của một khách hàng
USER_HOME_CACHE_KEY = "rec:user:{user_id}:home"


def user_home_cache_key(user_id: int) -> str:
    return USER_HOME_CACHE_KEY.format(user_id=user_id)


# Khóa bộ nhớ đệm danh sách "Sách tương tự" (CB) của một sách; xóa khi huấn luyện lại TF-IDF
SIMILAR_CB_CACHE_KEY = "rec:book:{book_id}:similar_cb"


def similar_cb_cache_key(book_id: int) -> str:
    return SIMILAR_CB_CACHE_KEY.format(book_id=book_id)


# Khóa bộ nhớ đệm xếp hạng Popularity toàn cục (bestseller, top_rated, combined); hết hạn
# sau POPULAR_CACHE_SECONDS, không xóa chủ động (mục 9.2)
POPULAR_CACHE_KEY = "rec:popular:{kind}"


def popular_cache_key(kind: str) -> str:
    return POPULAR_CACHE_KEY.format(kind=kind)


def invalidate_similar_cb_cache() -> None:
    """Xóa bộ nhớ đệm sách tương tự (CB) của mọi sách, kể cả sách bị ẩn (mục 9.2)."""
    from catalog.models import Book

    keys = [similar_cb_cache_key(book_id) for book_id in Book.objects.values_list("id", flat=True)]
    if keys:
        cache.delete_many(keys)


# Khóa bộ nhớ đệm "Người đọc sách này cũng thích" (CF sách – sách); xóa khi huấn luyện lại SVD
SIMILAR_CF_CACHE_KEY = "rec:book:{book_id}:similar_cf"


def similar_cf_cache_key(book_id: int) -> str:
    return SIMILAR_CF_CACHE_KEY.format(book_id=book_id)


def invalidate_similar_cf_cache() -> None:
    """Xóa bộ nhớ đệm sách tương tự (CF) của mọi sách, kể cả sách bị ẩn (mục 9.2)."""
    from catalog.models import Book

    keys = [similar_cf_cache_key(book_id) for book_id in Book.objects.values_list("id", flat=True)]
    if keys:
        cache.delete_many(keys)


def invalidate_user_recommendations(user_id: int) -> None:
    """Xóa bộ nhớ đệm gợi ý của khách hàng khi có hành vi mới.

    Gọi khi: đặt hàng, hủy đơn, đánh giá, yêu thích, sách mới vào giỏ, xem một sách lần đầu,
    đổi thể loại quan tâm (04-goi-y.md mục 9.2).
    """
    cache.delete(user_home_cache_key(user_id))


def invalidate_user_recommendations_on_commit(user_id: int) -> None:
    """Xóa bộ nhớ đệm gợi ý sau khi transaction hiện tại commit.

    Request khác không kịp dựng lại bộ nhớ đệm từ dữ liệu chưa commit; transaction lỗi
    (rollback) thì không xóa. Ngoài transaction thì xóa ngay.
    """
    transaction.on_commit(lambda: invalidate_user_recommendations(user_id))


def on_book_content_changed(book_id: int) -> None:
    """Báo nội dung sách thay đổi (thêm sách, sửa nội dung, ẩn hoặc hiện).

    "Nội dung" là các phần ghép vào văn bản TF-IDF (04-goi-y.md mục 3.1): tên sách, mô tả,
    tác giả, thể loại, nhà xuất bản; cùng việc ẩn/hiện (chỉ sách đang hiển thị vào mô hình).
    Lên lịch tính lại TF-IDF bằng tác vụ Celery, gộp các thay đổi trong `TFIDF_DEBOUNCE_SECONDS`
    (mục 9.1); không huấn luyện trong request.
    """
    # Nạp trễ: training nạp tasks (Celery), tránh vòng import với content_based
    from recommendations import training

    training.schedule_tfidf_retrain()


def notify_books_content_changed_on_commit(book_ids) -> None:
    """Gọi on_book_content_changed cho từng sách sau khi transaction hiện tại commit.

    Tác vụ nền (B19) đọc được dữ liệu đã commit; transaction lỗi (rollback) thì không báo.
    """
    ids = sorted(set(book_ids))
    if not ids:
        return

    def notify():
        for book_id in ids:
            on_book_content_changed(book_id)

    transaction.on_commit(notify)
