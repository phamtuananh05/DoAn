"""Dịch vụ gợi ý dùng chung cho các app khác (04-goi-y.md mục 9)."""

from django.core.cache import cache
from django.db import transaction

# Khóa bộ nhớ đệm danh sách "Dành cho bạn" của một khách hàng
USER_HOME_CACHE_KEY = "rec:user:{user_id}:home"


def user_home_cache_key(user_id: int) -> str:
    return USER_HOME_CACHE_KEY.format(user_id=user_id)


def invalidate_user_recommendations(user_id: int) -> None:
    """Xóa bộ nhớ đệm gợi ý của khách hàng khi có hành vi mới.

    Gọi khi: mua, hủy đơn, đánh giá, yêu thích, đổi thể loại quan tâm.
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
    B09: hàm để rỗng. B19 nối vào tác vụ Celery tính lại TF-IDF (gộp thay đổi trong 5 phút).
    """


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
