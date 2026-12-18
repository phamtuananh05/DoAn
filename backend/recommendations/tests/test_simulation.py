"""Dữ liệu mô phỏng: generate_simulated_data, clear_simulated_data (B13, 04-goi-y.md mục 10)."""

import ast
import itertools
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from accounts.models import User, UserPreferredCategory
from catalog.factories import BookFactory, CategoryFactory
from catalog.models import Book
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order, OrderItem
from orders.services import format_order_code
from recommendations.services import user_home_cache_key
from recommendations.simulation import (
    COMPLETE_DELAY,
    ENGAGE_DELAY,
    FUNNEL_RATES,
    HISTORY_DAYS,
    ORDER_DELAY,
    RATING_GROUP,
    RATING_OTHER,
    RATING_PREFERRED,
    REVIEW_DELAY,
    SAFETY_MARGIN,
    TASTE_GROUP_BOOKS_RANGE,
    TASTE_GROUP_COUNT,
    TASTE_GROUP_MAX_PER_BOOK,
    WISHLIST_TO_CART_DELAY,
    SimulationError,
    clear_simulated_data,
    generate_simulated_data,
    simulation_stats,
    taste_group_size_limit,
)
from reviews.factories import ReviewFactory
from reviews.models import Review
from search.factories import SearchLogFactory
from search.models import SearchLog
from shopping.factories import CartItemFactory, WishlistFactory
from shopping.models import CartItem, Wishlist

pytestmark = pytest.mark.django_db

PASSWORD = "MatKhauGia@123"
T = UserInteraction.Type
BACKEND_DIR = Path(__file__).resolve().parents[2]


# ===== Dữ liệu test =====


def make_catalog(book_count: int, category_count: int, *, hidden: int = 1, sold_out: int = 1):
    """Sách thuộc nhiều thể loại (sách thứ i thuộc thể loại i % n, một số thuộc thêm i+1)."""
    categories = [CategoryFactory() for _ in range(category_count)]
    books = []
    for i in range(book_count):
        cats = [categories[i % category_count]]
        if i % 3 == 0 and category_count > 1:
            cats.append(categories[(i + 1) % category_count])
        books.append(BookFactory(categories=cats, stock=20, price=50000 + 1000 * i))
    for book in books[:hidden]:
        Book.objects.filter(pk=book.pk).update(is_active=False)
    for book in books[hidden : hidden + sold_out]:
        Book.objects.filter(pk=book.pk).update(stock=0)
    return categories, books


@pytest.fixture
def catalog():
    return make_catalog(30, 4)


@pytest.fixture
def real_customer(catalog):
    """Khách hàng thật có đơn completed, đơn pending, đánh giá, giỏ, yêu thích, tìm kiếm."""
    _, books = catalog
    user = UserFactory(email="that@example.com")
    done = OrderFactory(user=user, status=Order.Status.COMPLETED, completed_at=timezone.now())
    OrderItemFactory(order=done, book=books[5], quantity=2)
    pending = OrderFactory(user=user, status=Order.Status.PENDING)
    OrderItemFactory(order=pending, book=books[6], quantity=1)
    ReviewFactory(user=user, book=books[5], rating=2)
    CartItemFactory(user=user, book=books[7])
    WishlistFactory(user=user, book=books[8])
    UserInteractionFactory(user=user, book=books[5], type=T.PURCHASE)
    UserInteractionFactory(user=user, book=books[5], type=T.RATING, value=2)
    SearchLogFactory(user=user)
    UserPreferredCategory.objects.create(user=user, category=catalog[0][0])
    return user


@pytest.fixture
def sim_password(monkeypatch):
    monkeypatch.setenv("SIMULATED_USER_PASSWORD", PASSWORD)


def run_generate(**options) -> str:
    out = StringIO()
    call_command("generate_simulated_data", stdout=out, **options)
    return out.getvalue()


def run_clear() -> str:
    out = StringIO()
    call_command("clear_simulated_data", stdout=out)
    return out.getvalue()


def sim_users():
    return User.objects.filter(is_simulated=True).order_by("id")


def pairs_of(kind):
    return set(
        UserInteraction.objects.filter(user__is_simulated=True, type=kind).values_list(
            "user_id", "book_id"
        )
    )


def book_sets() -> dict[int, set[int]]:
    sets = defaultdict(set)
    for user_id, book_id in UserInteraction.objects.filter(
        user__is_simulated=True, type=T.VIEW
    ).values_list("user_id", "book_id"):
        sets[user_id].add(book_id)
    return sets


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


# ===== Người dùng =====


def test_creates_users_who_can_log_in(catalog, sim_password):
    output = run_generate(users=20)

    users = list(sim_users())
    assert len(users) == 20
    assert [u.email for u in users] == [f"sim{i:03d}@sim.local" for i in range(1, 21)]
    assert all(u.role == User.Role.CUSTOMER and u.is_active for u in users)
    assert all(u.full_name and u.phone.startswith("09") and u.address for u in users)
    assert "mật độ" in output

    client = APIClient()
    response = client.post("/api/auth/login", {"email": "sim007@sim.local", "password": PASSWORD})
    assert response.status_code == 200
    wrong = client.post("/api/auth/login", {"email": "sim007@sim.local", "password": "sai"})
    assert wrong.status_code == 401


def test_preferences_and_books_per_user(catalog, sim_password):
    run_generate(users=20)
    active = Book.objects.filter(is_active=True).count()

    prefs = dict(
        UserPreferredCategory.objects.filter(user__is_simulated=True)
        .values("user_id")
        .annotate(n=Count("id"))
        .values_list("user_id", "n")
    )
    assert len(prefs) == 20
    assert all(1 <= n <= 3 for n in prefs.values())

    sets = book_sets()
    assert len(sets) == 20
    # Ít sách: giới hạn trên là số sách đang bán
    assert all(min(10, active) <= len(books) <= min(60, active) for books in sets.values())
    assert all(
        UserInteraction.objects.filter(user__is_simulated=True).values_list(
            "is_simulated", flat=True
        )
    )


# ===== Nhất quán nghiệp vụ =====


def test_funnel_is_consistent_with_business_data(catalog, sim_password):
    run_generate(users=20)
    completed_items = set(
        OrderItem.objects.filter(
            order__user__is_simulated=True, order__status=Order.Status.COMPLETED
        ).values_list("order__user_id", "book_id")
    )
    reviews = {
        (r.user_id, r.book_id): r.rating for r in Review.objects.filter(user__is_simulated=True)
    }
    ratings = {
        (i.user_id, i.book_id): i.value
        for i in UserInteraction.objects.filter(user__is_simulated=True, type=T.RATING)
    }
    views = pairs_of(T.VIEW)

    assert pairs_of(T.PURCHASE) == completed_items and completed_items
    assert ratings == reviews and reviews
    assert set(reviews) <= completed_items  # BR11
    assert all(Review.objects.filter(user__is_simulated=True).values_list("is_visible", flat=True))

    wishlists = set(
        Wishlist.objects.filter(user__is_simulated=True).values_list("user_id", "book_id")
    )
    carts = set(CartItem.objects.filter(user__is_simulated=True).values_list("user_id", "book_id"))
    assert wishlists == pairs_of(T.WISHLIST)
    assert carts <= pairs_of(T.CART)
    # Sách đã mua không còn trong giỏ; mua thì phải thêm giỏ trước
    assert not carts & completed_items
    assert completed_items <= pairs_of(T.CART)
    # Mọi cặp có hành vi đều đã xem
    for kind in (T.WISHLIST, T.CART, T.PURCHASE, T.RATING):
        assert pairs_of(kind) <= views
    # Mỗi cặp tối đa một dòng purchase / rating / wishlist / cart
    for kind in (T.PURCHASE, T.RATING, T.WISHLIST, T.CART):
        duplicated = (
            UserInteraction.objects.filter(user__is_simulated=True, type=kind)
            .values("user_id", "book_id")
            .annotate(n=Count("id"))
            .filter(n__gt=1)
        )
        assert not duplicated.exists()


def test_orders_are_completed_with_snapshot(catalog, sim_password):
    run_generate(users=20)
    orders = list(Order.objects.filter(user__is_simulated=True).select_related("user"))
    assert orders
    for order in orders:
        items = list(order.items.select_related("book"))
        assert 1 <= len(items) <= 3
        assert order.status == Order.Status.COMPLETED
        assert order.completed_at > order.created_at
        assert order.updated_at == order.completed_at
        assert order.code == format_order_code(order.id, order.created_at)
        assert order.shipping_fee == settings.SHIPPING_FEE
        assert order.subtotal == sum(i.unit_price * i.quantity for i in items)
        assert order.total_amount == order.subtotal + order.shipping_fee
        assert order.payment_method == Order.PaymentMethod.COD
        assert (order.recipient_name, order.recipient_phone, order.shipping_address) == (
            order.user.full_name,
            order.user.phone,
            order.user.address,
        )
        for item in items:
            assert (item.book_title, item.unit_price, item.quantity) == (
                item.book.title,
                item.book.price,
                1,
            )


def test_skips_hidden_and_sold_out_books(catalog, sim_password):
    _, books = catalog
    hidden, sold_out = books[0], books[1]
    run_generate(users=20)

    assert not UserInteraction.objects.filter(user__is_simulated=True, book=hidden).exists()
    assert not Review.objects.filter(book=hidden).exists()
    assert not UserInteraction.objects.filter(
        user__is_simulated=True, book=sold_out, type__in=[T.CART, T.PURCHASE]
    ).exists()
    assert not CartItem.objects.filter(book=sold_out).exists()


def test_stock_unchanged_and_stats_recalculated(catalog, real_customer, sim_password):
    stock_before = dict(Book.objects.values_list("id", "stock"))
    run_generate(users=20)

    assert dict(Book.objects.values_list("id", "stock")) == stock_before
    for book in Book.objects.all():
        sold = (
            OrderItem.objects.filter(book=book, order__status=Order.Status.COMPLETED).aggregate(
                s=Sum("quantity")
            )["s"]
            or 0
        )
        visible = list(
            Review.objects.filter(book=book, is_visible=True).values_list("rating", flat=True)
        )
        assert book.sold_count == sold
        assert book.rating_count == len(visible)
        if visible:
            expected = (Decimal(sum(visible)) / len(visible)).quantize(
                Decimal("0.1"), "ROUND_HALF_UP"
            )
            assert book.avg_rating == expected


def test_timeline_follows_funnel(catalog, sim_password):
    before = timezone.now()
    run_generate(users=20)
    after = timezone.now()
    start = before - timedelta(days=HISTORY_DAYS)
    min_gap = timedelta(minutes=settings.RECOMMENDER["VIEW_DEDUP_MINUTES"])

    joined = dict(sim_users().values_list("id", "date_joined"))
    assert all(start <= j <= after for j in joined.values())

    times = defaultdict(lambda: defaultdict(list))
    for i in UserInteraction.objects.filter(user__is_simulated=True):
        assert start <= i.created_at <= after
        times[(i.user_id, i.book_id)][i.type].append(i.created_at)

    completed = {}
    for item in OrderItem.objects.filter(order__user__is_simulated=True).select_related("order"):
        completed[(item.order.user_id, item.book_id)] = item.order
        assert item.order.completed_at <= after

    for (user_id, book_id), by_type in times.items():
        views = sorted(by_type[T.VIEW])
        assert views[0] >= joined[user_id]
        assert all(b - a >= min_gap for a, b in itertools.pairwise(views))
        for kind in (T.WISHLIST, T.CART):
            if by_type[kind]:
                assert by_type[kind][0] > views[0]
        if by_type[T.WISHLIST] and by_type[T.CART]:
            assert by_type[T.CART][0] > by_type[T.WISHLIST][0]
        if by_type[T.PURCHASE]:
            order = completed[(user_id, book_id)]
            assert by_type[T.PURCHASE][0] == order.created_at
            assert order.created_at >= by_type[T.CART][0]
        if by_type[T.RATING]:
            assert by_type[T.RATING][0] > completed[(user_id, book_id)].completed_at

    for review in Review.objects.filter(user__is_simulated=True):
        assert review.updated_at == review.created_at
        assert review.created_at <= after


# ===== Seed cố định =====


def snapshot():
    email = dict(sim_users().values_list("id", "email"))
    return {
        "users": sorted(sim_users().values_list("email", "full_name", "phone", "date_joined")),
        "interactions": sorted(
            (email[i.user_id], i.book_id, i.type, i.value, i.created_at)
            for i in UserInteraction.objects.filter(user__is_simulated=True)
        ),
        "orders": sorted(
            (email[o.user_id], o.created_at, o.completed_at, o.total_amount)
            for o in Order.objects.filter(user__is_simulated=True)
        ),
        "reviews": sorted(
            (email[r.user_id], r.book_id, r.rating, r.comment, r.created_at)
            for r in Review.objects.filter(user__is_simulated=True)
        ),
        "carts": sorted(
            (email[c.user_id], c.book_id) for c in CartItem.objects.filter(user__is_simulated=True)
        ),
    }


def test_same_seed_reproduces_same_data(catalog):
    now = timezone.now()
    first = generate_simulated_data(password=PASSWORD, user_count=15, seed=7, now=now)
    data = snapshot()
    clear_simulated_data()
    second = generate_simulated_data(password=PASSWORD, user_count=15, seed=7, now=now)

    assert snapshot() == data
    assert first.group_books == second.group_books
    assert first.book_weights == second.book_weights

    clear_simulated_data()
    generate_simulated_data(password=PASSWORD, user_count=15, seed=8, now=now)
    assert snapshot() != data


# ===== Nhóm sở thích khi ít sách =====


def test_few_books_groups_respect_limits(catalog):
    active = Book.objects.filter(is_active=True).count()
    result = generate_simulated_data(password=PASSWORD, user_count=10, seed=1)

    limit = taste_group_size_limit(active)
    assert limit < TASTE_GROUP_BOOKS_RANGE[0]  # 28 sách → giới hạn 5
    assert len(result.group_books) == TASTE_GROUP_COUNT
    assert all(len(group) == limit for group in result.group_books)
    usage = defaultdict(int)
    for group in result.group_books:
        for book_id in group:
            usage[book_id] += 1
    assert max(usage.values()) <= TASTE_GROUP_MAX_PER_BOOK


def test_only_two_categories_does_not_fail():
    make_catalog(12, 2, hidden=0, sold_out=0)
    result = generate_simulated_data(password=PASSWORD, user_count=5, seed=3)
    assert result.user_count == 5
    assert all(group for group in result.group_books)


def test_real_catalog_size_keeps_group_size_15_to_20():
    assert taste_group_size_limit(161) >= TASTE_GROUP_BOOKS_RANGE[1]


# ===== Tín hiệu cho lọc cộng tác =====


@pytest.fixture
def big_catalog():
    return make_catalog(120, 6, hidden=0, sold_out=0)


def test_collaborative_signal(big_catalog):
    categories, _ = big_catalog
    result = generate_simulated_data(password=PASSWORD, user_count=80, seed=42)
    sets = book_sets()
    book_categories = defaultdict(set)
    for book in Book.objects.prefetch_related("categories"):
        book_categories[book.id] = {c.id for c in book.categories.all()}

    # Tập sách của nhóm: 15–20 sách, ≥ 4 thể loại, mỗi sách ≤ 2 nhóm, ít trùng nhau
    usage = defaultdict(int)
    for group in result.group_books:
        assert TASTE_GROUP_BOOKS_RANGE[0] <= len(group) <= TASTE_GROUP_BOOKS_RANGE[1]
        assert len(set().union(*(book_categories[b] for b in group))) >= 4
        for book_id in group:
            usage[book_id] += 1
    assert max(usage.values()) <= TASTE_GROUP_MAX_PER_BOOK
    overlaps = [jaccard(a, b) for a, b in itertools.combinations(result.group_books, 2)]
    assert sum(overlaps) / len(overlaps) < 0.2

    # Người cùng nhóm có nhiều sách chung hơn người khác nhóm
    same, diff = [], []
    for u, v in itertools.combinations(sorted(sets), 2):
        score = jaccard(sets[u], sets[v])
        (same if result.user_groups[u] == result.user_groups[v] else diff).append(score)
    same_mean, diff_mean = sum(same) / len(same), sum(diff) / len(diff)
    # Seed cố định nên không dao động. Bộ test 6 thể loại cho tỷ lệ ~1,26; 161 sách thật ~1,5
    assert same_mean > 1.2 * diff_mean

    # Sách trọng số phổ biến cao có nhiều người tương tác hơn
    users_per_book = defaultdict(int)
    for books in sets.values():
        for book_id in books:
            users_per_book[book_id] += 1
    ranked = sorted(result.book_weights, key=result.book_weights.get, reverse=True)
    tenth = len(ranked) // 10
    top = sum(users_per_book[b] for b in ranked[:tenth])
    bottom = sum(users_per_book[b] for b in ranked[-tenth:])
    assert top > 2 * bottom


def test_rating_tiers(big_catalog):
    result = generate_simulated_data(password=PASSWORD, user_count=80, seed=42)
    preferred = defaultdict(set)
    for user_id, category_id in UserPreferredCategory.objects.filter(
        user__is_simulated=True
    ).values_list("user_id", "category_id"):
        preferred[user_id].add(category_id)
    book_categories = defaultdict(set)
    for book in Book.objects.prefetch_related("categories"):
        book_categories[book.id] = {c.id for c in book.categories.all()}

    used = set()
    for review in Review.objects.filter(user__is_simulated=True):
        if review.book_id in result.group_books[result.user_groups[review.user_id]]:
            tier = RATING_GROUP
        elif book_categories[review.book_id] & preferred[review.user_id]:
            tier = RATING_PREFERRED
        else:
            tier = RATING_OTHER
        used.add(tier)
        assert tier[0] <= review.rating <= tier[1]
    assert used == {RATING_GROUP, RATING_PREFERRED, RATING_OTHER}


# Độ dài tối đa của phễu sau lượt xem đầu (xem → giỏ → đặt → hoàn thành → đánh giá)
FUNNEL_SPAN_MAX = (
    ENGAGE_DELAY[1]
    + WISHLIST_TO_CART_DELAY[1]
    + ORDER_DELAY[1]
    + COMPLETE_DELAY[1]
    + REVIEW_DELAY[1]
)


def tier_lookup(result):
    """Hàm (user_id, book_id) → mức của cặp, theo nhóm (không lưu DB) và thể loại quan tâm."""
    preferred = defaultdict(set)
    for user_id, category_id in UserPreferredCategory.objects.filter(
        user__is_simulated=True
    ).values_list("user_id", "category_id"):
        preferred[user_id].add(category_id)
    book_categories = defaultdict(set)
    for book in Book.objects.prefetch_related("categories"):
        book_categories[book.id] = {c.id for c in book.categories.all()}

    def tier_of(user_id, book_id):
        if book_id in result.group_books[result.user_groups[user_id]]:
            return RATING_GROUP
        if book_categories[book_id] & preferred[user_id]:
            return RATING_PREFERRED
        return RATING_OTHER

    return tier_of


def first_views() -> dict[tuple[int, int], object]:
    first = {}
    for user_id, book_id, at in UserInteraction.objects.filter(
        user__is_simulated=True, type=T.VIEW
    ).values_list("user_id", "book_id", "created_at"):
        key = (user_id, book_id)
        first[key] = min(first.get(key, at), at)
    return first


def test_funnel_rates_follow_tiers(big_catalog):
    """Sách thuộc nhóm đi sâu nhất trong phễu, rồi thể loại yêu thích, rồi sách khác (B16).

    Cặp gần hiện tại bị cắt phễu (B21b) nên chỉ so tỷ lệ với FUNNEL_RATES trên các cặp có lượt
    xem đầu đủ sớm để đi hết phễu; thứ tự giữa các mức kiểm tra trên mọi cặp.
    """
    now = timezone.now()
    result = generate_simulated_data(password=PASSWORD, user_count=80, seed=42, now=now)
    tier_of = tier_lookup(result)
    first = first_views()
    early_before = now - SAFETY_MARGIN - FUNNEL_SPAN_MAX

    counts = {tier: Counter() for tier in FUNNEL_RATES}
    early = {tier: Counter() for tier in FUNNEL_RATES}
    for kind in (T.VIEW, T.CART, T.PURCHASE, T.RATING):
        for user_id, book_id in set(
            UserInteraction.objects.filter(user__is_simulated=True, type=kind).values_list(
                "user_id", "book_id"
            )
        ):
            tier = tier_of(user_id, book_id)
            counts[tier][kind] += 1
            if first[(user_id, book_id)] < early_before:
                early[tier][kind] += 1

    # Tỷ lệ thực tế mỗi bước (big_catalog không có sách hết hàng nên mua luôn qua giỏ)
    def step_rates(by_tier):
        return {
            tier: (c[T.PURCHASE] / c[T.VIEW], c[T.RATING] / c[T.PURCHASE])
            for tier, c in by_tier.items()
        }

    rates = step_rates(counts)
    group, pref, other = rates[RATING_GROUP], rates[RATING_PREFERRED], rates[RATING_OTHER]
    assert group[0] > pref[0] > other[0]
    assert group[1] > pref[1] > other[1]
    for tier, (purchase_rate, review_rate) in step_rates(early).items():
        expected = FUNNEL_RATES[tier]
        assert purchase_rate == pytest.approx(expected.engage * expected.purchase, abs=0.06)
        assert review_rate == pytest.approx(expected.review, abs=0.08)


# ===== Thời gian không phụ thuộc độ sâu phễu (B21b) =====


def test_first_view_time_does_not_depend_on_tier(big_catalog):
    """Tỷ lệ cặp có lượt xem đầu trong 25% cuối khoảng của từng người gần bằng nhau giữa 3 mức.

    Bản cũ chọn lượt xem đầu sớm hơn với cặp đi sâu trong phễu nên sách nhóm dồn về trước.
    """
    now = timezone.now()
    result = generate_simulated_data(password=PASSWORD, user_count=80, seed=42, now=now)
    tier_of = tier_lookup(result)
    horizon = now - SAFETY_MARGIN
    joined = dict(sim_users().values_list("id", "date_joined"))

    late = {tier: [0, 0] for tier in FUNNEL_RATES}
    for (user_id, book_id), at in first_views().items():
        start = joined[user_id]
        position = (at - start) / (horizon - start)
        assert 0 <= position < 1
        counter = late[tier_of(user_id, book_id)]
        counter[0] += 1
        counter[1] += position >= 0.75
    shares = [n_late / n for n, n_late in late.values()]
    assert all(share == pytest.approx(0.25, abs=0.05) for share in shares)
    assert max(shares) - min(shares) < 0.05


def test_funnel_is_cut_at_horizon(big_catalog):
    now = timezone.now()
    result = generate_simulated_data(password=PASSWORD, user_count=80, seed=42, now=now)
    horizon = now - SAFETY_MARGIN

    # Có cặp mới bắt đầu ở 3 ngày cuối
    first = first_views()
    assert any(at >= now - timedelta(days=3) for at in first.values())

    # Không dòng nào sau mốc horizon
    sim = {"user__is_simulated": True}
    latest = [
        max(UserInteraction.objects.filter(**sim).values_list("created_at", flat=True)),
        max(Order.objects.filter(**sim).values_list("completed_at", flat=True)),
        max(Review.objects.filter(**sim).values_list("created_at", flat=True)),
        max(CartItem.objects.filter(**sim).values_list("added_at", flat=True)),
        max(Wishlist.objects.filter(**sim).values_list("created_at", flat=True)),
    ]
    assert max(latest) < horizon

    # Có kế hoạch mua nhưng đơn rơi vào tương lai: có cart và CartItem, không có purchase
    stopped = result.stopped_at_cart_pairs
    assert stopped
    carts = set(CartItem.objects.filter(**sim).values_list("user_id", "book_id"))
    assert stopped <= carts
    assert stopped <= pairs_of(T.CART)
    assert not stopped & pairs_of(T.PURCHASE)


def test_purchases_exist_near_the_end(big_catalog):
    """Có cặp đã mua với lượt xem đầu trong FUNNEL_SPAN_MAX (19 ngày) cuối.

    Bản cũ chọn lượt xem đầu của cặp có mua trước now − 19 ngày − 1 giờ nên không có cặp nào.
    """
    now = timezone.now()
    generate_simulated_data(password=PASSWORD, user_count=80, seed=42, now=now)
    first = first_views()
    recent = now - FUNNEL_SPAN_MAX
    assert any(first[pair] >= recent for pair in pairs_of(T.PURCHASE))


def test_same_seed_same_books_for_any_now(catalog):
    """Số lần gọi bộ sinh số không phụ thuộc now: tập sách và thể loại quan tâm như nhau."""

    def books_and_preferences():
        email = dict(sim_users().values_list("id", "email"))
        books = {(email[u], b) for u, b in pairs_of(T.VIEW)}
        prefs = {
            (email[u], c)
            for u, c in UserPreferredCategory.objects.filter(user__is_simulated=True).values_list(
                "user_id", "category_id"
            )
        }
        return books, prefs

    now = timezone.now()
    first = generate_simulated_data(password=PASSWORD, user_count=15, seed=7, now=now)
    data = books_and_preferences()
    groups = [first.user_groups[u] for u in sorted(first.user_groups)]
    clear_simulated_data()
    second = generate_simulated_data(
        password=PASSWORD, user_count=15, seed=7, now=now - timedelta(days=11, hours=5)
    )

    assert books_and_preferences() == data
    assert [second.user_groups[u] for u in sorted(second.user_groups)] == groups


def test_stats_report_matrix_books_and_groups(big_catalog):
    result = generate_simulated_data(password=PASSWORD, user_count=30, seed=5)
    stats = simulation_stats(result)

    assert stats["simulated_users"] == 30
    assert stats["interactions_by_type"][T.VIEW] >= 30 * 10
    matrix = stats["simulated_matrix"]
    assert matrix["users"] == 30
    assert matrix["density"] == pytest.approx(matrix["pairs"] / (30 * 120))
    assert len(stats["top_books"]) == 10 and len(stats["bottom_books"]) == 10
    assert stats["top_books"][0][1] >= stats["bottom_books"][-1][1]
    assert sum(g["users"] for g in stats["taste_groups"]) == 30
    assert len(stats["taste_groups"]) == TASTE_GROUP_COUNT


# ===== Điều kiện chạy =====


def test_second_run_is_refused(catalog, sim_password):
    run_generate(users=5)
    with pytest.raises(CommandError, match="clear_simulated_data"):
        run_generate(users=5)
    assert sim_users().count() == 5


def test_missing_password_env(catalog, monkeypatch):
    monkeypatch.delenv("SIMULATED_USER_PASSWORD", raising=False)
    with pytest.raises(CommandError, match="SIMULATED_USER_PASSWORD"):
        run_generate(users=5)
    assert not sim_users().exists()


def test_email_conflict_with_real_user(catalog, sim_password):
    UserFactory(email="sim003@sim.local")
    with pytest.raises(CommandError, match="sim003@sim.local"):
        run_generate(users=5)
    assert not sim_users().exists()


def test_no_active_books():
    with pytest.raises(SimulationError, match="Không có sách"):
        generate_simulated_data(password=PASSWORD, user_count=5)
    assert not User.objects.exists()


def test_failure_rolls_back_everything(catalog, monkeypatch):
    def boom():
        raise RuntimeError("lỗi giữa chừng")

    monkeypatch.setattr("recommendations.simulation.recalculate_all_book_stats", boom)
    with pytest.raises(RuntimeError):
        generate_simulated_data(password=PASSWORD, user_count=5)
    assert not User.objects.filter(is_simulated=True).exists()
    assert not UserInteraction.objects.exists()
    assert not Order.objects.exists()


# ===== Không phụ thuộc thư viện test =====

SIMULATION_MODULES = (
    "recommendations/simulation.py",
    "recommendations/management/commands/generate_simulated_data.py",
    "recommendations/management/commands/clear_simulated_data.py",
)


def test_source_does_not_import_factories():
    for path in SIMULATION_MODULES:
        tree = ast.parse((BACKEND_DIR / path).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                assert name != "factory" and not name.startswith("factory.")
                assert not name.endswith("factories"), f"{path} import {name}"


def test_modules_import_without_factory_boy():
    """Môi trường chạy thật chỉ cài requirements.txt (không có factory_boy)."""
    code = (
        "import sys; sys.modules['factory'] = None\n"
        "import django; django.setup()\n"
        "import recommendations.simulation\n"
        "import recommendations.management.commands.generate_simulated_data\n"
        "import recommendations.management.commands.clear_simulated_data\n"
        "print('ok')\n"
    )
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings"}
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND_DIR, env=env, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


# ===== Xóa dữ liệu mô phỏng =====


def real_counts(user):
    return {
        "interactions": UserInteraction.objects.filter(user=user).count(),
        "reviews": Review.objects.filter(user=user).count(),
        "orders": Order.objects.filter(user=user).count(),
        "order_items": OrderItem.objects.filter(order__user=user).count(),
        "carts": CartItem.objects.filter(user=user).count(),
        "wishlists": Wishlist.objects.filter(user=user).count(),
        "prefs": UserPreferredCategory.objects.filter(user=user).count(),
        "search_logs": SearchLog.objects.filter(user=user).count(),
    }


def test_clear_removes_only_simulated_data(
    catalog, real_customer, sim_password, django_capture_on_commit_callbacks
):
    run_generate(users=10)
    real_before = real_counts(real_customer)
    sim_ids = list(sim_users().values_list("id", flat=True))
    # Người dùng giả đăng nhập và thao tác qua website: hành vi không gắn cờ is_simulated
    sim = sim_users().first()
    UserInteractionFactory(user=sim, book=catalog[1][10], type=T.VIEW, is_simulated=False)
    SearchLogFactory(user=sim)
    cache.set(user_home_cache_key(sim.id), [1, 2, 3])

    with django_capture_on_commit_callbacks(execute=True):
        output = run_clear()

    assert "users: 10" in output
    assert not User.objects.filter(pk__in=sim_ids).exists()
    for model, lookup in (
        (UserInteraction, "user_id__in"),
        (Review, "user_id__in"),
        (Order, "user_id__in"),
        (OrderItem, "order__user_id__in"),
        (CartItem, "user_id__in"),
        (Wishlist, "user_id__in"),
        (UserPreferredCategory, "user_id__in"),
        (SearchLog, "user_id__in"),
    ):
        assert not model.objects.filter(**{lookup: sim_ids}).exists(), model
    assert real_counts(real_customer) == real_before
    assert cache.get(user_home_cache_key(sim.id)) is None

    # Trường tính sẵn chỉ còn từ dữ liệu thật: 1 đơn completed (2 cuốn), 1 đánh giá 2 sao
    stats = {b.id: (b.sold_count, b.avg_rating, b.rating_count) for b in Book.objects.all()}
    real_book = catalog[1][5].id
    assert stats.pop(real_book) == (2, Decimal("2.0"), 1)
    assert set(stats.values()) == {(0, Decimal("0.0"), 0)}


def test_clear_restores_stock_of_open_orders(catalog, sim_password):
    _, books = catalog
    run_generate(users=5)
    sim = sim_users().first()
    # Người dùng giả đặt hàng thật trên website: đơn đã trừ kho
    book = books[10]
    Book.objects.filter(pk=book.pk).update(stock=17)
    for status in (Order.Status.PENDING, Order.Status.SHIPPING):
        order = OrderFactory(user=sim, status=status)
        OrderItemFactory(order=order, book=book, quantity=1)
    cancelled = OrderFactory(user=sim, status=Order.Status.CANCELLED)
    OrderItemFactory(order=cancelled, book=book, quantity=4)

    output = run_clear()

    book.refresh_from_db()
    assert book.stock == 19  # chỉ hoàn kho đơn pending, shipping; đơn hủy đã hoàn trước đó
    assert "hoàn tồn kho cho 1 sách" in output


def test_clear_without_simulated_data(catalog, real_customer):
    before = real_counts(real_customer)
    assert "Không có dữ liệu mô phỏng" in run_clear()
    assert clear_simulated_data() == {}
    assert real_counts(real_customer) == before


def test_generate_after_clear_works(catalog, sim_password):
    run_generate(users=5)
    run_clear()
    run_generate(users=5)
    assert sim_users().count() == 5
