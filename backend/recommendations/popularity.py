"""Popularity và Preference (04-goi-y.md mục 6).

- Popularity: sách bán chạy (`sold_count`), đánh giá cao (Bayesian average) và điểm kết hợp.
  Xếp hạng toàn cục (chưa lọc theo người dùng), lưu bộ nhớ đệm `rec:popular:*` 10 phút.
- Preference: sách thuộc thể loại quan tâm, xếp theo điểm kết hợp chuẩn hóa trên chính tập đó.

Số liệu tính trên **toàn bộ thời gian** (`books.sold_count`, `avg_rating`, `rating_count`).
Mọi xếp hạng có khóa phụ `id` tăng dần để kết quả tất định khi bằng điểm.
"""

import math

from django.conf import settings
from django.core.cache import cache

from catalog.models import Book
from recommendations.filters import purchased_book_ids
from recommendations.scoring import min_max
from recommendations.services import popular_cache_key

BESTSELLER = "bestseller"
TOP_RATED = "top_rated"
COMBINED = "combined"
POPULAR_TYPES = (BESTSELLER, TOP_RATED)

# (id, sold_count, avg_rating, rating_count)
_FIELDS = ("id", "sold_count", "avg_rating", "rating_count")


def bayesian_score(avg_rating: float, rating_count: int, mean: float, c: float) -> float:
    """Bayesian average (mục 6.2): kéo điểm của sách ít đánh giá về trung bình toàn hệ thống."""
    return (c * mean + rating_count * avg_rating) / (c + rating_count)


def global_mean_rating() -> float:
    """m = trung bình mọi đánh giá đang hiển thị của sách đang bán; chưa có đánh giá nào thì 0."""
    total = count = 0.0
    for avg, n in Book.objects.filter(is_active=True, rating_count__gt=0).values_list(
        "avg_rating", "rating_count"
    ):
        total += float(avg) * n
        count += n
    return total / count if count else 0.0


def _bayes_of(rows, mean: float) -> dict[int, float]:
    c = settings.RECOMMENDER["BAYESIAN_C"]
    return {r[0]: bayesian_score(float(r[2]), r[3], mean, c) for r in rows}


def popularity_scores(rows, mean: float | None = None) -> dict[int, float]:
    """Điểm kết hợp (mục 6.3) cho tập sách `rows`; chuẩn hóa Min-Max trên chính tập này.

    điểm = w_sold × minmax(log1p(sold_count)) + w_rating × minmax(Bayesian).
    log1p vì `sold_count` lệch mạnh (vài sách bán vượt trội): Min-Max trực tiếp dồn hầu hết
    sách về gần 0, khi đó điểm kết hợp gần như chỉ còn theo đánh giá.
    """
    rows = list(rows)
    if not rows:
        return {}
    if mean is None:
        mean = global_mean_rating()
    weights = settings.RECOMMENDER["POPULARITY_WEIGHTS"]
    ids = [r[0] for r in rows]
    sold_norm = min_max([math.log1p(r[1]) for r in rows])
    bayes = _bayes_of(rows, mean)
    bayes_norm = min_max([bayes[i] for i in ids])
    return {
        book_id: weights["sold"] * s + weights["rating"] * b
        for book_id, s, b in zip(ids, sold_norm, bayes_norm, strict=True)
    }


def _rank_by_score(rows, scores: dict[int, float]) -> list[int]:
    """Điểm giảm dần, cùng điểm thì `sold_count` giảm dần, rồi `id` tăng dần."""
    ordered = sorted(rows, key=lambda r: (-scores[r[0]], -r[1], r[0]))
    return [r[0] for r in ordered]


def _compute_ranking(kind: str) -> list[int]:
    books = Book.objects.filter(is_active=True)
    if kind == BESTSELLER:
        return list(books.order_by("-sold_count", "id").values_list("id", flat=True))
    if kind == TOP_RATED:
        rows = list(books.filter(rating_count__gt=0).values_list(*_FIELDS))
        bayes = _bayes_of(rows, global_mean_rating())
        rows.sort(key=lambda r: (-bayes[r[0]], -r[3], r[0]))
        return [r[0] for r in rows]
    if kind == COMBINED:
        # Chuẩn hóa trên sách đang bán còn hàng (tập có thể được gợi ý)
        rows = list(books.filter(stock__gt=0).values_list(*_FIELDS))
        return _rank_by_score(rows, popularity_scores(rows))
    raise ValueError(f"Loại xếp hạng không hợp lệ: {kind}")


def ranked_ids(kind: str) -> list[int]:
    """Toàn bộ thứ tự id sách đang bán theo `kind`, đọc từ bộ nhớ đệm nếu có.

    Chưa lọc tồn kho, sách đã mua, giới hạn tác giả: lọc khi đọc bằng `filter_recommendable`,
    nên thứ tự cũ (tối đa `POPULAR_CACHE_SECONDS`) không làm lọt sách vừa ẩn hay hết hàng.
    """
    key = popular_cache_key(kind)
    ids = cache.get(key)
    if ids is None:
        ids = _compute_ranking(kind)
        cache.set(key, ids, timeout=settings.RECOMMENDER["POPULAR_CACHE_SECONDS"])
    return ids


def preference_ids(category_ids, user=None) -> list[int]:
    """Sách thuộc các thể loại quan tâm, xếp theo điểm kết hợp (mục 6.3).

    Tập sách đang xét đã lọc BR15 (đang bán, còn hàng, chưa mua) trước khi chuẩn hóa, nên
    tính mỗi lần gọi, không lưu bộ nhớ đệm.
    """
    category_ids = list(category_ids)
    if not category_ids:
        return []
    rows = list(
        Book.objects.filter(is_active=True, stock__gt=0, categories__id__in=category_ids)
        .distinct()
        .values_list(*_FIELDS)
    )
    purchased = purchased_book_ids(user, [r[0] for r in rows])
    rows = [r for r in rows if r[0] not in purchased]
    return _rank_by_score(rows, popularity_scores(rows))
