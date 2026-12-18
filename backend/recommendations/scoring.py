"""Điểm quan tâm của cặp (người dùng, sách) theo 04-goi-y.md mục 2.

Dùng cho hồ sơ CB (B14) và ma trận điểm của SVD (B16).
"""

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.db.models import Count, Max, Q

from interactions.models import UserInteraction

T = UserInteraction.Type


@dataclass(frozen=True)
class InterestScore:
    user_id: int
    book_id: int
    # Điểm tổng hợp thang 1–5 (mục 2.2)
    score: int
    # Số sao hiện tại nếu đã đánh giá, None nếu chưa
    rating: int | None
    # Thời điểm tương tác mới nhất với sách
    last_at: datetime


def interest_scores(user_ids=None, before=None, since=None) -> list[InterestScore]:
    """Điểm tổng hợp của mọi cặp (người dùng, sách) có tương tác.

    - Đã đánh giá: điểm = số sao (phản hồi rõ ràng nhất).
    - Chưa đánh giá: giá trị lớn nhất trong các hành vi; `view` được 2 điểm khi có từ
      `VIEW_REPEAT_THRESHOLD` dòng xem trở lên (đếm trên toàn bộ thời gian), còn lại 1 điểm.
    `user_ids` None thì tính cho mọi người dùng. `before`/`since` (datetime) chỉ dùng các dòng
    có `created_at < before` / `created_at >= since`: đánh giá thuật toán (B21) tính điểm riêng
    trên tập huấn luyện và tập kiểm tra, số lượt xem cũng chỉ đếm trong khoảng đó.
    Sắp xếp theo (user_id, book_id) cho tất định.
    """
    rec = settings.RECOMMENDER
    points = rec["INTERACTION_SCORES"]

    qs = UserInteraction.objects.all()
    if user_ids is not None:
        qs = qs.filter(user_id__in=list(user_ids))
    if before is not None:
        qs = qs.filter(created_at__lt=before)
    if since is not None:
        qs = qs.filter(created_at__gte=since)
    rows = (
        qs.values("user_id", "book_id")
        .annotate(
            views=Count("id", filter=Q(type=T.VIEW)),
            wishlists=Count("id", filter=Q(type=T.WISHLIST)),
            carts=Count("id", filter=Q(type=T.CART)),
            purchases=Count("id", filter=Q(type=T.PURCHASE)),
            rating=Max("value", filter=Q(type=T.RATING)),
            last_at=Max("created_at"),
        )
        .order_by("user_id", "book_id")
    )

    result = []
    for row in rows:
        if row["rating"] is not None:
            score = row["rating"]
        else:
            candidates = [0]
            if row["views"]:
                repeat = row["views"] >= rec["VIEW_REPEAT_THRESHOLD"]
                candidates.append(points["view_repeat"] if repeat else points["view"])
            if row["wishlists"]:
                candidates.append(points["wishlist"])
            if row["carts"]:
                candidates.append(points["cart"])
            if row["purchases"]:
                candidates.append(points["purchase"])
            score = max(candidates)
        if score <= 0:
            continue
        result.append(
            InterestScore(row["user_id"], row["book_id"], score, row["rating"], row["last_at"])
        )
    return result


def min_max(values) -> list[float]:
    """Chuẩn hóa Min-Max về [0, 1] (quy ước chung 04-goi-y.md mục 5.1).

    Mọi giá trị bằng nhau (max = min) thì gán 1,0 cho tất cả.
    """
    values = [float(v) for v in values]
    if not values:
        return []
    low, high = min(values), max(values)
    if high == low:
        return [1.0] * len(values)
    return [(v - low) / (high - low) for v in values]
