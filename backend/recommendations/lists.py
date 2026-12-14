"""Danh sách gợi ý theo vị trí hiển thị (04-goi-y.md mục 7).

B14: "Sách tương tự". B15: "Bán chạy", "Đánh giá cao".
B16: "Người đọc sách này cũng thích" (CF sách – sách, dự phòng CB).
B17: "Dành cho bạn" (Hybrid → CB → Preference → Popularity, bộ nhớ đệm), "Có thể bạn cần thêm".
B18: "Có thể bạn cũng thích" ở kết quả tìm kiếm.

Mọi danh sách trả kèm `source` là phương pháp thực tế đã dùng (03-api.md mục 9) và không bao
giờ rỗng khi còn sách hợp lệ (BR16).
"""

from django.conf import settings
from django.core.cache import cache

from catalog.models import Book, Category
from catalog.services import book_list_queryset
from recommendations import collaborative, content_based, hybrid, popularity
from recommendations.filters import filter_recommendable
from recommendations.services import (
    similar_cb_cache_key,
    similar_cf_cache_key,
    user_home_cache_key,
)
from shopping.models import CartItem

SOURCE_CF = "cf"
SOURCE_CB = "cb"
SOURCE_PREFERENCE = "preference"
SOURCE_POPULARITY = "popularity"


def books_in_order(book_ids: list[int]) -> list[Book]:
    """Sách đang hiển thị theo đúng thứ tự `book_ids`, kèm tác giả cho BookListSerializer."""
    by_id = {b.id: b for b in book_list_queryset().filter(id__in=book_ids)}
    return [by_id[i] for i in book_ids if i in by_id]


def _cached_ranking(key: str, model, compute) -> list[int]:
    """Xếp hạng sách – sách đã lưu sẵn (chưa lọc theo người dùng), đọc từ bộ nhớ đệm nếu có.

    Bộ nhớ đệm không hết hạn, bị xóa khi huấn luyện lại mô hình tương ứng (mục 9.2); kèm đường
    dẫn mô hình để không dùng nhầm danh sách của mô hình cũ nếu request ghi lại ngay sau khi xóa.
    """
    cached = cache.get(key)
    if cached and cached.get("model") == model.artifact_path:
        return cached["ids"]
    ids = [i for i, _ in compute()]
    cache.set(key, {"model": model.artifact_path, "ids": ids}, timeout=None)
    return ids


def _cached_similar_ids(book_id: int, model) -> list[int]:
    """Xếp hạng CB (TF-IDF) của sách, qua bộ nhớ đệm `rec:book:{id}:similar_cb`."""
    return _cached_ranking(
        similar_cb_cache_key(book_id),
        model,
        lambda: content_based.similar_book_ids(book_id, model),
    )


def _cached_also_liked_ids(book_id: int, model) -> list[int]:
    """Xếp hạng CF (cosine q_i) của sách, qua bộ nhớ đệm `rec:book:{id}:similar_cf`."""
    return _cached_ranking(
        similar_cf_cache_key(book_id),
        model,
        lambda: collaborative.similar_book_ids(book_id, model),
    )


def similar_books(book: Book, user=None) -> tuple[str, list[Book]]:
    """ "Sách tương tự" (CB sách – sách) cho trang chi tiết sách.

    Lọc mỗi lần đọc: sách đang xem, bị ẩn, hết hàng, đã mua (khách hàng), tối đa
    `MAX_BOOKS_PER_AUTHOR` sách mỗi tác giả. Thiếu thì xét tiếp toàn bộ sách trong mô hình,
    rồi bổ sung sách bán chạy (Popularity).
    """
    rec = settings.RECOMMENDER
    limit = rec["SIMILAR_BOOKS_LIMIT"]
    filter_args = {"limit": limit, "user": user, "exclude_ids": {book.id}}

    ids: list[int] = []
    model = content_based.get_tfidf_model()
    if model is not None:
        ranked = _cached_similar_ids(book.id, model)
        ids = filter_recommendable(ranked, **filter_args)
        if len(ids) < limit:
            # Top đã lưu không đủ sau khi lọc: xét mọi sách có nội dung chung
            full = [i for i, _ in content_based.similar_book_ids(book.id, model, full=True)]
            seen = set(ranked)
            ranked = ranked + [i for i in full if i not in seen]
            ids = filter_recommendable(ranked, **filter_args)

    source = SOURCE_CB if ids else SOURCE_POPULARITY
    if len(ids) < limit:
        ids = _fill(ids, popularity.ranked_ids(popularity.BESTSELLER), **filter_args)
    return source, books_in_order(ids)


def also_liked_books(book: Book, user=None) -> tuple[str, list[Book]]:
    """ "Người đọc sách này cũng thích" (CF sách – sách, mục 4.2, 7), dự phòng CB.

    - Có mô hình SVD và sách có trong mô hình (≥ `CF_MIN_BOOK_USERS` người dùng lúc huấn luyện):
      xếp theo cosine q_i.
    - Lọc như "Sách tương tự": sách đang xem, bị ẩn, hết hàng, đã mua, tối đa
      `MAX_BOOKS_PER_AUTHOR` sách mỗi tác giả.
    - Thiếu thì bổ sung từ "Sách tương tự" (CB, đã gồm bổ sung sách bán chạy).
    `source` là bước đầu tiên trả được sách: `cf`, `cb` hoặc `popularity`.
    """
    limit = settings.RECOMMENDER["ALSO_LIKED_LIMIT"]
    filter_args = {"limit": limit, "user": user, "exclude_ids": {book.id}}

    ids: list[int] = []
    model = collaborative.get_svd_model()
    if model is not None and model.has_book(book.id):
        ids = filter_recommendable(_cached_also_liked_ids(book.id, model), **filter_args)
    if ids and len(ids) >= limit:
        return SOURCE_CF, books_in_order(ids)

    fallback_source, fallback_books = similar_books(book, user)
    source = SOURCE_CF if ids else fallback_source
    ids = _fill(ids, [b.id for b in fallback_books], **filter_args)
    if len(ids) < limit:
        ids = _fill(ids, popularity.ranked_ids(popularity.BESTSELLER), **filter_args)
    return source, books_in_order(ids)


def _fill(ids: list[int], fallback: list[int], **filter_args) -> list[int]:
    """Bổ sung sách từ bước dự phòng vào cuối danh sách, giữ nguyên phần đã có."""
    return filter_recommendable(ids + [i for i in fallback if i not in ids], **filter_args)


def popular_books(kind: str, user=None) -> tuple[str, list[Book]]:
    """ "Bán chạy" (`bestseller`) hoặc "Đánh giá cao" (`top_rated`), mục 6.1, 6.2.

    "Đánh giá cao" chỉ gồm sách có đánh giá; thiếu thì bổ sung sách bán chạy (BR16).
    """
    filter_args = {"limit": settings.RECOMMENDER["POPULAR_LIMIT"], "user": user}
    ids = filter_recommendable(popularity.ranked_ids(kind), **filter_args)
    if kind != popularity.BESTSELLER and len(ids) < filter_args["limit"]:
        ids = _fill(ids, popularity.ranked_ids(popularity.BESTSELLER), **filter_args)
    return SOURCE_POPULARITY, books_in_order(ids)


def preferred_category_ids(user, requested_ids) -> list[int]:
    """Thể loại quan tâm dùng cho Preference.

    Khách hàng: thể loại đã lưu trong tài khoản, bỏ qua tham số. Khách vãng lai (và quản trị
    viên): `requested_ids` lấy từ trình duyệt; id không còn tồn tại (thể loại đã bị xóa) bị bỏ qua.
    """
    if user is not None and user.is_authenticated and not user.is_admin:
        return list(user.preferred_categories.order_by("id").values_list("id", flat=True))
    if not requested_ids:
        return []
    return list(
        Category.objects.filter(id__in=requested_ids).order_by("id").values_list("id", flat=True)
    )


def _guest_home(user, requested_category_ids, filter_args) -> tuple[str, list[int]]:
    """Preference → Popularity (khách vãng lai, quản trị viên, khách hàng 0 tương tác)."""
    category_ids = preferred_category_ids(user, requested_category_ids)
    ids = filter_recommendable(popularity.preference_ids(category_ids, user), **filter_args)
    source = SOURCE_PREFERENCE if ids else SOURCE_POPULARITY
    return source, _fill_popularity(ids, **filter_args)


def _fill_popularity(ids: list[int], **filter_args) -> list[int]:
    """Bổ sung theo điểm phổ biến kết hợp, cuối cùng là sách bán chạy (BR16)."""
    for kind in (popularity.COMBINED, popularity.BESTSELLER):
        if len(ids) >= filter_args["limit"]:
            break
        ids = _fill(ids, popularity.ranked_ids(kind), **filter_args)
    return ids


def _is_customer(user) -> bool:
    return user is not None and user.is_authenticated and not user.is_admin


def _cached_home_ranking(user, models: hybrid.Models, interacted: set[int]) -> hybrid.Ranking:
    """Xếp hạng Hybrid/CB của "Dành cho bạn", qua bộ nhớ đệm `rec:user:{id}:home` (mục 9.2).

    Lưu xếp hạng đầy đủ (chưa cắt, chưa giới hạn tác giả) kèm đường dẫn hai mô hình: mô hình
    đổi (huấn luyện lại) thì tính lại, không cần xóa đệm của mọi người dùng.
    """
    key = user_home_cache_key(user.id)
    paths = models.paths
    cached = cache.get(key)
    if cached and cached.get("models") == paths:
        return hybrid.Ranking(cached["source"], cached["ids"], cached["alpha"])
    ranking = hybrid.rank_home(user, models, interacted)
    cache.set(
        key,
        {"models": paths, "source": ranking.source, "ids": ranking.ids, "alpha": ranking.alpha},
        timeout=settings.RECOMMENDER["USER_HOME_CACHE_SECONDS"],
    )
    return ranking


def _personalized_home(user, interacted: set[int], filter_args) -> tuple[str, list[int]]:
    """Hybrid → CB → Preference → Popularity cho khách hàng có tương tác (mục 1, 5.3).

    Mọi bước loại sách đã tương tác; `source` là bước đầu tiên trả được sách. Nếu không còn đủ
    sách chưa tương tác thì bổ sung theo BR15 (cho phép sách đã tương tác nhưng chưa mua), để
    danh sách đủ số lượng khi còn sách hợp lệ (BR16).
    """
    models = hybrid.Models.current()
    args = {**filter_args, "exclude_ids": interacted}

    ranking = _cached_home_ranking(user, models, interacted)
    ids = filter_recommendable(ranking.ids, **args)
    source = ranking.source if ids else None

    if len(ids) < args["limit"]:
        # Tập ứng viên top 100 không đủ sau khi lọc: xét mọi sách có điểm CB
        ids = _fill(ids, hybrid.cb_ranking(user, models, interacted), **args)
        source = source or (SOURCE_CB if ids else None)

    if len(ids) < args["limit"]:
        category_ids = preferred_category_ids(user, None)
        ids = _fill(ids, popularity.preference_ids(category_ids, user), **args)
        source = source or (SOURCE_PREFERENCE if ids else None)

    ids = _fill_popularity(ids, **args)
    # Đã hết sách chưa tương tác: bổ sung theo BR15 (sách đã xem, yêu thích... nhưng chưa mua)
    ids = _fill_popularity(ids, **filter_args)
    return source or SOURCE_POPULARITY, ids


def home_books(user=None, requested_category_ids=None) -> tuple[str, list[Book]]:
    """ "Dành cho bạn" (mục 7).

    - Khách hàng có ≥ 1 tương tác: Hybrid (α theo mục 5.2) → CB → Preference → Popularity,
      có bộ nhớ đệm.
    - Khách hàng 0 tương tác: Preference theo thể loại đã lưu → Popularity.
    - Khách vãng lai, quản trị viên: Preference theo `requested_category_ids` → Popularity.
    Preference tính mỗi lần, không lưu đệm (mục 6.3). `source` là bước đầu tiên trả được sách.
    """
    filter_args = {"limit": settings.RECOMMENDER["HOME_LIMIT"], "user": user}
    interacted = hybrid.interacted_book_ids(user) if _is_customer(user) else set()
    if interacted:
        source, ids = _personalized_home(user, interacted, filter_args)
    else:
        source, ids = _guest_home(user, requested_category_ids, filter_args)
    return source, books_in_order(ids)


# ===== Giỏ hàng: "Có thể bạn cần thêm" (mục 7) =====


def merged_similar_ids(cart_ids, model) -> list[int]:
    """Gộp sách tương tự (CB) của các sách trong giỏ: mỗi sách lấy điểm cao nhất.

    Xếp giảm dần theo điểm, bằng điểm thì id tăng dần. Chưa lọc.
    """
    best: dict[int, float] = {}
    for book_id in cart_ids:
        for other, score in content_based.similar_book_ids(book_id, model):
            if score > best.get(other, 0.0):
                best[other] = score
    return [i for i, _ in sorted(best.items(), key=lambda x: (-x[1], x[0]))]


def cart_book_ids(user, requested_book_ids) -> list[int]:
    """Sách trong giỏ: khách hàng lấy từ giỏ trên server; còn lại lấy `requested_book_ids`."""
    if _is_customer(user):
        return list(
            CartItem.objects.filter(user=user).order_by("book_id").values_list("book_id", flat=True)
        )
    if not requested_book_ids:
        return []
    return list(
        Book.objects.filter(id__in=requested_book_ids).order_by("id").values_list("id", flat=True)
    )


def _similar_to_books(seed_ids, user, filter_args) -> tuple[str, list[int]]:
    """Gộp sách tương tự (CB) của các sách gốc, dùng chung cho giỏ hàng và kết quả tìm kiếm.

    Mỗi sách ứng viên lấy điểm CB cao nhất so với các sách gốc. Khách hàng: xếp lại tập gộp
    (sau lọc BR15) theo điểm Hybrid (`source` hybrid hoặc cb). Lọc theo `filter_args`; thiếu thì
    bổ sung Popularity. Không có sách gốc, chưa có mô hình hoặc CB không còn sách thì
    `source = "popularity"`.
    """
    ids: list[int] = []
    source = SOURCE_POPULARITY
    ranking = None
    model = content_based.get_tfidf_model()
    if seed_ids and model is not None:
        merged = merged_similar_ids(seed_ids, model)
        if _is_customer(user):
            # Tập ứng viên sau lọc BR15 (chưa giới hạn tác giả), rồi xếp lại theo Hybrid
            candidates = filter_recommendable(
                merged, **{**filter_args, "limit": len(merged), "limit_per_author": False}
            )
            ranking = hybrid.rank_candidates(
                user,
                hybrid.Models(model, collaborative.get_svd_model()),
                candidates,
                len(hybrid.interacted_book_ids(user)),
            )
            if ranking.ids:
                # Ứng viên không có điểm ở cả hai phương pháp giữ thứ tự gộp, đứng sau
                ranked = set(ranking.ids)
                merged = ranking.ids + [i for i in candidates if i not in ranked]
        ids = filter_recommendable(merged, **filter_args)
        if ids:
            source = ranking.source if ranking is not None and ranking.ids else SOURCE_CB
    return source, _fill_popularity(ids, **filter_args)


def cart_books(user=None, requested_book_ids=None) -> tuple[str, list[Book]]:
    """ "Có thể bạn cần thêm" ở giỏ hàng (mục 7).

    Gộp sách tương tự (CB) của các sách trong giỏ theo điểm lớn nhất. Khách hàng: xếp lại tập
    gộp theo điểm Hybrid của người dùng (`source` hybrid hoặc cb). Loại sách trong giỏ, bị ẩn,
    hết hàng, đã mua, tối đa 3 sách/tác giả (BR15). Thiếu thì bổ sung Popularity; giỏ rỗng hoặc
    CB không có sách nào thì `source = "popularity"`.
    """
    cart_ids = cart_book_ids(user, requested_book_ids)
    filter_args = {
        "limit": settings.RECOMMENDER["CART_LIMIT"],
        "user": user,
        "exclude_ids": set(cart_ids),
    }
    source, ids = _similar_to_books(cart_ids, user, filter_args)
    return source, books_in_order(ids)


# ===== Kết quả tìm kiếm: "Có thể bạn cũng thích" (mục 7, 8) =====


def search_related_books(seed_ids, exclude_ids, user=None) -> tuple[str, list[Book]]:
    """Sách tương tự với các kết quả đầu (`seed_ids`), khách hàng xếp lại theo Hybrid.

    Loại toàn bộ kết quả tìm kiếm (`exclude_ids`), sách bị ẩn, hết hàng, đã mua, tối đa 3
    sách/tác giả; thiếu thì bổ sung Popularity.
    """
    seed_ids = list(seed_ids)
    filter_args = {
        "limit": settings.RECOMMENDER["SEARCH_RECOMMEND_LIMIT"],
        "user": user,
        "exclude_ids": set(exclude_ids) | set(seed_ids),
    }
    source, ids = _similar_to_books(seed_ids, user, filter_args)
    return source, books_in_order(ids)
