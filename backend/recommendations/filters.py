"""Lọc danh sách gợi ý theo BR15 và giới hạn số sách cùng tác giả (04-goi-y.md mục 5.3, 7).

Dùng chung cho mọi danh sách gợi ý; luôn chạy khi đọc, kể cả khi danh sách lấy từ bộ nhớ đệm
(mục 9.2), nên sách vừa bị ẩn, hết hàng hay vừa được mua không lọt vào kết quả.
"""

from collections import defaultdict

from django.conf import settings

from catalog.models import Book, BookAuthor
from interactions.models import UserInteraction


def purchased_book_ids(user, book_ids=None) -> set[int]:
    """Sách khách hàng đã mua (dòng `purchase`; hủy đơn đã xóa dòng này theo 03-api.md mục 1.6)."""
    if user is None or not user.is_authenticated:
        return set()
    qs = UserInteraction.objects.filter(user=user, type=UserInteraction.Type.PURCHASE)
    if book_ids is not None:
        qs = qs.filter(book_id__in=book_ids)
    return set(qs.values_list("book_id", flat=True))


def filter_recommendable(
    ranked_ids,
    *,
    limit: int,
    user=None,
    exclude_ids=(),
    limit_per_author: bool = True,
) -> list[int]:
    """Giữ thứ tự xếp hạng, loại sách không được gợi ý, cắt còn `limit` sách.

    Loại: sách bị ẩn, hết hàng (`stock < 1`), sách trong `exclude_ids` (sách đang xem, sách
    trong giỏ...), sách khách hàng đã mua (BR15). `limit_per_author`: tối đa
    `MAX_BOOKS_PER_AUTHOR` sách mỗi tác giả; sách nhiều tác giả tính cho mọi tác giả của nó.
    """
    excluded = set(exclude_ids)
    candidates = [i for i in dict.fromkeys(ranked_ids) if i not in excluded]
    if not candidates or limit <= 0:
        return []

    allowed = set(
        Book.objects.filter(id__in=candidates, is_active=True, stock__gt=0).values_list(
            "id", flat=True
        )
    )
    allowed -= purchased_book_ids(user, allowed)

    authors_of = defaultdict(list)
    max_per_author = settings.RECOMMENDER["MAX_BOOKS_PER_AUTHOR"]
    if limit_per_author:
        for book_id, author_id in BookAuthor.objects.filter(book_id__in=allowed).values_list(
            "book_id", "author_id"
        ):
            authors_of[book_id].append(author_id)

    result = []
    author_counts = defaultdict(int)
    for book_id in candidates:
        if book_id not in allowed:
            continue
        authors = authors_of.get(book_id, [])
        if any(author_counts[a] >= max_per_author for a in authors):
            continue
        for a in authors:
            author_counts[a] += 1
        result.append(book_id)
        if len(result) >= limit:
            break
    return result
