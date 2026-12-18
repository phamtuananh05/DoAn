"""Thử nghiệm top-N có tập kiểm định riêng (B21c, 04-goi-y.md mục 11.6)."""

import json
import math

import numpy as np
import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from catalog.models import Book
from recommendations import collaborative, content_based
from recommendations import evaluation as ev
from recommendations import evaluation_topn as topn
from recommendations.evaluation_topn_report import OUTPUT_FILES
from recommendations.models import ModelTrainingRun
from recommendations.tests.test_collaborative import make_users
from recommendations.tests.test_evaluation import (  # noqa: F401 (fixture dùng lại)
    T,
    _Sink,
    add_rows,
    at,
    dataset,
    make_context,
    small_thresholds,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def small_topn(settings, small_thresholds):  # noqa: F811
    """Lưới nhỏ để chạy nhanh trên dữ liệu test; 50 nhân tố để thấy cấu hình bị bỏ qua."""
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "EVAL_PURESVD_FACTORS": [1, 2, 50],
        "EVAL_HYBRID_ALPHA_GRID": [0.0, 0.4, 0.7, 1.0],
    }


# ===== Chia train' / validation =====


def test_validation_split_uses_only_rows_before_test_cutoff(corpus):
    """10 dòng: T ở dòng 8 (phút 8); 8 dòng trước T → T_val ở dòng 6 (phút 6).

    train' = phút 0–5; validation = phút 6–7, chỉ cặp mới (sách 0 xem lại ở phút 7 là cặp tiếp
    diễn); dòng từ T trở đi (sách 7, 8) không có ở đâu.
    """
    (user,) = make_users(1)
    books = [b for theme in corpus.books.values() for b in theme]
    minutes = [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6), (7, 0), (8, 7), (9, 8)]
    add_rows([(m, user, books[i], T.VIEW, None) for m, i in minutes])

    test_split = ev.split_interactions()
    assert test_split.cutoff == at(8)
    validation = ev.split_by_time(0.2, end=test_split.cutoff)
    assert validation.cutoff == at(6)
    assert (validation.train_rows, validation.test_rows) == (6, 2)
    assert {s.book_id for s in validation.train_scores} == {books[i].id for i in range(6)}
    assert all(s.last_at < at(6) for s in validation.train_scores)
    assert set(validation.test_scores) == {(user.id, books[6].id)}
    assert validation.continued_pairs == 1


def test_split_interactions_unchanged(corpus):
    """`split_interactions` (B21) = `split_by_time` trên mọi dòng."""
    users = make_users(2)
    books = corpus.books["literature"]
    add_rows(
        [(i * 3 + j, u, b, T.VIEW, None) for j, u in enumerate(users) for i, b in enumerate(books)]
    )
    assert ev.split_interactions().summary() == ev.split_by_time(0.2).summary()


# ===== Chọn cấu hình =====


def _row(key, precision, recall):
    return {
        "key": key,
        "metrics": {ev.REL_ALL: {"precision_at_k": precision, "recall_at_k": recall}},
    }


def test_select_best_precision_then_recall_then_order():
    assert topn.select_best([_row("a", 0.1, 0.5), _row("b", 0.2, 0.1)])["key"] == "b"
    assert topn.select_best([_row("a", 0.2, 0.1), _row("b", 0.2, 0.3)])["key"] == "b"
    # Bằng cả hai: giữ dòng đứng trước (mốc so sánh)
    assert topn.select_best([_row("base", 0.2, 0.3), _row("b", 0.2, 0.3)])["key"] == "base"
    with pytest.raises(ValueError):
        topn.select_best([])


def test_reference_alphas_fixed_to_b21(settings):
    """α mốc lấy từ EVAL_TOPN_REFERENCE_ALPHA, không theo HYBRID_ALPHA đang dùng."""
    assert topn.reference_alphas() == (0.7, 0.4)
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "HYBRID_ALPHA": {"low": 1.0, "mid": 0.3, "high": 0.1},
    }
    assert topn.reference_alphas() == (0.7, 0.4)


def test_alpha_combos_current_first():
    grid = [round(0.1 * i, 1) for i in range(11)]
    combos = topn.alpha_combos(grid, (0.7, 0.4))
    assert combos[0] == (0.7, 0.4)
    assert len(combos) == len(set(combos)) == 121


@pytest.mark.parametrize(
    ("num_books", "in_model", "group"),
    [(3, True, "low"), (5, True, "mid"), (19, True, "mid"), (20, True, "high"), (30, False, "low")],
)
def test_alpha_group(num_books, in_model, group):
    assert topn.alpha_group(num_books, in_model) == group


def test_rank_hybrid_alpha_override():
    ctx = make_context([1, 2, 3], [3, 2, 1])
    cb, cf = {1: 1.0, 2: 0.5}, {1: 1.0, 2: 5.0}
    ids, _, used = ev.rank_hybrid(ctx, 1, 30, cb, cf, True, set(), alpha=0.0)
    assert used == 0.0
    assert ids[0] == 2  # chỉ CF
    _, _, default = ev.rank_hybrid(ctx, 1, 30, cb, cf, True, set())
    assert default == 0.2  # không truyền α thì theo settings (HYBRID_ALPHA từ B21d)


# ===== Mô hình tính tay =====


BLOCK = [(1, 10, 1), (1, 11, 1), (2, 10, 1), (2, 11, 1), (3, 12, 1)]


def test_puresvd_hand_computed():
    """R = [[1,1,0],[1,1,0],[0,0,1]], f = 1: v = (1,1,0)/√2, σ = 2 → hàng tái tạo của người 1, 2
    là (1, 1, 0); người 3 có r·v = 0 nên toàn 0."""
    model = topn.fit_puresvd(BLOCK, factors=1, binary=False, seed=42)
    for user_id in (1, 2):
        scores = model.user_scores(user_id)
        assert scores == pytest.approx({10: 1.0, 11: 1.0, 12: 0.0}, abs=1e-9)
    assert model.user_scores(3) == pytest.approx({10: 0.0, 11: 0.0, 12: 0.0}, abs=1e-9)
    assert not model.has_user(4)
    assert model.user_scores(4) == {}


def test_puresvd_rating_vs_binary():
    """Điểm [[5,1,0],[5,1,0],[0,0,3]], f = 1: khối hạng 1 có σ = √52 > 3 nên giữ nguyên khối →
    người 1: (5, 1, 0). Nhị phân thì khối toàn 1 → (1, 1, 0)."""
    pairs = [(1, 10, 5), (1, 11, 1), (2, 10, 5), (2, 11, 1), (3, 12, 3)]
    rating = topn.fit_puresvd(pairs, factors=1, binary=False, seed=42)
    binary = topn.fit_puresvd(pairs, factors=1, binary=True, seed=42)
    assert rating.user_scores(1) == pytest.approx({10: 5.0, 11: 1.0, 12: 0.0}, abs=1e-9)
    assert binary.user_scores(1) == pytest.approx({10: 1.0, 11: 1.0, 12: 0.0}, abs=1e-9)


def test_puresvd_factors_must_be_below_matrix_size():
    with pytest.raises(ValueError):
        topn.fit_puresvd(BLOCK, factors=3, binary=True, seed=42)


def test_item_factor_scores_hand_computed():
    """q1=(1,0), q2=(0,1), q3=(1,1), q4=(−1,0); lịch sử: sách 1 điểm 5, sách 2 điểm 1.

    điểm(3) = 5·cos45° + 1·cos45° = 6/√2; điểm(4) = 5·max(0, −1) + 1·0 = 0 (cosine âm bị cắt).
    """
    model = topn.ItemFactorModel.from_qi([1, 2, 3, 4], [[1, 0], [0, 1], [1, 1], [-1, 0]])
    scores = model.user_scores([(1, 5), (2, 1), (99, 3)])  # sách 99 không có trong mô hình
    assert scores[3] == pytest.approx(6 / math.sqrt(2))
    assert scores[4] == pytest.approx(0.0)
    assert scores[1] == pytest.approx(5.0)
    assert model.user_scores([(99, 1)]) == {}


def test_puresvd_is_deterministic():
    rng = np.random.default_rng(0)
    pairs = [(u, b, int(rng.integers(1, 6))) for u in range(8) for b in range(6) if (u + b) % 3]
    first = topn.fit_puresvd(pairs, factors=2, binary=False, seed=42)
    second = topn.fit_puresvd(pairs, factors=2, binary=False, seed=42)
    assert np.array_equal(first.scores, second.scores)


# ===== Giai đoạn chọn không dùng tập kiểm tra =====


def _selection(cutoff):
    tfidf = content_based.build_tfidf_model()
    validation = ev.split_by_time(0.2, end=cutoff)
    return validation, topn.run_selection(validation, tfidf, seed=42)


def test_selection_ignores_rows_after_test_cutoff(dataset, small_topn):  # noqa: F811
    cutoff = ev.split_interactions().cutoff
    validation, first = _selection(cutoff)
    assert first["svd_available"]
    assert first["cf_variants"][0]["key"] == topn.BASELINE_CF

    # Thêm nhiều hành vi mạnh sau T (mua, đánh giá 5 sao): lựa chọn trên validation không đổi
    books = list(Book.objects.order_by("id")[:6])
    add_rows(
        [
            (10_000 + i * 10 + j, user, book, T.PURCHASE, None)
            for i, user in enumerate(dataset)
            for j, book in enumerate(books)
        ]
    )
    validation_again, second = _selection(cutoff)
    assert validation_again.summary() == validation.summary()
    assert second == first


def test_grid_combo_equals_direct_hybrid(dataset, small_topn):  # noqa: F811
    """Ghép danh sách theo nhóm cho cùng kết quả với xếp hạng trực tiếp bằng α của tổ hợp."""
    cutoff = ev.split_interactions().cutoff
    validation, selection = _selection(cutoff)
    tfidf = content_based.build_tfidf_model()
    fold = topn.prepare_fold(validation, tfidf)
    svd_model, _ = collaborative.fit_svd(fold.matrix)
    variants, _ = topn.build_cf_variants(
        fold.matrix, svd_model, fold.train_by_user, [1, 2], 42, only={selection["chosen_cf"]}
    )
    for combo in selection["hybrid"]["combos"]:
        a_mid, a_high = combo["alpha_mid"], combo["alpha_high"]

        def alpha_of(u, a_mid=a_mid, a_high=a_high):
            group = topn.alpha_group(u.num_books, u.in_model)
            return {topn.LOW: 1.0, topn.MID: a_mid, topn.HIGH: a_high}[group]

        direct = topn.score_lists(fold, topn._hybrid_lists(fold, variants[0], alpha_of))
        assert direct == combo["metrics"]


# ===== Toàn bộ =====


def without_time(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "elapsed_seconds"}


def test_run_is_deterministic_and_reports_choice(dataset, small_topn):  # noqa: F811
    first = topn.run()
    second = topn.run()
    assert without_time(first) == without_time(second)
    validation = first["validation"]
    keys = [r["key"] for r in validation["cf_variants"]]
    assert keys == [
        "svd",
        "puresvd_rating_1",
        "puresvd_rating_2",
        "puresvd_binary_1",
        "puresvd_binary_2",
        "svd_item",
    ]
    assert any("f = 50" in note for note in validation["notes"])
    assert first["chosen"]["cf"] in keys
    top = validation["hybrid"]["top"]
    assert any(r["is_current"] for r in top) and any(r["is_chosen"] for r in top)
    chosen_row = next(r for r in top if r["is_chosen"])
    assert chosen_row["precision_gap"] == 0 and chosen_row["rank"] == 1
    assert [r["method"] for r in first["test"]["methods"]] == list(topn.TEST_METHODS)


def test_test_rows_match_b21_and_reference(dataset, small_topn):  # noqa: F811
    """Bảng kiểm tra: Popularity, CB trùng B21; dòng mốc B21 trùng xếp hạng bằng r̂ của SVD
    (`rating_estimates`) với α 0,7 / 0,4, dù hệ thống đã dùng PureSVD và α mới (B21d)."""
    result = topn.run()
    rows = {r["method"]: r["metrics"][ev.REL_ALL] for r in result["test"]["methods"]}
    b21 = ev.evaluate(tune=False)
    pick = {
        (r["method"], r["config"]): r
        for r in b21["metrics"]
        if r["group"] == ev.GROUP_ALL and r["relevance"] == ev.REL_ALL
    }
    for method, key in (("popularity", ev.POPULARITY), ("cb", ev.CB)):
        expected = pick[(key, ev.NO_SVD)]
        assert round(rows[method]["precision_at_k"], 4) == expected["precision_at_k"]
        assert round(rows[method]["recall_at_k"], 4) == expected["recall_at_k"]

    # Tính lại trực tiếp dòng mốc
    split = ev.split_interactions()
    fold = topn.prepare_fold(split, content_based.build_tfidf_model())
    svd_model, _ = collaborative.fit_svd(fold.matrix)

    def estimates(u):
        return collaborative.rating_estimates(u.user_id, svd_model) if u.in_model else {}

    def alpha_of(u):
        group = topn.alpha_group(u.num_books, u.in_model)
        return {topn.LOW: 1.0, topn.MID: 0.7, topn.HIGH: 0.4}[group]

    cf_lists = {u.user_id: ev.rank_cf(fold.ctx, estimates(u), u.exclude) for u in fold.users}
    hybrid_lists = {
        u.user_id: ev.rank_hybrid(
            fold.ctx,
            u.user_id,
            u.num_books,
            u.cb,
            estimates(u),
            u.in_model,
            u.exclude,
            alpha=alpha_of(u),
        )[0]
        for u in fold.users
    }
    expected_cf = topn.score_lists(fold, cf_lists)[ev.REL_ALL]
    expected_hybrid = topn.score_lists(fold, hybrid_lists)[ev.REL_ALL]
    for method, expected in (("cf_current", expected_cf), ("hybrid_current", expected_hybrid)):
        assert rows[method]["precision_at_k"] == round(expected["precision_at_k"], 4)
        assert rows[method]["recall_at_k"] == round(expected["recall_at_k"], 4)
    labels = {r["method"]: r["label"] for r in result["test"]["methods"]}
    assert labels["cf_current"] == "CF: SVD (B21)"
    assert labels["hybrid_current"] == "Hybrid: SVD, α 0,7 / 0,4 (B21)"


def test_run_is_read_only(dataset, small_topn, _artifacts_dir):  # noqa: F811
    runs = ModelTrainingRun.objects.count()
    with CaptureQueriesContext(connection) as queries:
        topn.run()
    writes = [
        q["sql"]
        for q in queries.captured_queries
        if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
    ]
    assert writes == []
    assert ModelTrainingRun.objects.count() == runs
    assert not _artifacts_dir.exists() or not any(_artifacts_dir.rglob("*"))


def test_command_writes_reports(dataset, small_topn, tmp_path):  # noqa: F811
    out = tmp_path / "reports"
    call_command("evaluate_topn", "--output-dir", str(out), stdout=_Sink())
    for name in OUTPUT_FILES:
        assert (out / name).stat().st_size > 0
    result = json.loads((out / "topn.json").read_text(encoding="utf-8"))
    assert result["validation_ratio"] == 0.2
    hybrid_rows = (out / "topn_validation_hybrid.csv").read_text(encoding="utf-8").splitlines()
    assert len(hybrid_rows) == 1 + 16  # tiêu đề + lưới 4 × 4


def test_command_without_svd_data(corpus, tmp_path):
    """Chưa đủ ngưỡng SVD: vẫn ra kết quả, giữ cấu hình hiện tại, CF không có danh sách."""
    users = make_users(3)
    books = corpus.books["literature"] + corpus.books["economics"]
    add_rows(
        [(i * 10 + j, u, b, T.VIEW, None) for i, u in enumerate(users) for j, b in enumerate(books)]
    )
    out = tmp_path / "reports"
    call_command("evaluate_topn", "--output-dir", str(out), stdout=_Sink())
    result = json.loads((out / "topn.json").read_text(encoding="utf-8"))
    assert result["validation"]["svd_available"] is False
    assert result["chosen"]["cf_is_baseline"] and result["chosen"]["alpha_is_current"]
    assert result["validation"]["notes"] and result["test"]["notes"]
    cf = [r for r in result["test"]["methods"] if r["method"].startswith("cf_")]
    assert all(r["metrics"][ev.REL_ALL]["precision_at_k"] == 0 for r in cf)
    for name in OUTPUT_FILES:
        assert (out / name).exists()
