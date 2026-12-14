"""Danh sách gợi ý theo vị trí hiển thị (04-goi-y.md mục 7).

B14: "Sách tương tự". B15: "Bán chạy", "Đánh giá cao", "Dành cho bạn" (Preference → Popularity).
B16: "Người đọc sách này cũng thích" (CF sách – sách, dự phòng CB).

Mọi danh sách trả kèm `source` là phương pháp thực tế đã dùng (03-api.md mục 9) và không bao
giờ rỗng khi còn sách hợp lệ (BR16).
"""

from django.conf import settings
from django.core.cache import cache

from catalog.models import Book, Category
from catalog.services import book_list_queryset
from recommendations import collaborative, content_based, popularity
from recommendations.filters import filter_recommendable
from recommendations.services import similar_cb_cache_key, similar_cf_cache_key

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


def home_books(user=None, requested_category_ids=None) -> tuple[str, list[Book]]:
    """ "Dành cho bạn" cho khách vãng lai và khách mới (mục 7): Preference → Popularity.

    Popularity ở đây là điểm kết hợp bán chạy + đánh giá cao (BR16), cuối cùng là sách bán chạy.
    B15: khách hàng đã có tương tác tạm dùng chuỗi này; B17 thay bằng Hybrid.
    `source` là bước đầu tiên trả được sách (03-api.md mục 9).
    """
    filter_args = {"limit": settings.RECOMMENDER["HOME_LIMIT"], "user": user}
    category_ids = preferred_category_ids(user, requested_category_ids)
    ids = filter_recommendable(popularity.preference_ids(category_ids, user), **filter_args)
    source = SOURCE_PREFERENCE if ids else SOURCE_POPULARITY
    for kind in (popularity.COMBINED, popularity.BESTSELLER):
        if len(ids) >= filter_args["limit"]:
            break
        ids = _fill(ids, popularity.ranked_ids(kind), **filter_args)
    return source, books_in_order(ids)
