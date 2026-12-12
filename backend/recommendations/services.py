"""Dịch vụ gợi ý dùng chung cho các app khác (04-goi-y.md mục 9)."""

from django.core.cache import cache

# Khóa bộ nhớ đệm danh sách "Dành cho bạn" của một khách hàng
USER_HOME_CACHE_KEY = "rec:user:{user_id}:home"


def user_home_cache_key(user_id: int) -> str:
    return USER_HOME_CACHE_KEY.format(user_id=user_id)


def invalidate_user_recommendations(user_id: int) -> None:
    """Xóa bộ nhớ đệm gợi ý của khách hàng khi có hành vi mới.

    Gọi khi: mua, hủy đơn, đánh giá, yêu thích, đổi thể loại quan tâm.
    """
    cache.delete(user_home_cache_key(user_id))
