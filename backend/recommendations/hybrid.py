"""Hybrid Filtering: kết hợp điểm CB (TF-IDF) và CF (SVD) theo trọng số động (04-goi-y.md mục 5).

    score(u, i) = α × CB_norm(u, i) + (1 − α) × CF_norm(u, i)

- α theo số sách khác nhau người dùng đã tương tác (n), `HYBRID_ALPHA`/`HYBRID_THRESHOLDS`;
  người dùng không có trong mô hình SVD (hoặc chưa có mô hình) dùng α = 1 (chỉ CB).
- CB_norm, CF_norm chuẩn hóa Min-Max trên tập ứng viên của từng người (mục 5.1); ứng viên
  không có điểm ở một phương pháp nhận 0 cho phần đó.
- Bằng điểm thì id tăng dần (tất định).

Module chỉ xếp hạng; lọc hiển thị (BR15, 3 sách/tác giả) và chuỗi dự phòng ở `lists.py`.
"""

from dataclasses import dataclass

import numpy as np
from django.conf import settings

from catalog.models import Book
from interactions.models import UserInteraction
from recommendations import collaborative, content_based
from recommendations.scoring import min_max

SOURCE_HYBRID = "hybrid"
SOURCE_CB = "cb"
SOURCE_CF = "cf"


def interacted_book_ids(user) -> set[int]:
    """Sách người dùng đã tương tác (xem, yêu thích, giỏ, mua, đánh giá), kể cả sách bị ẩn."""
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    return set(
        UserInteraction.objects.filter(user=user).values_list("book_id", flat=True).distinct()
    )


def hybrid_alpha(num_books: int, uses_cf: bool) -> float:
    """Trọng số CB theo số sách đã tương tác (mục 5.2).

    `uses_cf` False (chưa có mô hình SVD, hoặc người dùng không có trong mô hình) thì α = 1.
    """
    rec = settings.RECOMMENDER
    weights = rec["HYBRID_ALPHA"]
    low, high = rec["HYBRID_THRESHOLDS"]
    if not uses_cf or num_books < low:
        return weights["low"]
    if num_books < high:
        return weights["mid"]
    return weights["high"]


def _normalized(scores: dict[int, float], candidates: list[int]) -> dict[int, float]:
    """Min-Max trên các ứng viên có điểm; ứng viên thiếu điểm nhận 0."""
    present = [i for i in candidates if i in scores]
    normalized = dict(zip(present, min_max([scores[i] for i in present]), strict=True))
    return {i: normalized.get(i, 0.0) for i in candidates}


def combine_scores(
    cb: dict[int, float], cf: dict[int, float], candidates, alpha: float
) -> list[tuple[int, float]]:
    """Điểm Hybrid của các ứng viên, xếp giảm dần, bằng điểm thì id tăng dần."""
    candidates = sorted(set(candidates))
    if not candidates:
        return []
    cb_norm = _normalized(cb, candidates)
    cf_norm = _normalized(cf, candidates)
    ids = np.array(candidates, dtype=np.int64)
    scores = np.array([alpha * cb_norm[i] + (1 - alpha) * cf_norm[i] for i in candidates])
    order = content_based.rank_scores(scores, ids)
    return [(int(ids[k]), float(scores[k])) for k in order]


def _top(scores: dict[int, float], allowed: set[int], k: int) -> list[int]:
    """k sách có điểm cao nhất trong `allowed` (bằng điểm thì id tăng dần)."""
    items = sorted(((s, i) for i, s in scores.items() if i in allowed), key=lambda x: (-x[0], x[1]))
    return [i for _, i in items[:k]]


@dataclass
class Ranking:
    # Phương pháp thực tế đã dùng: hybrid, cb hoặc cf (03-api.md mục 9); None nếu không có sách
    source: str | None
    ids: list[int]
    alpha: float


@dataclass
class Models:
    tfidf: object | None
    svd: object | None

    @classmethod
    def current(cls) -> "Models":
        return cls(content_based.get_tfidf_model(), collaborative.get_svd_model())

    @property
    def paths(self) -> dict[str, str]:
        """Đường dẫn mô hình đang dùng, lưu kèm bộ nhớ đệm để biết khi nào phải tính lại."""
        return {
            "tfidf": self.tfidf.artifact_path if self.tfidf is not None else "",
            "svd": self.svd.artifact_path if self.svd is not None else "",
        }


def _scores(user, models: Models, candidate_ids, num_books: int):
    """(α, điểm CB thô > 0, điểm CF thô) của người dùng; CF chỉ tính khi α < 1."""
    uses_cf = models.svd is not None and models.svd.has_user(user.id)
    alpha = hybrid_alpha(num_books, uses_cf)
    cb = {}
    if models.tfidf is not None:
        raw = content_based.user_cb_scores(user, models.tfidf, candidate_ids)
        # Điểm 0 nghĩa là không có nội dung chung với hồ sơ: không coi là ứng viên CB
        cb = {i: s for i, s in raw.items() if s > 0}
    cf = {}
    if alpha < 1:
        cf = collaborative.user_cf_scores(user, models.svd, candidate_ids)
    return alpha, cb, cf


def _scored(alpha, cb, cf, candidates) -> tuple[str | None, list[tuple[int, float]]]:
    """(phương pháp thực tế, [(id, điểm Hybrid)] giảm dần); không có điểm nào thì (None, [])."""
    if alpha < 1 and cf:
        # Hồ sơ CB rỗng (ví dụ chỉ tương tác sách bị chê) thì thực tế chỉ dùng CF
        source = SOURCE_HYBRID if cb else SOURCE_CF
        effective_alpha = alpha if cb else 0.0
    elif cb:
        source, effective_alpha = SOURCE_CB, 1.0
    else:
        return None, []
    return source, combine_scores(cb, cf, candidates, effective_alpha)


def _rank(alpha, cb, cf, candidates) -> Ranking:
    source, ranked = _scored(alpha, cb, cf, candidates)
    return Ranking(source, [i for i, _ in ranked], alpha)


def available_book_ids(exclude_ids=()) -> set[int]:
    """Sách có thể gợi ý: đang bán, còn hàng, không thuộc `exclude_ids`."""
    allowed = set(Book.objects.filter(is_active=True, stock__gt=0).values_list("id", flat=True))
    return allowed - set(exclude_ids)


def rank_home(user, models: Models, interacted: set[int]) -> Ranking:
    """Xếp hạng "Dành cho bạn" (mục 5.3).

    1. Tập ứng viên: top `CANDIDATES_PER_METHOD` theo CB ∪ top theo CF, chỉ gồm sách đang bán,
       còn hàng, người dùng chưa tương tác (đã mua thuộc nhóm này, BR15).
    2. Chuẩn hóa Min-Max trên tập ứng viên, tính điểm Hybrid, xếp giảm dần.
    Giới hạn 3 sách/tác giả và lọc lại khi đọc nằm ở `lists.py`.
    """
    alpha, cb, cf = _scores(user, models, None, len(interacted))
    allowed = available_book_ids(interacted)
    k = settings.RECOMMENDER["CANDIDATES_PER_METHOD"]
    candidates = set(_top(cb, allowed, k)) | set(_top(cf, allowed, k))
    cb = {i: s for i, s in cb.items() if i in candidates}
    cf = {i: s for i, s in cf.items() if i in candidates}
    return _rank(alpha, cb, cf, candidates)


def rank_candidates(user, models: Models, candidate_ids, num_books: int) -> Ranking:
    """Xếp lại một tập ứng viên cho trước theo điểm Hybrid của người dùng (gợi ý giỏ hàng)."""
    candidates = list(dict.fromkeys(candidate_ids))
    if not candidates:
        return Ranking(None, [], 1.0)
    alpha, cb, cf = _scores(user, models, candidates, num_books)
    return _rank(alpha, cb, cf, candidates)


def candidate_scores(user, models: Models, candidate_ids, num_books: int) -> dict[int, float]:
    """Điểm Hybrid (0–1, Min-Max trên tập ứng viên) của từng ứng viên cho trước.

    Dùng để cá nhân hóa thứ tự kết quả tìm kiếm (04-goi-y.md mục 8). Hồ sơ rỗng trả {}.
    """
    candidates = list(dict.fromkeys(candidate_ids))
    if not candidates:
        return {}
    alpha, cb, cf = _scores(user, models, candidates, num_books)
    _, scored = _scored(alpha, cb, cf, candidates)
    return dict(scored)


def cb_ranking(user, models: Models, exclude_ids) -> list[int]:
    """Bước dự phòng CB: mọi sách có điểm CB > 0 (không giới hạn top), chưa lọc tồn kho."""
    if models.tfidf is None:
        return []
    raw = content_based.user_cb_scores(user, models.tfidf)
    excluded = set(exclude_ids)
    items = sorted(
        ((s, i) for i, s in raw.items() if s > 0 and i not in excluded),
        key=lambda x: (-x[0], x[1]),
    )
    return [i for _, i in items]
