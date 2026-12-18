"""Đánh giá thuật toán gợi ý (B21, 04-goi-y.md mục 11)."""

import json
import math
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from catalog.factories import BookFactory
from interactions.models import UserInteraction
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order
from recommendations import collaborative, content_based
from recommendations import evaluation as ev
from recommendations.evaluation_report import OUTPUT_FILES
from recommendations.models import ModelTrainingRun
from recommendations.scoring import interest_scores
from recommendations.tests.test_collaborative import make_users
from reviews.factories import ReviewFactory

pytestmark = pytest.mark.django_db

T = UserInteraction.Type
BASE = timezone.now().replace(microsecond=0) - timedelta(days=30)


def at(minute: int):
    return BASE + timedelta(minutes=minute)


def add_rows(rows) -> None:
    """rows: (phút, user, book, loại, value)."""
    UserInteraction.objects.bulk_create(
        UserInteraction(user=u, book=b, type=t, value=v, created_at=at(m)) for m, u, b, t, v in rows
    )


@pytest.fixture
def small_thresholds(settings):
    """Ngưỡng SVD nhỏ và lưới tinh chỉnh nhỏ để chạy trên dữ liệu test."""
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "SVD_MIN_USERS": 2,
        "SVD_MIN_PAIRS": 10,
        "CF_MIN_USER_BOOKS": 2,
        "CF_MIN_BOOK_USERS": 2,
        "EVAL_CV_FOLDS": 2,
        "EVAL_SVD_PARAM_GRID": {"n_factors": [2, 5], "reg_all": [0.02, 0.1]},
    }


@pytest.fixture
def dataset(corpus, small_thresholds):
    """9 người dùng, mỗi người thích 1 thể loại (3 thể loại × 4 sách của `corpus`).

    Mỗi người xem các sách theo thứ tự thời gian, đánh giá sách thể loại mình 4–5 sao, sách thể
    loại khác 2 sao; tương tác về sau rơi vào tập kiểm tra.
    """
    themes = list(corpus.books)
    users = make_users(9, prefix="ev")
    rows = []
    for i, user in enumerate(users):
        own = corpus.books[themes[i % 3]]
        other = corpus.books[themes[(i + 1) % 3]]
        books = [*own, other[i % 4], other[(i + 1) % 4]]
        for j, book in enumerate(books):
            minute = j * 20 + i
            rows.append((minute, user, book, T.VIEW, None))
            stars = 2 if book in other else 4 + (i + j) % 2
            rows.append((minute + 5, user, book, T.RATING, stars))
    add_rows(rows)
    return users


# ===== Công thức tính tay =====


def test_precision_recall_hand_computed():
    # 1 sách trúng ("b") trên 2 sách liên quan: P = 1/10, R = 1/2
    assert ev.precision_recall_at_k(["a", "b", "c"], {"b", "d"}, 10) == (0.1, 0.5)
    # Chỉ xét k phần tử đầu
    assert ev.precision_recall_at_k(["a", "b", "c"], {"c"}, 2) == (0.0, 0.0)
    assert ev.precision_recall_at_k(["a", "b"], {"a", "b"}, 2) == (1.0, 1.0)


def test_precision_recall_empty():
    assert ev.precision_recall_at_k([], {"a"}, 10) == (0.0, 0.0)
    assert ev.precision_recall_at_k(["a"], set(), 10) == (0.0, 0.0)


def test_rmse_hand_computed():
    # Sai số 1 và 2: sqrt((1 + 4) / 2) = sqrt(2,5)
    assert ev.rmse([3, 5], [4, 3]) == pytest.approx(math.sqrt(2.5))
    assert ev.rmse([2.0], [2.0]) == 0.0
    assert math.isnan(ev.rmse([], []))


def test_mean_metrics_per_user():
    assert ev.mean_metrics([(0.1, 0.5), (0.3, 1.0)]) == pytest.approx((0.2, 0.75))
    assert ev.mean_metrics([]) == (0.0, 0.0)


# ===== Chia dữ liệu =====


def test_split_by_global_time_cutoff():
    u1, u2 = make_users(2)
    b = {i: BookFactory(title=f"Sách {i}") for i in range(1, 9)}
    add_rows(
        [
            (0, u1, b[1], T.VIEW, None),
            (1, u2, b[3], T.VIEW, None),
            (2, u2, b[3], T.VIEW, None),
            (3, u1, b[4], T.WISHLIST, None),
            (4, u2, b[4], T.VIEW, None),
            (5, u1, b[5], T.VIEW, None),
            (6, u2, b[5], T.CART, None),
            (7, u1, b[6], T.VIEW, None),
            (8, u2, b[6], T.VIEW, None),
            (9, u1, b[7], T.VIEW, None),
            (10, u2, b[7], T.VIEW, None),
            (11, u1, b[8], T.VIEW, None),
            # Từ đây là tập kiểm tra (15 dòng, mốc ở vị trí 12)
            (12, u1, b[1], T.PURCHASE, None),  # cặp tiếp diễn
            (13, u2, b[3], T.VIEW, None),  # lượt xem thứ 3, cặp tiếp diễn
            (14, u1, b[2], T.PURCHASE, None),  # cặp mới
        ]
    )
    split = ev.split_interactions(0.2)

    assert split.cutoff == at(12)
    assert (split.train_rows, split.test_rows) == (12, 3)
    train = {(s.user_id, s.book_id): s.score for s in split.train_scores}
    # Xem trước mốc, mua sau mốc: điểm huấn luyện chỉ tính lượt xem
    assert train[(u1.id, b[1].id)] == 1
    # Lượt xem thứ 3 nằm sau mốc nên chưa đủ "xem từ 3 lần" trong tập huấn luyện
    assert train[(u2.id, b[3].id)] == 1
    assert (u1.id, b[2].id) not in train
    # Chỉ cặp mới vào tập kiểm tra, điểm tính từ dòng sau mốc
    assert split.test_scores == {(u1.id, b[2].id): 5}
    assert split.continued_pairs == 2


def test_rows_at_same_time_stay_on_one_side():
    (user,) = make_users(1)
    books = [BookFactory(title=f"Sách {i}") for i in range(10)]
    # 7 dòng ở phút 0–6, 3 dòng cùng phút 7: mốc ở vị trí 8 rơi vào phút 7
    add_rows([(min(i, 7), user, book, T.VIEW, None) for i, book in enumerate(books)])
    split = ev.split_interactions(0.2)
    assert split.cutoff == at(7)
    assert (split.train_rows, split.test_rows) == (7, 3)


def test_split_requires_interactions():
    with pytest.raises(ev.EvaluationError):
        ev.split_interactions()


# ===== Không rò rỉ dữ liệu kiểm tra =====


def test_train_scores_equal_scores_without_test_rows(dataset):
    """Điểm huấn luyện giống hệt điểm tính khi tập kiểm tra chưa tồn tại."""
    split = ev.split_interactions()
    UserInteraction.objects.filter(created_at__gte=split.cutoff).delete()
    assert split.train_scores == interest_scores()


def test_test_only_book_not_in_svd_model(small_thresholds):
    users = make_users(4)
    books = [BookFactory(title=f"Sách {i}") for i in range(4)]
    rows = [
        (m, u, b, T.RATING, 1 + (m % 5))
        for m, (u, b) in enumerate((u, b) for u in users for b in books[:3])
    ]
    # Sách cuối chỉ có tương tác sau mốc
    rows += [(100 + i, u, books[3], T.RATING, 5) for i, u in enumerate(users[:3])]
    add_rows(rows)
    split = ev.split_interactions(0.2)
    assert {b for _, b in split.test_scores} == {books[3].id}

    matrix = collaborative.build_rating_matrix(split.train_scores)
    model, _ = collaborative.fit_svd(matrix)
    assert not model.has_book(books[3].id)
    assert all(model.has_book(b.id) for b in books[:3])


def test_cb_profile_uses_only_train_rows(dataset):
    user = dataset[0]
    split = ev.split_interactions()
    tfidf = content_based.build_tfidf_model()
    train = [s for s in split.train_scores if s.user_id == user.id]
    with_split = content_based.user_cb_scores(user, tfidf, scores=train)

    UserInteraction.objects.filter(created_at__gte=split.cutoff).delete()
    assert with_split == content_based.user_cb_scores(user, tfidf)


def test_popularity_counts_only_before_cutoff():
    a, b = BookFactory(title="A"), BookFactory(title="B")
    cutoff = at(100)
    completed = Order.Status.COMPLETED
    OrderItemFactory(book=a, quantity=2, order=OrderFactory(status=completed, completed_at=at(10)))
    # Hoàn thành sau mốc, đơn chưa hoàn thành: không tính
    OrderItemFactory(book=a, order=OrderFactory(status=completed, completed_at=at(200)))
    OrderItemFactory(book=b, order=OrderFactory(status=Order.Status.PENDING))
    ReviewFactory(book=a, rating=4, created_at=at(10))
    ReviewFactory(book=a, rating=2, created_at=at(20))
    ReviewFactory(book=a, rating=1, created_at=at(200))  # sau mốc
    ReviewFactory(book=b, rating=5, created_at=at(10), is_visible=False)  # bị ẩn
    # Số liệu hiện tại của sách (gồm cả sau mốc) không được dùng
    type(a).objects.filter(pk=a.pk).update(sold_count=999, avg_rating=1, rating_count=50)

    rows, mean = ev.train_popularity_rows(cutoff, [a.id, b.id])
    assert rows == [(a.id, 2, 3.0, 2), (b.id, 0, 0.0, 0)]
    assert mean == 3.0


# ===== Xếp hạng =====


def make_context(candidates, pop_order, **kwargs) -> ev.Context:
    defaults = {
        "tfidf": None,
        "candidates": set(candidates),
        "pop_rows": [(i, 0, 0.0, 0) for i in candidates],
        "pop_mean": 0.0,
        "pop_order": list(pop_order),
        "preferred": {},
        "category_books": {},
        "k": 3,
        "candidates_per_method": 100,
    }
    return ev.Context(**{**defaults, **kwargs})


def test_rankings_exclude_train_books():
    ctx = make_context([1, 2, 3, 4, 5], [5, 4, 3, 2, 1])
    assert ev.rank_popularity(ctx, {5}) == [4, 3, 2]
    cb = {1: 0.9, 2: 0.8, 3: 0.7, 9: 1.0}  # sách 9 không phải ứng viên (bị ẩn)
    assert ev.rank_cb(ctx, cb, {1}) == [2, 3]
    assert ev.rank_cf(ctx, {1: 4.0, 2: 4.0, 3: 5.0}, set()) == [3, 1, 2]


def test_hidden_books_are_not_candidates(corpus):
    hidden = corpus.books["science"][0]
    type(hidden).objects.filter(pk=hidden.pk).update(is_active=False)
    tfidf = content_based.build_tfidf_model()
    assert hidden.id not in {int(i) for i in tfidf.book_ids}


@pytest.mark.parametrize(
    ("num_books", "in_svd", "alpha"),
    [(3, True, 1.0), (5, True, 0.5), (19, True, 0.5), (20, True, 0.2), (30, False, 1.0)],
)
def test_hybrid_alpha_from_train_count(num_books, in_svd, alpha):
    ctx = make_context([1, 2, 3, 4], [4, 3, 2, 1])
    _, _, used = ev.rank_hybrid(ctx, 1, num_books, {1: 0.5}, {2: 4.0}, in_svd, set())
    assert used == alpha


def test_hybrid_fills_with_fallback_chain():
    ctx = make_context(
        [1, 2, 3, 4, 5],
        [5, 4, 3, 2, 1],
        k=4,
        preferred={7: [10]},
        category_books={10: {2}},
    )
    # CB chỉ có sách 1 → Preference (sách 2) → Popularity (5, 4); sách 3 đã tương tác
    ids, source, _ = ev.rank_hybrid(ctx, 7, 2, {1: 0.5}, {}, False, {3})
    assert source == "cb"
    assert ids == [1, 2, 5, 4]


# ===== Toàn bộ đánh giá =====


def without_time(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "elapsed_seconds"}


def test_evaluate_is_deterministic(dataset):
    first = ev.evaluate()
    second = ev.evaluate()
    assert without_time(first) == without_time(second)
    assert first["svd_available"]
    assert first["tuning"]["combinations"] == 4
    assert first["users"]["evaluated"] > 0
    # Bảng P/R: 4 phương pháp theo cấu hình hệ thống (B21d), không có cấu hình đã chỉnh
    methods = {(r["method"], r["config"]) for r in first["metrics"]}
    assert methods == {
        (ev.POPULARITY, ev.NO_SVD),
        (ev.CB, ev.NO_SVD),
        (ev.CF, ev.SYSTEM),
        (ev.HYBRID, ev.SYSTEM),
    }
    assert first["puresvd_params"]["factors"] >= 1
    assert first["hybrid_alpha"] == {"low": 1.0, "mid": 0.5, "high": 0.2}
    # Bảng RMSE (SVD Surprise) vẫn có mặc định và đã chỉnh
    assert {(r["model"], r["config"]) for r in first["rmse"]} == {
        ("global_mean", ev.NO_SVD),
        ("bias_only", ev.DEFAULT),
        ("svd", ev.DEFAULT),
        ("bias_only", ev.TUNED),
        ("svd", ev.TUNED),
    }


def test_pr_table_uses_puresvd_scores(dataset, monkeypatch):
    """CF, Hybrid trong bảng P/R dùng `user_cf_scores` (PureSVD); r̂ không được gọi."""
    calls = {"cf": 0}
    real = collaborative.user_cf_scores

    def counting(*args, **kwargs):
        calls["cf"] += 1
        return real(*args, **kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError("Bảng P/R không dùng r̂")

    monkeypatch.setattr(collaborative, "user_cf_scores", counting)
    monkeypatch.setattr(collaborative, "rating_estimates", forbidden)
    result = ev.evaluate(tune=False)
    assert calls["cf"] == result["users"]["in_svd_model"] > 0


def test_evaluate_is_read_only(dataset, _artifacts_dir):
    runs = ModelTrainingRun.objects.count()
    with CaptureQueriesContext(connection) as queries:
        ev.evaluate()
    writes = [
        q["sql"]
        for q in queries.captured_queries
        if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]
    assert writes == []
    assert ModelTrainingRun.objects.count() == runs
    assert not _artifacts_dir.exists() or not any(_artifacts_dir.rglob("*"))


def test_command_writes_reports(dataset, tmp_path):
    out = tmp_path / "reports"
    call_command("evaluate_recommender", "--output-dir", str(out), stdout=_Sink())
    for name in OUTPUT_FILES:
        assert (out / name).stat().st_size > 0
    result = json.loads((out / "evaluation.json").read_text(encoding="utf-8"))
    assert result["k"] == 10
    header = (out / "evaluation_metrics.csv").read_text(encoding="utf-8").splitlines()[0]
    assert header.startswith("method,method_label,config,relevance,group,users")


def test_command_without_svd_data(corpus, tmp_path):
    """Chưa đủ ngưỡng SVD: vẫn ra kết quả, CF không có danh sách, Hybrid dùng α = 1."""
    users = make_users(3)
    books = corpus.books["literature"] + corpus.books["economics"]
    add_rows(
        [(i * 10 + j, u, b, T.VIEW, None) for i, u in enumerate(users) for j, b in enumerate(books)]
    )
    out = tmp_path / "reports"
    call_command("evaluate_recommender", "--output-dir", str(out), stdout=_Sink())
    result = json.loads((out / "evaluation.json").read_text(encoding="utf-8"))
    assert result["svd_available"] is False
    assert result["notes"]
    cf = [r for r in result["metrics"] if r["method"] == ev.CF]
    assert cf and all(r["precision_at_k"] == 0 for r in cf)
    assert result["hybrid_alpha_users"] == {"1.0": result["users"]["evaluated"]}
    for name in OUTPUT_FILES:
        assert (out / name).exists()


class _Sink:
    def write(self, *args, **kwargs):
        pass

    def flush(self):
        pass
