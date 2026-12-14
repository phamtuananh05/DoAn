"""Ghi nhận hành vi của khách hàng ở phía server (03-api.md mục 1.6, 04-goi-y.md mục 2.1)."""

from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from interactions.models import UserInteraction
from recommendations.services import invalidate_user_recommendations_on_commit


def _view_dedup_seconds() -> int:
    return settings.RECOMMENDER["VIEW_DEDUP_MINUTES"] * 60


def view_dedup_cache_key(user_id: int, book_id: int) -> str:
    return f"view-dedup:{user_id}:{book_id}"


def _should_record_view(user, book) -> bool:
    """Chống đếm trùng lượt xem trong VIEW_DEDUP_MINUTES phút.

    Bước 1: cache.add là thao tác nguyên tử (Redis SET NX), chặn hai request gần như
    đồng thời (ví dụ React StrictMode gọi API hai lần). Bước 2: vẫn kiểm tra DB, phòng
    trường hợp dữ liệu Redis bị xóa trong khi DB đã có lượt xem gần đây.
    """
    seconds = _view_dedup_seconds()
    if not cache.add(view_dedup_cache_key(user.pk, book.pk), 1, timeout=seconds):
        return False
    since = timezone.now() - timedelta(seconds=seconds)
    return not UserInteraction.objects.filter(
        user=user, book=book, type=UserInteraction.Type.VIEW, created_at__gte=since
    ).exists()


def record_interaction(user, book, interaction_type: str, value: int | None = None):
    """Ghi một hành vi; trả về dòng đã tạo hoặc None nếu không ghi.

    - Chỉ ghi cho khách hàng đã đăng nhập (role = customer); không ghi cho quản trị viên.
    - Riêng `view`: không ghi lặp trong VIEW_DEDUP_MINUTES phút. Các loại khác không áp dụng.
    - Lượt xem **đầu tiên** của cặp (người dùng, sách) xóa bộ nhớ đệm "Dành cho bạn" (04-goi-y.md
      mục 9.2): sách mới vào hồ sơ CB và bị loại khỏi gợi ý. Xem lại thì không xóa, để không
      tính lại danh sách sau mỗi lượt xem.
    """
    if user is None or not user.is_authenticated or user.role != user.Role.CUSTOMER:
        return None
    first_view = False
    if interaction_type == UserInteraction.Type.VIEW:
        if not _should_record_view(user, book):
            return None
        first_view = not UserInteraction.objects.filter(
            user=user, book=book, type=UserInteraction.Type.VIEW
        ).exists()
    interaction = UserInteraction.objects.create(
        user=user, book=book, type=interaction_type, value=value
    )
    if first_view:
        # Sau khi ghi dòng (và sau commit nếu đang trong transaction)
        invalidate_user_recommendations_on_commit(user.pk)
    return interaction


def record_rating(user, book, value: int):
    """Ghi hoặc cập nhật dòng `rating` duy nhất của cặp (người dùng, sách).

    Tạo đánh giá thì thêm dòng; sửa đánh giá thì cập nhật `value` và `created_at` của dòng
    đã có (03-api.md mục 1.6). Không ghi cho quản trị viên. Gọi trong transaction đã khóa
    dòng `users` của người dùng, nên không có hai lần ghi đồng thời cho cùng một cặp.
    """
    if user is None or not user.is_authenticated or user.role != user.Role.CUSTOMER:
        return None
    interaction, _ = UserInteraction.objects.update_or_create(
        user=user,
        book=book,
        type=UserInteraction.Type.RATING,
        defaults={"value": value, "created_at": timezone.now()},
    )
    return interaction
