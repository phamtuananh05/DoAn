"""Popularity và Preference (04-goi-y.md mục 6)."""

import math

import pytest

from accounts.factories import UserFactory
from catalog.factories import BookFactory, CategoryFactory
from catalog.models import Book
from interactions.factories import UserInteractionFactory
from recommendations import popularity
from recommendations.popularity import (
    BESTSELLER,
    COMBINED,
    TOP_RATED,
    bayesian_score,
    global_mean_rating,
    popularity_scores,
    preference_ids,
    ranked_ids,
)
from recommendations.scoring import min_max

pytestmark = pytest.mark.django_db

FIELDS = ("id", "sold_count", "avg_rating", "rating_count")


def rows_of(books):
    return list(Book.objects.filter(id__in=[b.id for b in books]).values_list(*FIELDS))


# ===== Min-Max =====


def test_min_max_scales_to_unit_range():
    assert min_max([2, 4, 6]) == [0.0, 0.5, 1.0]


def test_min_max_all_equal_gives_one():
    assert min_max([3, 3]) == [1.0, 1.0]
    assert min_max([]) == []


# ===== Bayesian =====


def test_bayesian_formula():
    # (C × m + n × avg) / (C + n)
    assert bayesian_score(5.0, 1, 4.0, 5) == pytest.approx((5 * 4.0 + 5.0) / 6)
    # Chưa có đánh giá: điểm bằng m
    assert bayesian_score(0.0, 0, 4.2, 5) == pytest.approx(4.2)


def test_global_mean_weighted_by_rating_count_on_active_books():
    BookFactory(avg_rating=5.0, rating_count=1)
    BookFactory(avg_rating=4.0, rating_count=3)
    BookFactory(avg_rating=1.0, rating_count=100, is_active=False)
    BookFactory(avg_rating=0, rating_count=0)
    assert global_mean_rating() == pytest.approx((5.0 + 12.0) / 4)


def test_global_mean_zero_without_reviews():
    BookFactory()
    assert global_mean_rating() == 0.0


def test_single_five_star_not_above_many_high_ratings():
    """Tiêu chí B15: 1 đánh giá 5★ không vượt sách nhiều đánh giá 4,8★ (và 4,6★)."""
    one_five = BookFactory(avg_rating=5.0, rating_count=1)
    many_48 = BookFactory(avg_rating=4.8, rating_count=20)
    many_46 = BookFactory(avg_rating=4.6, rating_count=10)
    BookFactory(avg_rating=3.5, rating_count=30)

    ranking = ranked_ids(TOP_RATED)
    assert ranking.index(many_48.id) < ranking.index(one_five.id)
    assert ranking.index(many_46.id) < ranking.index(one_five.id)


# ===== Xếp hạng Popularity =====


def test_bestseller_order_and_ties_by_id():
    a = BookFactory(sold_count=5)
    b = BookFactory(sold_count=9)
    c = BookFactory(sold_count=5)
    hidden = BookFactory(sold_count=100, is_active=False)
    ranking = ranked_ids(BESTSELLER)
    assert ranking == [b.id, a.id, c.id]
    assert hidden.id not in ranking


def test_top_rated_only_books_with_reviews_and_tie_breaks():
    unrated = BookFactory(sold_count=50)
    # Cùng điểm Bayesian: id nhỏ trước
    t1 = BookFactory(avg_rating=4.0, rating_count=4)
    t2 = BookFactory(avg_rating=4.0, rating_count=4)
    best = BookFactory(avg_rating=4.9, rating_count=40)
    ranking = ranked_ids(TOP_RATED)
    assert unrated.id not in ranking
    assert ranking == [best.id, t1.id, t2.id]


def test_combined_uses_sold_and_rating_and_excludes_out_of_stock():
    seller = BookFactory(sold_count=200, avg_rating=3.0, rating_count=20)
    loved = BookFactory(sold_count=150, avg_rating=4.9, rating_count=30)
    weak = BookFactory(sold_count=1, avg_rating=2.0, rating_count=5)
    out = BookFactory(sold_count=1000, avg_rating=5.0, rating_count=50, stock=0)
    ranking = ranked_ids(COMBINED)
    assert out.id not in ranking
    assert ranking == [loved.id, seller.id, weak.id]


def test_rankings_are_deterministic():
    for _ in range(6):
        BookFactory(sold_count=3, avg_rating=4.0, rating_count=2)
    for kind in (BESTSELLER, TOP_RATED, COMBINED):
        first = popularity._compute_ranking(kind)
        assert first == popularity._compute_ranking(kind)
        assert first == sorted(first)


def test_log1p_keeps_mid_sellers_away_from_zero(settings):
    """Một sách bán vượt trội không dồn sách bán trung bình về gần 0 (lý do dùng log1p)."""
    settings.RECOMMENDER = {**settings.RECOMMENDER, "POPULARITY_WEIGHTS": {"sold": 1, "rating": 0}}
    star = BookFactory(sold_count=1000)
    mid = BookFactory(sold_count=20)
    low = BookFactory(sold_count=0)
    BookFactory(sold_count=10)
    BookFactory(sold_count=30)

    scores = popularity_scores(rows_of(Book.objects.all()))
    assert scores[star.id] == pytest.approx(1.0)
    assert scores[low.id] == pytest.approx(0.0)
    assert scores[mid.id] == pytest.approx(math.log1p(20) / math.log1p(1000))
    assert scores[mid.id] > 0.3
    # Min-Max trực tiếp trên sold_count sẽ dồn sách này về gần 0
    assert 20 / 1000 < 0.05


def test_ranking_read_from_cache():
    first = BookFactory(sold_count=10)
    assert ranked_ids(BESTSELLER) == [first.id]
    # Trong thời hạn bộ nhớ đệm, sách mới chưa vào xếp hạng
    BookFactory(sold_count=99)
    assert ranked_ids(BESTSELLER) == [first.id]


# ===== Preference =====


@pytest.fixture
def shelves():
    novel, science, other = CategoryFactory(), CategoryFactory(), CategoryFactory()
    n_low = BookFactory(categories=[novel], sold_count=1, avg_rating=3.0, rating_count=3)
    n_high = BookFactory(categories=[novel], sold_count=50, avg_rating=4.8, rating_count=20)
    both = BookFactory(categories=[novel, science], sold_count=10, avg_rating=4.0, rating_count=5)
    s_only = BookFactory(categories=[science], sold_count=30, avg_rating=4.5, rating_count=10)
    o_book = BookFactory(categories=[other], sold_count=999, avg_rating=5.0, rating_count=99)
    return novel, science, other, n_low, n_high, both, s_only, o_book


def test_preference_only_selected_categories(shelves):
    novel, science, _, n_low, n_high, both, s_only, o_book = shelves
    ids = preference_ids([novel.id])
    assert ids == [n_high.id, both.id, n_low.id]
    # Sách thuộc hai thể loại đã chọn chỉ xuất hiện một lần
    ids = preference_ids([novel.id, science.id])
    assert sorted(ids) == sorted([n_low.id, n_high.id, both.id, s_only.id])
    assert o_book.id not in ids


def test_preference_empty_without_categories(shelves):
    assert preference_ids([]) == []


def test_preference_excludes_hidden_out_of_stock_and_purchased(shelves):
    novel, _, _, n_low, n_high, both, _, _ = shelves
    Book.objects.filter(pk=n_low.pk).update(is_active=False)
    Book.objects.filter(pk=both.pk).update(stock=0)
    customer = UserFactory()
    UserInteractionFactory(user=customer, book=n_high, type="purchase")
    assert preference_ids([novel.id]) == [n_high.id]
    assert preference_ids([novel.id], customer) == []


def test_preference_normalizes_on_filtered_set():
    """Chuẩn hóa trên tập sau lọc: bỏ sách đã mua thì điểm của sách còn lại được tính lại."""
    cat = CategoryFactory()
    bought = BookFactory(categories=[cat], sold_count=1000, avg_rating=5.0, rating_count=50)
    a = BookFactory(categories=[cat], sold_count=40, avg_rating=3.0, rating_count=10)
    b = BookFactory(categories=[cat], sold_count=5, avg_rating=4.9, rating_count=40)
    customer = UserFactory()
    UserInteractionFactory(user=customer, book=bought, type="purchase")

    rows = rows_of([a, b])
    expected = popularity_scores(rows)
    ids = preference_ids([cat.id], customer)
    assert ids == sorted([a.id, b.id], key=lambda i: -expected[i])
    assert bought.id not in ids
