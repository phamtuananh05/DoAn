"""Tìm kiếm và gợi ý trong tìm kiếm (04-goi-y.md mục 8, 03-api.md mục 4).

Bốn trạng thái của ô tìm kiếm:
1. Chưa nhập: từ khóa gần đây, từ khóa phổ biến, sách gợi ý ("Dành cho bạn").
2. Đang nhập: sách, tác giả, thể loại có tên chứa từ khóa (không phân biệt dấu).
3. Có kết quả: TF-IDF bỏ dấu + khớp tên, cá nhân hóa thứ tự, "Có thể bạn cũng thích".
4. Không có kết quả: "Có phải bạn muốn tìm" (RapidFuzz), sách nội dung gần hoặc bán chạy.

Tập kết quả của `/api/search` luôn chứa tập của `/api/books?q=` (cùng điều kiện khớp tên), để
hai cách tìm không mâu thuẫn.
"""

import unicodedata
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.contrib.postgres.lookups import Unaccent
from django.core.cache import cache
from django.db.models import Case, Count, Exists, IntegerField, Max, OuterRef, Value, When
from django.db.models.functions import Lower
from django.utils import timezone
from rapidfuzz import fuzz, process

from catalog.models import Author, Book, BookAuthor, BookCategory, Category
from catalog.services import filter_books
from recommendations import collaborative, content_based, hybrid, lists, popularity
from recommendations.text import normalize_text, split_words, strip_accents
from search.models import SearchLog

POPULAR_KEYWORDS_CACHE_KEY = "search:popular_keywords"

SOURCE_CB = "cb"
SOURCE_POPULARITY = "popularity"


def _rec(name):
    return settings.RECOMMENDER[name]


# ===== Chuẩn hóa từ khóa =====


def normalize_keyword(raw: str | None) -> str:
    """Từ khóa để ghi log, hiển thị, so khớp DB: NFC, chữ thường, gộp khoảng trắng, giữ dấu."""
    text = unicodedata.normalize("NFC", raw or "").lower()
    return " ".join(text.split())


def fold(text: str | None) -> str:
    """Bỏ dấu, chữ thường, gộp khoảng trắng: so sánh "trùng toàn bộ tên" không phân biệt dấu."""
    return " ".join(strip_accents(unicodedata.normalize("NFC", text or "")).casefold().split())


def _is_customer(user) -> bool:
    return user is not None and user.is_authenticated and not user.is_admin


# ===== Trạng thái 1: ô trống =====


def recent_keywords(user) -> list[str]:
    """5 từ khóa khác nhau gần nhất của khách hàng; khách vãng lai, quản trị viên: []."""
    if not _is_customer(user):
        return []
    rows = (
        SearchLog.objects.filter(user=user)
        .values("keyword")
        .annotate(last=Max("created_at"))
        .order_by("-last", "keyword")[: _rec("SEARCH_RECENT_KEYWORDS")]
    )
    return [r["keyword"] for r in rows]


def _compute_popular_keywords() -> list[str]:
    """Từ khóa được nhiều khách hàng khác nhau tìm trong 7 ngày (chỉ lượt có kết quả).

    Chỉ dùng log của khách hàng đã đăng nhập, đếm theo số người dùng khác nhau và cần ít nhất
    `SEARCH_POPULAR_MIN_USERS` người: danh sách hiển thị công khai, đếm theo lượt thì một người
    tìm lặp lại có thể đẩy từ khóa tùy ý lên. Thiếu thì bổ sung tên các sách bán chạy nhất đang
    bán, để danh sách không trống khi chưa có lịch sử tìm kiếm.
    """
    limit = _rec("SEARCH_POPULAR_KEYWORDS")
    since = timezone.now() - timedelta(days=_rec("SEARCH_POPULAR_DAYS"))
    rows = (
        SearchLog.objects.filter(user__isnull=False, result_count__gt=0, created_at__gte=since)
        .values("keyword")
        .annotate(users=Count("user", distinct=True))
        .filter(users__gte=_rec("SEARCH_POPULAR_MIN_USERS"))
        .order_by("-users", "keyword")[:limit]
    )
    keywords = [r["keyword"] for r in rows]
    if len(keywords) < limit:
        ranked = popularity.ranked_ids(popularity.BESTSELLER)
        titles = dict(Book.objects.filter(id__in=ranked, is_active=True).values_list("id", "title"))
        for book_id in ranked:
            if len(keywords) >= limit:
                break
            title = normalize_keyword(titles.get(book_id))
            if title and title not in keywords:
                keywords.append(title)
    return keywords


def popular_keywords() -> list[str]:
    """Từ khóa phổ biến, qua bộ nhớ đệm `search:popular_keywords` (mục 9.2)."""
    keywords = cache.get(POPULAR_KEYWORDS_CACHE_KEY)
    if keywords is None:
        keywords = _compute_popular_keywords()
        cache.set(
            POPULAR_KEYWORDS_CACHE_KEY,
            keywords,
            timeout=_rec("SEARCH_POPULAR_KEYWORDS_CACHE_SECONDS"),
        )
    return keywords


def empty_box_suggestions(user, category_ids) -> dict:
    """Trạng thái 1: từ khóa gần đây, phổ biến, 4 sách như "Dành cho bạn" kèm `source`."""
    source, books = lists.home_books(user, category_ids)
    return {
        "recent_keywords": recent_keywords(user),
        "popular_keywords": popular_keywords(),
        "recommended_source": source,
        "recommended_books": books[: _rec("SEARCH_HOME_BOOKS")],
    }


# ===== Trạng thái 2: đang nhập =====


def _starts_with(field_name: str, keyword: str) -> Case:
    """0 nếu tên bắt đầu bằng từ khóa (không phân biệt dấu), 1 nếu không: ưu tiên khớp đầu."""
    return Case(
        When(**{f"{field_name}__unaccent__istartswith": keyword}, then=Value(0)),
        default=Value(1),
        output_field=IntegerField(),
    )


def typing_suggestions(keyword: str, user) -> dict:
    """Trạng thái 2: sách, tác giả, thể loại có tên chứa từ khóa (không phân biệt dấu).

    Sách: khớp đầu tên trước, (khách hàng) sách thuộc thể loại quan tâm, rồi `sold_count`.
    Tác giả, thể loại: chỉ khi còn sách đang bán; khớp đầu tên trước, rồi theo tên bỏ dấu.
    Từ khóa ngắn hơn `SEARCH_SUGGEST_MIN_LENGTH` trả ba danh sách rỗng.
    """
    if len(keyword) < _rec("SEARCH_SUGGEST_MIN_LENGTH"):
        return {"books": [], "authors": [], "categories": []}
    limits = _rec("SEARCH_SUGGEST_LIMITS")

    preferred = Value(1)
    if _is_customer(user):
        preferred = Case(
            When(
                Exists(
                    BookCategory.objects.filter(
                        book=OuterRef("pk"),
                        category__in=user.preferred_categories.values("id"),
                    )
                ),
                then=Value(0),
            ),
            default=Value(1),
            output_field=IntegerField(),
        )
    books = list(
        filter_books({})
        .filter(title__unaccent__icontains=keyword)
        .annotate(prefix=_starts_with("title", keyword), preferred=preferred)
        .order_by("prefix", "preferred", "-sold_count", "id")[: limits["books"]]
    )

    by_name = (Lower(Unaccent("name")), "id")
    authors = (
        Author.objects.filter(name__unaccent__icontains=keyword)
        .filter(Exists(BookAuthor.objects.filter(author=OuterRef("pk"), book__is_active=True)))
        .annotate(prefix=_starts_with("name", keyword))
        .order_by("prefix", *by_name)
        .values("id", "name")[: limits["authors"]]
    )
    categories = (
        Category.objects.filter(name__unaccent__icontains=keyword)
        .filter(Exists(BookCategory.objects.filter(category=OuterRef("pk"), book__is_active=True)))
        .annotate(prefix=_starts_with("name", keyword))
        .order_by("prefix", *by_name)
        .values("slug", "name")[: limits["categories"]]
    )
    return {"books": books, "authors": list(authors), "categories": list(categories)}


# ===== Trạng thái 3, 4: kết quả tìm kiếm =====


def relevance_threshold(cosines) -> float:
    """Ngưỡng trên Cosine gốc: max(`SEARCH_MIN_RELEVANCE`, tỉ lệ × Cosine cao nhất)."""
    top = max(cosines, default=0.0)
    return max(_rec("SEARCH_MIN_RELEVANCE"), _rec("SEARCH_RELATIVE_RELEVANCE") * top)


def rank_results(
    cosine: dict[int, float],
    phrase_ids: set[int],
    exact_ids: set[int],
    personal: dict[int, float] | None = None,
) -> list[int]:
    """Chọn và xếp hạng kết quả (hàm thuần, không truy vấn DB).

    - Có trong kết quả: khớp nguyên cụm trong tên sách/tác giả, hoặc Cosine ≥ ngưỡng
      (`relevance_threshold`, tính trên Cosine gốc, không tính trên điểm đã cộng).
    - Điểm = Cosine + điểm cộng khớp cụm + điểm cộng trùng toàn bộ tên
      + trọng số cá nhân hóa × điểm Hybrid (0–1). Bằng điểm thì id tăng dần.
    """
    personal = personal or {}
    threshold = relevance_threshold(cosine.values())
    selected = {i for i, s in cosine.items() if s >= threshold} | set(phrase_ids)
    phrase_bonus = _rec("SEARCH_PHRASE_MATCH_BONUS")
    exact_bonus = _rec("SEARCH_EXACT_MATCH_BONUS")
    weight = _rec("SEARCH_PERSONALIZATION_WEIGHT")

    def score(book_id):
        return (
            cosine.get(book_id, 0.0)
            + phrase_bonus * (book_id in phrase_ids)
            + exact_bonus * (book_id in exact_ids)
            + weight * personal.get(book_id, 0.0)
        )

    return sorted(selected, key=lambda i: (-score(i), i))


def _exact_match_ids(keyword: str, book_ids) -> set[int]:
    """Sách có tên sách hoặc tên một tác giả trùng toàn bộ từ khóa (không phân biệt dấu)."""
    target = fold(keyword)
    exact: set[int] = set()
    for book_id, title in Book.objects.filter(id__in=book_ids).values_list("id", "title"):
        if fold(title) == target:
            exact.add(book_id)
    for book_id, name in BookAuthor.objects.filter(book_id__in=book_ids).values_list(
        "book_id", "author__name"
    ):
        if fold(name) == target:
            exact.add(book_id)
    return exact


def _cosine_scores(keyword: str, model, allowed_ids: set[int]) -> dict[int, float]:
    """Cosine TF-IDF bỏ dấu của sách được phép (đang bán, đúng thể loại); chưa có mô hình: {}."""
    if model is None:
        return {}
    return {i: s for i, s in content_based.search_similarity(keyword, model) if i in allowed_ids}


def _personal_scores(user, model, candidate_ids) -> dict[int, float]:
    """Điểm Hybrid (0–1) của khách hàng trên tập kết quả; khác khách hàng: {}."""
    if not _is_customer(user) or not candidate_ids:
        return {}
    models = hybrid.Models(model, collaborative.get_svd_model())
    num_books = len(hybrid.interacted_book_ids(user))
    return hybrid.candidate_scores(user, models, candidate_ids, num_books)


def _keyword_in_category_name(keyword: str) -> bool:
    return Category.objects.filter(name__unaccent__icontains=keyword).exists()


def _active_names() -> list[str]:
    """Tên sách đang bán, tác giả và thể loại còn sách đang bán, theo thứ tự cố định."""
    has_active = {"book__is_active": True}
    names = list(Book.objects.filter(is_active=True).order_by("id").values_list("title", flat=True))
    names += list(
        Author.objects.filter(
            Exists(BookAuthor.objects.filter(author=OuterRef("pk"), **has_active))
        )
        .order_by("id")
        .values_list("name", flat=True)
    )
    names += list(
        Category.objects.filter(
            Exists(BookCategory.objects.filter(category=OuterRef("pk"), **has_active))
        )
        .order_by("id")
        .values_list("name", flat=True)
    )
    return names


def did_you_mean(keyword: str) -> str | None:
    """Từ khóa gần đúng bằng RapidFuzz, hoặc None.

    - Lựa chọn: mọi cụm liên tiếp có **cùng số âm tiết với từ khóa** trong tên (bỏ dấu) của sách
      đang bán, tác giả, thể loại còn sách đang bán. So cả tên dài thì điểm bị kéo xuống ("harri
      poter" với "harry potter va phong chua bi mat"); so khớp một phần (`partial_ratio`,
      `WRatio`) lại gợi ý bừa cho từ khóa không liên quan.
    - Điểm `fuzz.ratio` ≥ `FUZZY_THRESHOLD`; từ khóa (bỏ dấu) ngắn hơn `FUZZY_MIN_LENGTH` ký tự
      thì không gợi ý (từ 3 ký tự như "abc" đã đạt 80 với "ác").
    - Bỏ cụm trùng chính từ khóa. Bằng điểm thì lấy lựa chọn đứng trước (sách, tác giả, thể loại;
      mỗi nhóm theo id; trong tên theo vị trí), nên kết quả tất định.
    Trả cụm ở dạng hiển thị gốc (có dấu, giữ chữ hoa), ví dụ "Harry Potter", "Đắc Nhân Tâm".
    """
    query = normalize_text(keyword, accentless=True)
    if len(query) < _rec("FUZZY_MIN_LENGTH"):
        return None
    size = len(query.split())
    choices, display = [], []
    for name in _active_names():
        folded = normalize_text(name, accentless=True).split()
        words = split_words(name)
        if len(folded) != len(words):
            # Không xảy ra với chữ Latin; phòng ký tự đổi số âm tiết khi chuẩn hóa
            words = folded
        for start in range(max(1, len(folded) - size + 1)):
            choices.append(" ".join(folded[start : start + size]))
            display.append(" ".join(words[start : start + size]))
    matches = process.extract(
        query, choices, scorer=fuzz.ratio, score_cutoff=_rec("FUZZY_THRESHOLD"), limit=None
    )
    for _, _, index in sorted(matches, key=lambda m: (-m[1], m[2])):
        if choices[index] != query:
            return display[index]
    return None


@dataclass
class SearchResult:
    ids: list[int]  # toàn bộ kết quả đã xếp hạng (chưa phân trang)
    did_you_mean: str | None = None
    fallback_source: str | None = None
    fallback_books: list = field(default_factory=list)
    recommendations_source: str | None = None
    recommendations: list = field(default_factory=list)


def _fallback(keyword: str, model, allowed_ids: set[int], user) -> tuple[str, list]:
    """Trạng thái 4: sách nội dung gần (Cosine ≥ ngưỡng dự phòng, còn hàng), nếu không có thì
    sách bán chạy. Không bao giờ rỗng khi còn sách đang bán."""
    cosine = _cosine_scores(keyword, model, allowed_ids)
    threshold = _rec("SEARCH_FALLBACK_RELEVANCE")
    ranked = [i for i, s in sorted(cosine.items(), key=lambda x: (-x[1], x[0])) if s >= threshold]
    in_stock = set(Book.objects.filter(id__in=ranked, stock__gt=0).values_list("id", flat=True))
    ids = [i for i in ranked if i in in_stock][: _rec("SEARCH_FALLBACK_LIMIT")]
    if ids:
        return SOURCE_CB, lists.books_in_order(ids)
    _, books = lists.popular_books(popularity.BESTSELLER, user)
    return SOURCE_POPULARITY, books


def search(keyword: str, user=None, category_slug: str | None = None) -> SearchResult:
    """Trạng thái 3, 4 (mục 8). `keyword` đã chuẩn hóa (`normalize_keyword`), không rỗng."""
    params = {"category": category_slug} if category_slug else {}
    allowed_ids = set(filter_books(params).values_list("id", flat=True))
    # Khớp nguyên cụm trong tên sách/tác giả: đúng điều kiện của /api/books?q=
    phrase_ids = set(filter_books({**params, "q": keyword}).values_list("id", flat=True))

    model = content_based.get_tfidf_model()
    cosine = _cosine_scores(keyword, model, allowed_ids)
    selected = rank_results(cosine, phrase_ids, set())
    if not selected:
        source, books = _fallback(keyword, model, allowed_ids, user)
        return SearchResult(
            ids=[],
            did_you_mean=did_you_mean(keyword),
            fallback_source=source,
            fallback_books=books,
        )

    exact_ids = _exact_match_ids(keyword, phrase_ids)
    personal = _personal_scores(user, model, selected)
    ids = rank_results(cosine, phrase_ids, exact_ids, personal)

    suggestion = None
    if not phrase_ids and not _keyword_in_category_name(keyword):
        # Chỉ khớp lỏng theo nội dung (thường là gõ sai chính tả): vẫn gợi ý từ khóa gần đúng
        suggestion = did_you_mean(keyword)

    rec_source, rec_books = lists.search_related_books(
        ids[: _rec("SEARCH_SEED_RESULTS")], ids, user
    )
    return SearchResult(
        ids=ids,
        did_you_mean=suggestion,
        recommendations_source=rec_source,
        recommendations=rec_books,
    )


def log_search(user, keyword: str, category, result_count: int) -> None:
    """Ghi một lượt tìm vào `search_logs`. Không ghi lượt tìm của quản trị viên.

    Chỉ lưu người dùng (NULL với khách vãng lai), từ khóa đã chuẩn hóa, thể loại lọc, số kết quả.
    """
    if user is not None and user.is_authenticated and user.is_admin:
        return
    SearchLog.objects.create(
        user=user if user is not None and user.is_authenticated else None,
        keyword=keyword,
        category=category,
        result_count=result_count,
    )
