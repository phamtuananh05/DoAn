"""Dữ liệu mô phỏng cho cơ chế gợi ý (04-goi-y.md mục 10).

- `generate_simulated_data`: tạo khách hàng giả và hành vi theo phễu xem → yêu thích/giỏ →
  mua → đánh giá, nhất quán với nghiệp vụ (đơn `completed` thật, đánh giá thật).
- `clear_simulated_data`: xóa toàn bộ dữ liệu của người dùng giả, không đụng dữ liệu thật.
- `simulation_stats`: số liệu sau khi sinh (cho báo cáo).

Chỉ dùng thư viện chuẩn và Django ORM (không dùng factory_boy) để chạy được ở môi trường
chạy thật (`setup_demo`, B23). Mọi lựa chọn ngẫu nhiên đi qua một `random.Random(seed)`, sách
và thể loại đọc theo id tăng dần: cùng bộ sách + cùng seed (+ cùng `now`) cho ra cùng dữ liệu.
Số lần gọi bộ sinh số không phụ thuộc `now`: tập sách, mức của từng cặp và thể loại quan tâm chỉ
phụ thuộc seed (`backend/scripts/bias_check.py` tái lập được bằng `_plan_user`).
"""

import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import NamedTuple

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Count, F, Sum
from django.utils import timezone

from accounts.models import User, UserPreferredCategory
from catalog.models import Book, BookCategory
from catalog.services import recalculate_all_book_stats
from interactions.models import UserInteraction
from orders.models import Order, OrderItem
from orders.services import format_order_code
from recommendations import training
from recommendations.services import user_home_cache_key
from reviews.models import Review
from search.models import SearchLog
from shopping.models import CartItem, Wishlist

# ===== Tham số mô phỏng (giả định mô phỏng, 04-goi-y.md mục 10) =====
DEFAULT_USER_COUNT = 300
DEFAULT_SEED = 42
EMAIL_TEMPLATE = "sim{index:03d}@sim.local"
EMAIL_DOMAIN = "@sim.local"

PREFERRED_CATEGORIES_RANGE = (1, 3)
# Số sách khác nhau mỗi người xem ("lượt tương tác")
BOOKS_PER_USER_RANGE = (10, 60)
# Trong phần chọn theo thể loại: tỷ lệ sách thuộc thể loại yêu thích
PREFERRED_CATEGORY_SHARE = 0.8

# Độ phổ biến không đều: trọng số sách = 1 / hạng^ZIPF_EXPONENT (hạng xáo trộn theo seed)
ZIPF_EXPONENT = 1.0

# Nhóm sở thích ẩn: tạo tín hiệu "người giống nhau thích sách giống nhau" vượt qua thể loại
TASTE_GROUP_COUNT = 7
TASTE_GROUP_BOOKS_RANGE = (15, 20)
TASTE_GROUP_MAX_PER_BOOK = 2
TASTE_GROUP_MIN_CATEGORIES = 4
# Giới hạn kích thước tập của nhóm khi ít sách (để giới hạn mỗi sách ≤ 2 nhóm luôn đủ chỗ)
TASTE_GROUP_CAPACITY_RATIO = 0.7
# Tỷ lệ số sách của mỗi người lấy (đều) từ tập sách của nhóm
TASTE_GROUP_SHARE = 0.3

# Số lần xem một sách: (số lần, xác suất)
VIEW_COUNT_DISTRIBUTION = ((1, 0.70), (2, 0.15), (3, 0.075), (4, 0.075))
WISHLIST_SHARE = 0.5  # trong số sách đi tiếp sau bước xem: yêu thích (còn lại thêm giỏ)
ORDER_SIZE_RANGE = (1, 3)  # số sách mỗi đơn
REVIEW_EMPTY_COMMENT_RATE = 0.3

# Số sao theo 3 mức
RATING_GROUP = (4, 5)  # sách thuộc tập của nhóm
RATING_PREFERRED = (3, 5)  # thể loại yêu thích, không thuộc tập của nhóm
RATING_OTHER = (2, 4)


class FunnelRates(NamedTuple):
    engage: float  # xem → yêu thích hoặc thêm giỏ
    purchase: float  # yêu thích/giỏ → mua
    review: float  # mua → đánh giá


# Phễu theo cùng 3 mức với số sao: người dùng thích sách nào thì tương tác sâu hơn với sách đó.
# Nếu phễu như nhau cho mọi sách, điểm quan tâm (1–5) của sách trong nhóm gần bằng sách khác,
# tín hiệu nhóm chỉ còn ở việc chọn sách nào, và SVD (học giá trị điểm) không học được (B16).
FUNNEL_RATES = {
    RATING_GROUP: FunnelRates(engage=0.7, purchase=0.7, review=0.8),
    RATING_PREFERRED: FunnelRates(engage=0.4, purchase=0.5, review=0.6),
    RATING_OTHER: FunnelRates(engage=0.25, purchase=0.4, review=0.5),
}

# Thời gian: mọi mốc nằm trong HISTORY_DAYS ngày gần nhất. Lượt xem đầu rải đều trong
# [date_joined, now − SAFETY_MARGIN], không phụ thuộc cặp đi tới bước nào của phễu; bước nào rơi
# vào tương lai thì cặp dừng ở bước trước (B21b, 04-goi-y.md mục 10)
HISTORY_DAYS = 90
JOIN_LATEST_DAYS = 20  # date_joined trong khoảng [90, 20] ngày trước
VIEW_GAP_MAX = timedelta(days=3)  # khoảng giữa hai lần xem (tối thiểu VIEW_DEDUP_MINUTES)
ENGAGE_DELAY = (timedelta(minutes=5), timedelta(days=2))
WISHLIST_TO_CART_DELAY = (timedelta(minutes=10), timedelta(days=2))
ORDER_DELAY = (timedelta(minutes=10), timedelta(days=3))
COMPLETE_DELAY = (timedelta(days=2), timedelta(days=5))
REVIEW_DELAY = (timedelta(days=1), timedelta(days=7))
SAFETY_MARGIN = timedelta(hours=1)

# ===== Dữ liệu tạo tên, địa chỉ =====
FAMILY_NAMES = (
    "Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng",
    "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý",
)  # fmt: skip
MIDDLE_NAMES = (
    "Văn", "Thị", "Hữu", "Đức", "Minh", "Thanh", "Ngọc", "Quốc", "Thu", "Gia",
    "Hoài", "Bảo", "Khánh", "Phương",
)  # fmt: skip
GIVEN_NAMES = (
    "An", "Anh", "Bình", "Châu", "Dũng", "Giang", "Hà", "Hải", "Hạnh", "Hiếu",
    "Hoa", "Hùng", "Hương", "Khoa", "Lan", "Linh", "Long", "Mai", "Nam", "Nga",
    "Ngân", "Nhung", "Phúc", "Quân", "Quỳnh", "Sơn", "Tâm", "Thảo", "Trang", "Trung",
    "Tú", "Tuấn", "Uyên", "Vy", "Yến",
)  # fmt: skip
STREETS = (
    "Lê Lợi", "Nguyễn Huệ", "Trần Hưng Đạo", "Hai Bà Trưng", "Lý Thường Kiệt",
    "Nguyễn Trãi", "Phan Đình Phùng", "Điện Biên Phủ", "Cách Mạng Tháng Tám", "Láng Hạ",
)  # fmt: skip
DISTRICTS = (
    "Quận Hoàn Kiếm, Hà Nội", "Quận Cầu Giấy, Hà Nội", "Quận Đống Đa, Hà Nội",
    "Quận 1, TP. Hồ Chí Minh", "Quận 3, TP. Hồ Chí Minh", "Quận Bình Thạnh, TP. Hồ Chí Minh",
    "Quận Hải Châu, Đà Nẵng", "Quận Ninh Kiều, Cần Thơ", "TP. Huế, Thừa Thiên Huế",
    "Quận Lê Chân, Hải Phòng",
)  # fmt: skip
REVIEW_COMMENTS = {
    1: ("Không hợp với mình.", "Khá thất vọng."),
    2: ("Nội dung chưa hấp dẫn với mình.", "Đọc hơi khó vào.", "Không như kỳ vọng."),
    3: ("Sách ổn, đọc được.", "Nội dung bình thường.", "Có vài phần hay."),
    4: ("Sách hay, đáng đọc.", "Nội dung cuốn hút.", "Giao hàng nhanh, sách đẹp."),
    5: (
        "Tuyệt vời, rất đáng đọc!",
        "Một trong những cuốn hay nhất mình từng đọc.",
        "Sẽ giới thiệu cho bạn bè.",
    ),
}


class SimulationError(Exception):
    """Không tạo được dữ liệu mô phỏng (thông báo tiếng Việt cho người chạy lệnh)."""


@dataclass
class SimulationResult:
    user_count: int
    # user_id → chỉ số nhóm sở thích; nhóm không lưu vào DB
    user_groups: dict[int, int]
    # Tập sách của từng nhóm (theo chỉ số nhóm)
    group_books: list[set[int]]
    # Trọng số phổ biến của từng sách đang bán
    book_weights: dict[int, float]
    # (user_id, book_id) có kế hoạch mua nhưng đơn rơi vào tương lai: dừng ở bước giỏ
    stopped_at_cart_pairs: set[tuple[int, int]] = field(default_factory=set)
    counts: dict[str, int] = field(default_factory=dict)


@dataclass
class _BookInfo:
    id: int
    title: str
    price: Decimal
    in_stock: bool
    categories: tuple[int, ...]


@dataclass
class _Pair:
    """Hành trình của một cặp (người dùng, sách) qua phễu.

    `views`, `wishlist_at`, `cart_at` đã cắt theo mốc `horizon`. `planned_order_at` và phần
    đánh giá là kế hoạch (trước khi cắt): đơn và đánh giá chỉ tạo khi trước `horizon`.
    """

    book: _BookInfo
    rating_range: tuple[int, int]
    views: list[datetime]
    wishlist_at: datetime | None = None
    cart_at: datetime | None = None
    planned_order_at: datetime | None = None
    rating: int | None = None  # None: không có kế hoạch đánh giá
    review_delay: timedelta | None = None
    comment: str = ""


@dataclass
class _PlannedOrder:
    """Đơn 1–3 cuốn theo kế hoạch; `kept` sai khi đặt hoặc hoàn thành rơi vào tương lai."""

    pairs: list[_Pair]
    created_at: datetime
    completed_at: datetime
    kept: bool


@dataclass
class _UserPlan:
    group: int
    preferred_categories: list[int]
    pairs: list[_Pair]
    orders: list[_PlannedOrder]


# ===== Chọn ngẫu nhiên =====


def _delay(rng: random.Random, bounds: tuple[timedelta, timedelta]) -> timedelta:
    low, high = bounds
    return timedelta(seconds=rng.uniform(low.total_seconds(), high.total_seconds()))


def weighted_sample(rng: random.Random, items: list[int], weights: dict[int, float], k: int):
    """Chọn k phần tử không lặp, xác suất theo trọng số (khóa u^(1/w), Efraimidis–Spirakis)."""
    if k <= 0:
        return []
    keyed = [(rng.random() ** (1.0 / weights[item]), item) for item in items]
    keyed.sort(reverse=True)
    return [item for _, item in keyed[:k]]


def _popularity_weights(rng: random.Random, book_ids: list[int]) -> dict[int, float]:
    """Trọng số phổ biến lệch kiểu Zipf: xáo trộn sách theo seed, hạng r → 1 / r^s."""
    ranked = list(book_ids)
    rng.shuffle(ranked)
    return {book_id: 1.0 / (rank**ZIPF_EXPONENT) for rank, book_id in enumerate(ranked, 1)}


def taste_group_size_limit(book_count: int) -> int:
    """Kích thước tối đa tập sách mỗi nhóm khi ít sách (mỗi sách thuộc ≤ 2 nhóm)."""
    return math.floor(
        TASTE_GROUP_MAX_PER_BOOK * book_count / TASTE_GROUP_COUNT * TASTE_GROUP_CAPACITY_RATIO
    )


def _build_taste_groups(rng: random.Random, books: list[_BookInfo]) -> list[set[int]]:
    """Tạo tập sách của từng nhóm: chọn đều, mỗi sách ≤ 2 nhóm, trải trên ≥ 4 thể loại.

    Mọi vòng lặp duyệt danh sách hữu hạn: hết ứng viên thì nhận tập nhỏ hơn, không lặp vô hạn.
    """
    limit = taste_group_size_limit(len(books))
    category_ids = sorted({c for book in books for c in book.categories})
    min_categories = min(TASTE_GROUP_MIN_CATEGORIES, len(category_ids))
    usage: Counter[int] = Counter()
    groups: list[set[int]] = []
    for _ in range(TASTE_GROUP_COUNT):
        size = min(rng.randint(*TASTE_GROUP_BOOKS_RANGE), limit)
        candidates = [b for b in books if usage[b.id] < TASTE_GROUP_MAX_PER_BOOK]
        rng.shuffle(candidates)
        chosen: list[_BookInfo] = []
        covered: set[int] = set()
        # Bước 1: lấy mỗi thể loại một sách cho tới khi đủ số thể loại tối thiểu
        shuffled_categories = list(category_ids)
        rng.shuffle(shuffled_categories)
        for category_id in shuffled_categories:
            if len(covered) >= min_categories or len(chosen) >= size:
                break
            if category_id in covered:
                continue
            for book in candidates:
                if category_id in book.categories and book not in chosen:
                    chosen.append(book)
                    covered.update(book.categories)
                    break
        # Bước 2: bổ sung đều từ các ứng viên còn lại
        for book in candidates:
            if len(chosen) >= size:
                break
            if book not in chosen:
                chosen.append(book)
        for book in chosen:
            usage[book.id] += 1
        groups.append({book.id for book in chosen})
    return groups


def _view_count(rng: random.Random) -> int:
    roll = rng.random()
    cumulative = 0.0
    for count, probability in VIEW_COUNT_DISTRIBUTION:
        cumulative += probability
        if roll < cumulative:
            return count
    return VIEW_COUNT_DISTRIBUTION[-1][0]


# ===== Tạo dữ liệu =====


def _load_books() -> tuple[list[_BookInfo], dict[int, list[int]]]:
    categories_of: dict[int, list[int]] = defaultdict(list)
    for book_id, category_id in (
        BookCategory.objects.filter(book__is_active=True)
        .order_by("book_id", "category_id")
        .values_list("book_id", "category_id")
    ):
        categories_of[book_id].append(category_id)
    books = [
        _BookInfo(
            id=row["id"],
            title=row["title"],
            price=row["price"],
            in_stock=row["stock"] >= 1,
            categories=tuple(categories_of.get(row["id"], ())),
        )
        for row in Book.objects.filter(is_active=True)
        .order_by("id")
        .values("id", "title", "price", "stock")
    ]
    books_by_category: dict[int, list[int]] = defaultdict(list)
    for book in books:
        for category_id in book.categories:
            books_by_category[category_id].append(book.id)
    return books, books_by_category


def _choose_books(
    rng: random.Random,
    all_ids: list[int],
    preferred_pool: set[int],
    group_pool: list[int],
    weights: dict[int, float],
) -> list[int]:
    """Chọn sách khác nhau cho một người: phần của nhóm (đều) + phần theo thể loại (Zipf)."""
    total = min(rng.randint(*BOOKS_PER_USER_RANGE), len(all_ids))
    from_group = min(round(total * TASTE_GROUP_SHARE), len(group_pool))
    chosen = rng.sample(group_pool, from_group)
    taken = set(chosen)

    rest = total - from_group
    want_preferred = round(rest * PREFERRED_CATEGORY_SHARE)
    preferred = [b for b in all_ids if b in preferred_pool and b not in taken]
    picked = weighted_sample(rng, preferred, weights, want_preferred)
    chosen += picked
    taken.update(picked)

    # Phần còn lại lấy ngoài thể loại yêu thích; thiếu thì lấy bất kỳ sách nào còn lại
    others = [b for b in all_ids if b not in preferred_pool and b not in taken]
    picked = weighted_sample(rng, others, weights, total - len(chosen))
    chosen += picked
    taken.update(picked)
    if len(chosen) < total:
        remaining = [b for b in all_ids if b not in taken]
        chosen += weighted_sample(rng, remaining, weights, total - len(chosen))
    return chosen


def _plan_pair(
    rng: random.Random, book: _BookInfo, rating_range, joined: datetime, horizon: datetime
) -> _Pair:
    """Lập hành trình của một cặp rồi cắt theo `horizon` (04-goi-y.md mục 10).

    Rút trước mọi giá trị ngẫu nhiên (cờ phễu, vị trí lượt xem đầu, khoảng cách các lượt xem,
    độ trễ, số sao, bình luận) rồi mới đặt thời gian, nên số lần gọi `rng` không phụ thuộc
    `now`. Lượt xem đầu rải đều trong [joined, horizon], không phụ thuộc độ sâu phễu.
    """
    rates = FUNNEL_RATES[rating_range]
    engaged = rng.random() < rates.engage
    wishlist = engaged and (not book.in_stock or rng.random() < WISHLIST_SHARE)
    purchased = engaged and book.in_stock and rng.random() < rates.purchase
    reviewed = purchased and rng.random() < rates.review

    position = rng.random()
    min_gap = timedelta(minutes=settings.RECOMMENDER["VIEW_DEDUP_MINUTES"])
    gaps = [_delay(rng, (min_gap, VIEW_GAP_MAX)) for _ in range(_view_count(rng) - 1)]
    engage_delay = _delay(rng, ENGAGE_DELAY) if engaged else None
    # Luồng thật: sách trong danh sách yêu thích phải thêm vào giỏ rồi mới đặt hàng
    cart_delay = _delay(rng, WISHLIST_TO_CART_DELAY) if wishlist and purchased else None
    order_delay = _delay(rng, ORDER_DELAY) if purchased else None
    pair = _Pair(book=book, rating_range=rating_range, views=[])
    if reviewed:
        pair.rating = rng.randint(*rating_range)
        pair.review_delay = _delay(rng, REVIEW_DELAY)
        if rng.random() >= REVIEW_EMPTY_COMMENT_RATE:
            pair.comment = rng.choice(REVIEW_COMMENTS[pair.rating])

    first_view = joined + (horizon - joined) * position
    pair.views = [first_view]
    for gap in gaps:
        viewed_at = pair.views[-1] + gap
        if viewed_at >= horizon:
            break  # các lượt xem lặp sau đó còn muộn hơn
        pair.views.append(viewed_at)
    if not engaged:
        return pair

    engaged_at = first_view + engage_delay
    cart_at = None if wishlist else engaged_at
    if wishlist and cart_delay is not None:
        cart_at = engaged_at + cart_delay
    if purchased:
        # Kế hoạch (trước khi cắt): mọi cặp có kế hoạch mua đều được gom đơn
        pair.planned_order_at = cart_at + order_delay
    if engaged_at >= horizon:
        return pair  # dừng ở bước xem
    if wishlist:
        pair.wishlist_at = engaged_at
    if cart_at is not None and cart_at < horizon:
        pair.cart_at = cart_at
    return pair


def _plan_orders(rng: random.Random, pairs: list[_Pair], horizon: datetime) -> list[_PlannedOrder]:
    """Gom mọi cặp có kế hoạch mua thành đơn 1–3 cuốn theo thời gian.

    Rút kích thước đơn và độ trễ hoàn thành trước, rồi mới quyết định giữ hay bỏ: đơn chỉ giữ
    khi lúc đặt (cuốn muộn nhất) và lúc hoàn thành đều trước `horizon`. Bỏ cả đơn (mọi cuốn dừng
    ở bước giỏ) để giữ quy tắc đơn 1–3 cuốn và "sách đã mua không còn trong giỏ".
    """
    bought = sorted(
        (p for p in pairs if p.planned_order_at), key=lambda p: (p.planned_order_at, p.book.id)
    )
    orders = []
    while bought:
        size = rng.randint(*ORDER_SIZE_RANGE)
        chunk, bought = bought[:size], bought[size:]
        created_at = max(p.planned_order_at for p in chunk)
        completed_at = created_at + _delay(rng, COMPLETE_DELAY)
        # Lúc đặt sau mọi bước giỏ của đơn nên giữ đơn thì mọi cuốn đều đã vào giỏ
        kept = completed_at < horizon
        orders.append(_PlannedOrder(chunk, created_at, completed_at, kept))
    return orders


def _plan_user(
    rng: random.Random,
    joined: datetime,
    horizon: datetime,
    *,
    book_by_id: dict[int, _BookInfo],
    books_by_category: dict[int, list[int]],
    group_books: list[set[int]],
    weights: dict[int, float],
) -> _UserPlan:
    """Lập toàn bộ hành vi của một người (không đụng DB): nhóm, thể loại quan tâm, cặp, đơn."""
    all_ids = list(book_by_id)
    category_ids = sorted(books_by_category)
    group = rng.randrange(TASTE_GROUP_COUNT)
    preferred_count = min(rng.randint(*PREFERRED_CATEGORIES_RANGE), len(category_ids))
    preferred_categories = sorted(rng.sample(category_ids, preferred_count))
    preferred_pool = {b for c in preferred_categories for b in books_by_category[c]}
    group_pool = sorted(group_books[group])

    pairs: list[_Pair] = []
    for book_id in _choose_books(rng, all_ids, preferred_pool, group_pool, weights):
        if book_id in group_books[group]:
            rating_range = RATING_GROUP
        elif book_id in preferred_pool:
            rating_range = RATING_PREFERRED
        else:
            rating_range = RATING_OTHER
        pairs.append(_plan_pair(rng, book_by_id[book_id], rating_range, joined, horizon))
    orders = _plan_orders(rng, pairs, horizon)
    return _UserPlan(group, preferred_categories, pairs, orders)


def _reserve_order_ids(count: int) -> list[int]:
    """Lấy trước id cho các đơn từ sequence để sinh `code` trước khi INSERT hàng loạt."""
    if count == 0:
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT nextval(pg_get_serial_sequence('orders', 'id')) FROM generate_series(1, %s)",
            [count],
        )
        return sorted(row[0] for row in cursor.fetchall())


def _make_users(rng: random.Random, count: int, password_hash: str, now: datetime):
    users = []
    for index in range(1, count + 1):
        full_name = " ".join(
            (rng.choice(FAMILY_NAMES), rng.choice(MIDDLE_NAMES), rng.choice(GIVEN_NAMES))
        )
        joined = now - timedelta(
            seconds=rng.uniform(JOIN_LATEST_DAYS * 86400, HISTORY_DAYS * 86400)
        )
        users.append(
            User(
                # bulk_create không qua save(): email đã viết sẵn chữ thường
                email=EMAIL_TEMPLATE.format(index=index),
                password=password_hash,
                full_name=full_name,
                phone="09" + "".join(str(rng.randint(0, 9)) for _ in range(8)),
                address=f"{rng.randint(1, 300)} {rng.choice(STREETS)}, {rng.choice(DISTRICTS)}",
                role=User.Role.CUSTOMER,
                is_active=True,
                is_simulated=True,
                date_joined=joined,
            )
        )
    return users


@transaction.atomic
def generate_simulated_data(
    *,
    password: str,
    user_count: int = DEFAULT_USER_COUNT,
    seed: int = DEFAULT_SEED,
    now: datetime | None = None,
) -> SimulationResult:
    """Tạo khách hàng giả và hành vi theo phễu trong một transaction (04-goi-y.md mục 10)."""
    if not password:
        raise SimulationError("Thiếu biến môi trường SIMULATED_USER_PASSWORD.")
    if user_count < 1:
        raise SimulationError("Số người dùng giả phải lớn hơn 0.")
    if User.objects.filter(is_simulated=True).exists():
        raise SimulationError("Đã có dữ liệu mô phỏng, chạy clear_simulated_data trước.")
    emails = [EMAIL_TEMPLATE.format(index=i) for i in range(1, user_count + 1)]
    taken = sorted(User.objects.filter(email__in=emails).values_list("email", flat=True))
    if taken:
        raise SimulationError("Email người dùng giả trùng tài khoản đã có: " + ", ".join(taken))
    books, books_by_category = _load_books()
    if not books:
        raise SimulationError("Không có sách đang bán để tạo dữ liệu mô phỏng.")

    rng = random.Random(seed)
    now = now or timezone.now()
    horizon = now - SAFETY_MARGIN
    book_by_id = {book.id: book for book in books}
    weights = _popularity_weights(rng, list(book_by_id))
    group_books = _build_taste_groups(rng, books)

    # Băm mật khẩu một lần, dùng chung cho mọi người dùng giả (PBKDF2 chậm có chủ đích)
    users = User.objects.bulk_create(
        _make_users(rng, user_count, make_password(password), now), batch_size=1000
    )

    preferences: list[UserPreferredCategory] = []
    interactions: list[UserInteraction] = []
    wishlists: list[Wishlist] = []
    cart_items: list[CartItem] = []
    orders: list[Order] = []
    order_books: list[tuple[Order, list[_Pair]]] = []
    user_groups: dict[int, int] = {}
    stopped_at_cart: set[tuple[int, int]] = set()

    def interaction(user, book_id, kind, at, value=None):
        interactions.append(
            UserInteraction(
                user=user,
                book_id=book_id,
                type=kind,
                value=value,
                created_at=at,
                is_simulated=True,
            )
        )

    for user in users:
        plan = _plan_user(
            rng,
            user.date_joined,
            horizon,
            book_by_id=book_by_id,
            books_by_category=books_by_category,
            group_books=group_books,
            weights=weights,
        )
        user_groups[user.id] = plan.group
        preferences += [
            UserPreferredCategory(user=user, category_id=c, created_at=user.date_joined)
            for c in plan.preferred_categories
        ]
        ordered = {id(p) for o in plan.orders if o.kept for p in o.pairs}

        for pair in plan.pairs:
            book_id = pair.book.id
            for viewed_at in pair.views:
                interaction(user, book_id, UserInteraction.Type.VIEW, viewed_at)
            if pair.wishlist_at:
                interaction(user, book_id, UserInteraction.Type.WISHLIST, pair.wishlist_at)
                wishlists.append(Wishlist(user=user, book_id=book_id, created_at=pair.wishlist_at))
            if pair.cart_at:
                interaction(user, book_id, UserInteraction.Type.CART, pair.cart_at)
                if id(pair) not in ordered:
                    # Sách đã mua thì không còn trong giỏ (đặt hàng xóa giỏ)
                    cart_items.append(
                        CartItem(user=user, book_id=book_id, quantity=1, added_at=pair.cart_at)
                    )
                    if pair.planned_order_at:
                        stopped_at_cart.add((user.id, book_id))

        for planned in plan.orders:
            if not planned.kept:
                continue  # đơn rơi vào tương lai: mọi cuốn dừng ở bước giỏ
            subtotal = sum(p.book.price for p in planned.pairs)
            shipping_fee = settings.SHIPPING_FEE
            order = Order(
                user=user,
                recipient_name=user.full_name,
                recipient_phone=user.phone,
                shipping_address=user.address,
                subtotal=subtotal,
                shipping_fee=shipping_fee,
                total_amount=subtotal + shipping_fee,
                payment_method=Order.PaymentMethod.COD,
                status=Order.Status.COMPLETED,
                created_at=planned.created_at,
                completed_at=planned.completed_at,
            )
            orders.append(order)
            order_books.append((order, planned.pairs))

    # Id đơn tăng dần theo thời gian đặt; mã đơn sinh như đơn thật
    orders.sort(key=lambda o: (o.created_at, o.user_id))
    for order, order_id in zip(orders, _reserve_order_ids(len(orders)), strict=True):
        order.id = order_id
        order.code = format_order_code(order_id, order.created_at)

    order_items: list[OrderItem] = []
    reviews: list[Review] = []
    for order, chunk in order_books:
        for pair in chunk:
            book = pair.book
            order_items.append(
                OrderItem(
                    order=order,
                    book_id=book.id,
                    book_title=book.title,
                    unit_price=book.price,
                    quantity=1,
                )
            )
            interaction(order.user, book.id, UserInteraction.Type.PURCHASE, order.created_at)
            if pair.rating is None:
                continue
            reviewed_at = order.completed_at + pair.review_delay
            if reviewed_at >= horizon:
                continue  # chưa tới lúc đánh giá
            reviews.append(
                Review(
                    user=order.user,
                    book_id=book.id,
                    rating=pair.rating,
                    comment=pair.comment,
                    is_visible=True,
                    created_at=reviewed_at,
                )
            )
            interaction(order.user, book.id, UserInteraction.Type.RATING, reviewed_at, pair.rating)

    UserPreferredCategory.objects.bulk_create(preferences, batch_size=1000)
    Wishlist.objects.bulk_create(wishlists, batch_size=1000)
    CartItem.objects.bulk_create(cart_items, batch_size=1000)
    Order.objects.bulk_create(orders, batch_size=1000)
    OrderItem.objects.bulk_create(order_items, batch_size=1000)
    Review.objects.bulk_create(reviews, batch_size=1000)
    UserInteraction.objects.bulk_create(interactions, batch_size=1000)

    # auto_now gán giờ hiện tại khi INSERT; đặt lại theo thời gian mô phỏng
    simulated_orders = Order.objects.filter(user__is_simulated=True)
    simulated_orders.update(updated_at=F("completed_at"))
    Review.objects.filter(user__is_simulated=True).update(updated_at=F("created_at"))

    recalculate_all_book_stats()
    return SimulationResult(
        user_count=len(users),
        user_groups=user_groups,
        group_books=group_books,
        book_weights=weights,
        stopped_at_cart_pairs=stopped_at_cart,
        counts={
            "users": len(users),
            "user_preferred_categories": len(preferences),
            "user_interactions": len(interactions),
            "wishlists": len(wishlists),
            "cart_items": len(cart_items),
            "orders": len(orders),
            "order_items": len(order_items),
            "reviews": len(reviews),
        },
    )


# ===== Xóa dữ liệu =====

# Đơn đã trừ tồn kho nhưng chưa kết thúc (chỉ có khi đăng nhập tài khoản giả và đặt hàng thật)
_OPEN_STATUSES = (Order.Status.PENDING, Order.Status.CONFIRMED, Order.Status.SHIPPING)


def clear_simulated_data() -> dict[str, int]:
    """Xóa dữ liệu của người dùng `is_simulated = TRUE`, đúng thứ tự 04-goi-y.md mục 10.

    Lọc theo người dùng (không theo cờ `user_interactions.is_simulated`) để xóa cả hành vi
    người dùng giả tạo qua website. Đơn chưa kết thúc được hoàn tồn kho trước khi xóa.
    Mô hình SVD đang dùng chứa người dùng mô phỏng nên bị ngừng dùng (B19); trong lúc xóa giữ
    khóa huấn luyện SVD, đang huấn luyện SVD thì ném `training.TrainingRunningError`.
    Trả về số dòng đã xóa từng bảng, kèm `restocked_books`, `disabled_svd_models` (rỗng nếu
    không có dữ liệu mô phỏng).
    """
    training.acquire_locks([training.SVD])
    try:
        return _clear_simulated_data()
    finally:
        training.release_lock(training.SVD, training.LOCK_PLACEHOLDER)


@transaction.atomic
def _clear_simulated_data() -> dict[str, int]:
    # Thứ tự khóa users → orders → books như các nghiệp vụ khác
    user_ids = list(
        User.objects.select_for_update()
        .filter(is_simulated=True)
        .order_by("id")
        .values_list("id", flat=True)
    )
    if not user_ids:
        return {}

    open_orders = Order.objects.select_for_update().filter(
        user_id__in=user_ids, status__in=_OPEN_STATUSES
    )
    restock = dict(
        OrderItem.objects.filter(order__in=open_orders)
        .values("book_id")
        .annotate(total=Sum("quantity"))
        .values_list("book_id", "total")
    )
    book_ids = sorted(restock)
    list(Book.objects.select_for_update().filter(pk__in=book_ids).order_by("id"))
    for book_id in book_ids:
        # update() không chạm updated_at (cột báo nội dung sách thay đổi cho TF-IDF)
        Book.objects.filter(pk=book_id).update(stock=F("stock") + restock[book_id])

    by_user = {"user_id__in": user_ids}
    deleted = {
        "user_interactions": UserInteraction.objects.filter(**by_user).delete()[0],
        "reviews": Review.objects.filter(**by_user).delete()[0],
        "order_items": OrderItem.objects.filter(order__user_id__in=user_ids).delete()[0],
        "orders": Order.objects.filter(**by_user).delete()[0],
        "cart_items": CartItem.objects.filter(**by_user).delete()[0],
        "wishlists": Wishlist.objects.filter(**by_user).delete()[0],
        "user_preferred_categories": UserPreferredCategory.objects.filter(**by_user).delete()[0],
        "search_logs": SearchLog.objects.filter(**by_user).delete()[0],
    }
    deleted["users"] = User.objects.filter(pk__in=user_ids).delete()[1].get(User._meta.label, 0)
    deleted["restocked_books"] = len(book_ids)
    deleted["disabled_svd_models"] = training.invalidate_svd_model()

    recalculate_all_book_stats()
    keys = [user_home_cache_key(user_id) for user_id in user_ids]
    transaction.on_commit(lambda: cache.delete_many(keys))
    return deleted


# ===== Thống kê =====


def _matrix(user_filter: dict) -> tuple[int, int]:
    """(số người có tương tác, số cặp người dùng – sách khác nhau) trên sách đang bán."""
    pairs = (
        UserInteraction.objects.filter(book__is_active=True, **user_filter)
        .values("user_id", "book_id")
        .distinct()
    )
    return pairs.values("user_id").distinct().count(), pairs.count()


def simulation_stats(result: SimulationResult | None = None, *, extremes: int = 10) -> dict:
    """Số liệu dữ liệu mô phỏng cho báo cáo: tương tác, đơn, đánh giá, mật độ ma trận."""
    simulated = {"user__is_simulated": True}
    customers = {"user__role": User.Role.CUSTOMER, "user__is_active": True}
    active_books = Book.objects.filter(is_active=True).count()

    def density(users: int, pairs: int) -> float:
        return pairs / (users * active_books) if users and active_books else 0.0

    sim_users, sim_pairs = _matrix(simulated)
    all_users, all_pairs = _matrix(customers)

    per_book = dict(
        UserInteraction.objects.filter(book__is_active=True, **simulated)
        .values("book_id")
        .annotate(users=Count("user_id", distinct=True))
        .values_list("book_id", "users")
    )
    titles = dict(Book.objects.filter(is_active=True).values_list("id", "title"))
    ranking = sorted(titles, key=lambda b: (-per_book.get(b, 0), b))
    stats = {
        "simulated_users": User.objects.filter(is_simulated=True).count(),
        "interactions_by_type": dict(
            UserInteraction.objects.filter(**simulated)
            .values("type")
            .annotate(n=Count("id"))
            .order_by("type")
            .values_list("type", "n")
        ),
        "orders": Order.objects.filter(**simulated).count(),
        "order_items": OrderItem.objects.filter(order__user__is_simulated=True).count(),
        "reviews": Review.objects.filter(**simulated).count(),
        "wishlists": Wishlist.objects.filter(**simulated).count(),
        "cart_items": CartItem.objects.filter(**simulated).count(),
        "active_books": active_books,
        "simulated_matrix": {
            "users": sim_users,
            "pairs": sim_pairs,
            "books_per_user": sim_pairs / sim_users if sim_users else 0.0,
            "density": density(sim_users, sim_pairs),
        },
        "all_customers_matrix": {
            "users": all_users,
            "pairs": all_pairs,
            "density": density(all_users, all_pairs),
        },
        "top_books": [(titles[b], per_book.get(b, 0)) for b in ranking[:extremes]],
        "bottom_books": [(titles[b], per_book.get(b, 0)) for b in ranking[-extremes:]],
        "books_without_interactions": sum(1 for b in titles if not per_book.get(b)),
    }
    if result is not None:
        sizes = Counter(result.user_groups.values())
        stats["taste_groups"] = [
            {"group": g + 1, "users": sizes.get(g, 0), "books": len(books)}
            for g, books in enumerate(result.group_books)
        ]
    return stats
