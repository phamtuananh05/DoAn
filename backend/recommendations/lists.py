"""Danh sách gợi ý theo vị trí hiển thị (04-goi-y.md mục 7). B14: "Sách tương tự".

Mọi danh sách trả kèm `source` là phương pháp thực tế đã dùng (03-api.md mục 9) và không bao
giờ rỗng khi còn sách hợp lệ (BR16).
"""

from django.conf import settings
from django.core.cache import cache

from catalog.models import Book
from catalog.services import book_list_queryset
from recommendations import content_based
from recommendations.filters import filter_recommendable
from recommendations.services import similar_cb_cache_key

SOURCE_CB = "cb"
SOURCE_POPULARITY = "popularity"


def books_in_order(book_ids: list[int]) -> list[Book]:
    """Sách đang hiển thị theo đúng thứ tự `book_ids`, kèm tác giả cho BookListSerializer."""
    by_id = {b.id: b for b in book_list_queryset().filter(id__in=book_ids)}
    return [by_id[i] for i in book_ids if i in by_id]


def bestseller_ids(limit: int) -> list[int]:
    """Sách bán chạy đang bán còn hàng (dự phòng tạm; B15 thay bằng service Popularity)."""
    return list(
        Book.objects.filter(is_active=True, stock__gt=0)
        .order_by("-sold_count", "id")
        .values_list("id", flat=True)[:limit]
    )


def _cached_similar_ids(book_id: int, model) -> list[int]:
    """Xếp hạng CB đã lưu sẵn (chưa lọc theo người dùng), đọc từ bộ nhớ đệm nếu có.

    Bộ nhớ đệm không hết hạn, bị xóa khi huấn luyện lại TF-IDF (mục 9.2); kèm đường dẫn mô hình
    để không dùng nhầm danh sách của mô hình cũ nếu request ghi lại ngay sau khi xóa.
    """
    key = similar_cb_cache_key(book_id)
    cached = cache.get(key)
    if cached and cached.get("model") == model.artifact_path:
        return cached["ids"]
    ids = [i for i, _ in content_based.similar_book_ids(book_id, model)]
    cache.set(key, {"model": model.artifact_path, "ids": ids}, timeout=None)
    return ids


def similar_books(book: Book, user=None) -> tuple[str, list[Book]]:
    """ "Sách tương tự" (CB sách – sách) cho trang chi tiết sách.

    Lọc mỗi lần đọc: sách đang xem, bị ẩn, hết hàng, đã mua (khách hàng), tối đa
    `MAX_BOOKS_PER_AUTHOR` sách mỗi tác giả. Thiếu thì xét tiếp toàn bộ sách trong mô hình,
    rồi bổ sung sách bán chạy.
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
        fallback = bestseller_ids(rec["CANDIDATES_PER_METHOD"])
        ids = filter_recommendable(ids + [i for i in fallback if i not in ids], **filter_args)
    return source, books_in_order(ids)
