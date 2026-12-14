"""Collaborative Filtering (SVD), B16, 04-goi-y.md mục 4."""

import itertools
import random

import numpy as np
import pandas as pd
import pytest
from django.core.cache import cache
from surprise import SVD, Dataset, Reader

from accounts.models import User
from catalog.factories import BookFactory
from catalog.models import Book
from interactions.models import UserInteraction
from recommendations import collaborative
from recommendations.collaborative import (
    InsufficientDataError,
    build_rating_matrix,
    build_svd_model,
    filter_min_counts,
    get_svd_model,
    similar_book_ids,
    train_svd,
    user_cf_scores,
)
from recommendations.models import ModelTrainingRun
from recommendations.scoring import interest_scores
from recommendations.services import similar_cf_cache_key
from recommendations.simulation import generate_simulated_data
from recommendations.tests.test_simulation import make_catalog

pytestmark = pytest.mark.django_db

T = UserInteraction.Type


# ===== Dữ liệu test =====


def make_users(count: int, *, simulated: bool = False, prefix: str = "u") -> list[User]:
    """Tạo nhanh người dùng (bulk, không băm mật khẩu)."""
    users = [
        User(
            email=f"{prefix}{i}@example.com",
            full_name=f"Người dùng {prefix}{i}",
            password="!",
            is_simulated=simulated,
        )
        for i in range(count)
    ]
    return User.objects.bulk_create(users)


def make_books(count: int) -> list[Book]:
    return [BookFactory(title=f"Sách {i}") for i in range(count)]


def rate(pairs) -> None:
    """Ghi đánh giá (user, book, số sao) hàng loạt: điểm quan tâm = số sao."""
    UserInteraction.objects.bulk_create(
        UserInteraction(user=u, book=b, type=T.RATING, value=r) for u, b, r in pairs
    )


def rate_grid(users, books, seed: int = 0) -> None:
    """Mỗi người đánh giá mọi sách, số sao ngẫu nhiên theo seed."""
    rng = random.Random(seed)
    rate((u, b, rng.randint(1, 5)) for u in users for b in books)


@pytest.fixture
def grid_50x20():
    """50 người dùng × 20 sách = 1.000 cặp: vừa đủ ngưỡng mặc định."""
    users, books = make_users(50), make_books(20)
    rate_grid(users, books)
    return users, books


# ===== Ma trận điểm =====


def test_filter_min_counts_repeats_until_stable():
    # b3 chỉ có 1 người → bị loại → u3 còn 1 sách → bị loại ở vòng sau
    scores = {
        ("u1", "b1"): 1,
        ("u1", "b2"): 2,
        ("u2", "b1"): 3,
        ("u2", "b2"): 4,
        ("u3", "b2"): 5,
        ("u3", "b3"): 5,
    }
    kept, rounds = filter_min_counts(scores, 2, 2)
    assert set(kept) == {("u1", "b1"), ("u1", "b2"), ("u2", "b1"), ("u2", "b2")}
    assert kept[("u2", "b2")] == 4
    assert rounds == 2


def test_filter_min_counts_no_change():
    scores = {(u, b): 3 for u in range(3) for b in range(3)}
    assert filter_min_counts(scores, 3, 3) == (scores, 0)


def test_matrix_uses_interest_scores_of_active_books(settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "CF_MIN_USER_BOOKS": 1, "CF_MIN_BOOK_USERS": 1}
    (user,) = make_users(1)
    viewed, bought, rated, hidden = make_books(4)
    UserInteraction.objects.bulk_create(
        [
            UserInteraction(user=user, book=viewed, type=T.VIEW),
            UserInteraction(user=user, book=bought, type=T.VIEW),
            UserInteraction(user=user, book=bought, type=T.PURCHASE),
            UserInteraction(user=user, book=rated, type=T.PURCHASE),
            UserInteraction(user=user, book=rated, type=T.RATING, value=2),
            UserInteraction(user=user, book=hidden, type=T.WISHLIST),
        ]
    )
    Book.objects.filter(pk=hidden.pk).update(is_active=False)

    matrix = build_rating_matrix()
    expected = {(s.user_id, s.book_id): s.score for s in interest_scores()}
    assert matrix.pairs == [
        (user.id, viewed.id, 1),
        (user.id, bought.id, 5),
        (user.id, rated.id, 2),
    ]
    assert all(expected[(u, b)] == r for u, b, r in matrix.pairs)
    assert (matrix.raw_users, matrix.raw_books, matrix.raw_pairs) == (1, 3, 3)


def test_matrix_drops_users_and_books_below_minimum():
    users, books = make_users(6), make_books(7)
    # 5 người đánh giá 6 sách đầu; người thứ 6 chỉ 4 sách; sách cuối chỉ 4 người
    rate_grid(users[:5], books[:6])
    rate_grid(users[5:], books[:4], seed=1)
    rate_grid(users[:4], books[6:], seed=2)

    matrix = build_rating_matrix()
    assert {u for u, _, _ in matrix.pairs} == {u.id for u in users[:5]}
    assert {b for _, b, _ in matrix.pairs} == {b.id for b in books[:6]}
    assert matrix.num_pairs == 30
    assert (matrix.raw_users, matrix.raw_books) == (6, 7)


def test_matrix_drop_cascades():
    """Bỏ sách dưới ngưỡng làm một người tụt dưới 5 sách: người đó cũng bị loại."""
    users, books = make_users(6), make_books(7)
    rate_grid(users[:5], books[:6])
    # Người thứ 6: 4 sách hợp lệ + 1 sách chỉ có mình họ → sau khi bỏ sách đó còn 4
    rate_grid(users[5:], books[:4], seed=1)
    rate_grid(users[5:], books[6:], seed=2)

    matrix = build_rating_matrix()
    assert users[5].id not in {u for u, _, _ in matrix.pairs}
    assert matrix.filter_rounds == 2


def test_matrix_includes_real_and_simulated_users():
    real, simulated = make_users(5), make_users(5, simulated=True, prefix="sim")
    books = make_books(5)
    rate_grid(real + simulated, books)
    user_ids = {u for u, _, _ in build_rating_matrix().pairs}
    assert user_ids == {u.id for u in real + simulated}


def test_matrix_density():
    users, books = make_users(5), make_books(6)
    rate_grid(users, books)
    assert build_rating_matrix().density == 1.0


# ===== Ngưỡng huấn luyện =====


def test_exact_thresholds_train_successfully(grid_50x20):
    run = train_svd()
    assert run.status == "success"
    assert (run.num_users, run.num_books, run.num_interactions) == (50, 20, 1000)


@pytest.mark.parametrize(
    ("user_count", "book_count", "message"),
    [(49, 25, "49 người dùng, 1225 cặp"), (50, 19, "50 người dùng, 950 cặp")],
)
def test_below_thresholds_fails_and_records_counts(user_count, book_count, message):
    rate_grid(make_users(user_count), make_books(book_count))
    with pytest.raises(InsufficientDataError):
        train_svd()

    run = ModelTrainingRun.objects.get()
    assert run.model_type == "svd"
    assert run.status == "failed"
    assert run.error_message.startswith("Chưa đủ dữ liệu")
    assert message in run.error_message
    assert "≥ 50 người dùng, ≥ 1000 cặp" in run.error_message
    assert (run.num_users, run.num_interactions) == (user_count, user_count * book_count)
    assert run.metrics["raw_users"] == user_count
    assert run.artifact_path == ""
    assert get_svd_model() is None


def test_thresholds_checked_after_filtering():
    """Trước lọc đủ 50 người, sau lọc còn 49: không huấn luyện."""
    users, books = make_users(50), make_books(25)
    rate_grid(users[:49], books)
    rate_grid(users[49:], books[:4], seed=1)

    with pytest.raises(InsufficientDataError):
        train_svd()
    run = ModelTrainingRun.objects.get()
    assert run.metrics["raw_users"] == 50
    assert run.num_users == 49


def test_thresholds_follow_settings(settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SVD_MIN_USERS": 10, "SVD_MIN_PAIRS": 100}
    rate_grid(make_users(10), make_books(10))
    assert train_svd().status == "success"


# ===== Mô hình =====


def test_training_is_deterministic(grid_50x20):
    first, _, _ = build_svd_model()
    second, _, _ = build_svd_model()
    for name in ("user_ids", "book_ids", "bu", "bi", "pu", "qi", "similar_ids", "similar_scores"):
        assert np.array_equal(getattr(first, name), getattr(second, name)), name
    assert first.global_mean == second.global_mean
    assert first.params["random_state"] == 42


def test_model_shape_follows_settings(grid_50x20, settings):
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "SVD_PARAMS": {**settings.RECOMMENDER["SVD_PARAMS"], "n_factors": 7},
        "SIMILAR_BOOKS_STORED": 5,
    }
    model, _, _ = build_svd_model()
    assert model.pu.shape == (50, 7)
    assert model.qi.shape == (20, 7)
    assert model.similar_ids.shape == (20, 5)
    assert list(model.user_ids) == sorted(model.user_ids)
    assert list(model.book_ids) == sorted(model.book_ids)


def test_predictions_match_surprise(grid_50x20):
    model, matrix, _ = build_svd_model()
    frame = pd.DataFrame(matrix.pairs, columns=["user_id", "book_id", "score"])
    trainset = Dataset.load_from_df(frame, Reader(rating_scale=(1, 5))).build_full_trainset()
    algo = SVD(n_factors=50, n_epochs=20, lr_all=0.005, reg_all=0.02, random_state=42)
    algo.fit(trainset)

    users, books = grid_50x20
    for user in users[:5]:
        scores = user_cf_scores(user, model)
        assert len(scores) == 20
        for book in books:
            assert scores[book.id] == pytest.approx(algo.predict(user.id, book.id).est, abs=1e-9)
            assert 1 <= scores[book.id] <= 5


def test_user_cf_scores_candidates_and_unknown_user(grid_50x20):
    users, books = grid_50x20
    model, _, _ = build_svd_model()
    outsider = BookFactory()

    # Người dùng không có trong mô hình: {} (B17 dùng α = 1)
    (stranger,) = make_users(1, prefix="x")
    assert user_cf_scores(stranger, model) == {}
    # Chỉ sách ứng viên có trong mô hình; không lọc sách đã tương tác
    candidates = [books[0].id, books[1].id, outsider.id, books[0].id]
    scores = user_cf_scores(users[0], model, candidates)
    assert set(scores) == {books[0].id, books[1].id}
    assert user_cf_scores(users[0], model, [outsider.id]) == {}
    # Nhận cả id người dùng
    assert user_cf_scores(users[0].id, model, candidates) == scores


def test_similar_books_from_item_vectors(grid_50x20):
    users, books = grid_50x20
    model, _, _ = build_svd_model()
    ranked = similar_book_ids(books[0].id, model)
    ids = [i for i, _ in ranked]
    scores = [s for _, s in ranked]
    assert books[0].id not in ids
    assert all(s > 0 for s in scores)
    assert scores == sorted(scores, reverse=True)

    # Kiểm tra trực tiếp: cosine giữa q_i
    q = model.qi / np.linalg.norm(model.qi, axis=1, keepdims=True)
    row = model.book_row(books[0].id)
    for book_id, score in ranked[:3]:
        assert score == pytest.approx(float(q[row] @ q[model.book_row(book_id)]), abs=1e-6)
    assert similar_book_ids(BookFactory().id, model) == []


# ===== Tín hiệu nhóm sở thích (dữ liệu mô phỏng) =====


@pytest.fixture
def simulated_model():
    """Cỡ như dữ liệu thật: 161 sách, 12 thể loại, 300 khách giả (seed 42)."""
    make_catalog(161, 12, hidden=0, sold_out=0)
    result = generate_simulated_data(password="MatKhauGia@123", user_count=300, seed=42)
    train_svd()
    seen = set(UserInteraction.objects.values_list("user_id", "book_id"))
    return result, get_svd_model(), seen


def _unseen_group_split(result, model, seen, score_of):
    """Với mỗi người: (trung bình điểm sách chưa tương tác thuộc nhóm, ... không thuộc nhóm)."""
    pairs = []
    for user_id, group in result.user_groups.items():
        row = model.user_row(user_id)
        if row is None:
            continue
        inside, outside = [], []
        for book_row, book_id in enumerate(model.book_ids):
            if (user_id, int(book_id)) in seen:
                continue
            target = inside if int(book_id) in result.group_books[group] else outside
            target.append(score_of(row, book_row))
        if inside and outside:
            pairs.append((np.mean(inside), np.mean(outside)))
    return pairs


def _per_book_wins(result, model, seen) -> tuple[int, int]:
    """Số sách của nhóm mà người trong nhóm được dự đoán cao hơn người ngoài nhóm (khử b_i)."""
    by_user = {u: user_cf_scores(u, model) for u in result.user_groups}
    wins = total = 0
    for group, books in enumerate(result.group_books):
        for book_id in books:
            if not model.has_book(book_id):
                continue
            members, others = [], []
            for user_id, scores in by_user.items():
                if (user_id, book_id) in seen or book_id not in scores:
                    continue
                target = members if result.user_groups[user_id] == group else others
                target.append(scores[book_id])
            if members and others:
                total += 1
                wins += np.mean(members) > np.mean(others)
    return wins, total


def test_group_members_predicted_higher_for_group_books(simulated_model):
    """Điểm dự đoán đầy đủ r̂ (B17 dùng): sách chưa tương tác của nhóm mình cao hơn sách khác.

    Lưu ý: phần lớn chênh lệch đến từ độ lệch sách b_i (sách của nhóm được ưa thích nói chung);
    phần cá nhân hóa được kiểm tra riêng ở hai test sau.
    """
    result, model, seen = simulated_model
    split = _unseen_group_split(result, model, seen, lambda u, b: model.predict_rows(u, [b])[0])
    # Đo được (seed 42): 275/283 người, chênh trung bình 0,35 sao
    assert len(split) >= 250
    assert sum(i > o for i, o in split) / len(split) >= 0.9
    assert np.mean([i - o for i, o in split]) >= 0.2


def test_personal_factor_term_favors_group_books(simulated_model):
    """Phần cá nhân hóa q_i·p_u (bỏ μ, b_u, b_i) cao hơn ở sách của nhóm mình."""
    result, model, seen = simulated_model
    split = _unseen_group_split(result, model, seen, lambda u, b: float(model.qi[b] @ model.pu[u]))
    # Đo được (seed 42): 183/283 người (65%), chênh trung bình 0,05; trước khi sửa phễu: 46%
    assert sum(i > o for i, o in split) / len(split) >= 0.58
    assert np.mean([i - o for i, o in split]) > 0


def test_svd_personalizes_better_than_bias_only(simulated_model, settings):
    """So theo từng sách, SVD phân biệt người trong/ngoài nhóm tốt hơn mô hình chỉ có độ lệch."""
    result, model, seen = simulated_model
    svd_wins, total = _per_book_wins(result, model, seen)
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "SVD_PARAMS": {**settings.RECOMMENDER["SVD_PARAMS"], "n_factors": 0},
    }
    baseline, _, _ = build_svd_model()
    baseline_wins, _ = _per_book_wins(result, baseline, seen)
    # Đo được (seed 42): SVD 92/127 sách, chỉ có độ lệch 75/127
    assert total >= 100
    assert svd_wins >= baseline_wins + 8


def test_item_vectors_closer_within_group(simulated_model):
    result, model, _ = simulated_model
    q = model.qi / np.linalg.norm(model.qi, axis=1, keepdims=True)
    same, diff = [], []
    for a, b in itertools.combinations(range(len(model.book_ids)), 2):
        groups_a = {g for g, books in enumerate(result.group_books) if model.book_ids[a] in books}
        groups_b = {g for g, books in enumerate(result.group_books) if model.book_ids[b] in books}
        if not groups_a or not groups_b:
            continue
        (same if groups_a & groups_b else diff).append(float(q[a] @ q[b]))
    assert np.mean(same) > np.mean(diff)


# ===== Huấn luyện, lưu, nạp =====


def test_train_records_success_run(grid_50x20, _artifacts_dir):
    run = train_svd()
    run.refresh_from_db()
    assert (run.model_type, run.status, run.trigger) == ("svd", "success", "manual")
    assert run.finished_at is not None
    assert set(run.metrics) == {
        "raw_users",
        "raw_books",
        "raw_pairs",
        "filter_rounds",
        "density",
        "rmse_train",
        "fit_seconds",
        "build_seconds",
    }
    assert run.metrics["density"] == 1.0
    assert 0 < run.metrics["rmse_train"] < 2
    assert run.artifact_path.startswith("svd/") and run.artifact_path.endswith(".joblib")
    assert (_artifacts_dir / run.artifact_path).is_file()
    assert not list((_artifacts_dir / "svd").glob(".*.tmp"))


def test_get_model_none_until_trained_and_never_trains(grid_50x20):
    assert get_svd_model() is None
    assert not ModelTrainingRun.objects.exists()
    run = train_svd()
    model = get_svd_model()
    assert model.artifact_path == run.artifact_path
    assert len(model.user_ids) == 50
    assert model.has_user(grid_50x20[0][0].id)


def test_model_reloaded_when_path_changes(grid_50x20):
    train_svd()
    first = get_svd_model()
    assert get_svd_model() is first
    train_svd()
    assert get_svd_model() is not first


def test_svd_and_tfidf_models_loaded_independently(grid_50x20):
    from recommendations.content_based import get_tfidf_model, train_tfidf

    train_tfidf()
    train_svd()
    assert get_tfidf_model().artifact_path.startswith("tfidf/")
    assert get_svd_model().artifact_path.startswith("svd/")


def test_failed_training_keeps_old_model(grid_50x20, monkeypatch):
    train_svd()
    old = get_svd_model()

    def broken(*args, **kwargs):
        raise RuntimeError("Lỗi khi huấn luyện")

    monkeypatch.setattr(collaborative.SVD, "fit", broken)
    with pytest.raises(RuntimeError):
        train_svd()
    failed = ModelTrainingRun.objects.latest("id")
    assert (failed.status, failed.error_message) == ("failed", "Lỗi khi huấn luyện")
    assert get_svd_model() is old


def test_insufficient_data_keeps_old_model(grid_50x20):
    train_svd()
    old = get_svd_model()
    # Dữ liệu giảm dưới ngưỡng (ví dụ xóa dữ liệu mô phỏng): lần sau failed, vẫn dùng mô hình cũ
    UserInteraction.objects.filter(user__in=grid_50x20[0][:10]).delete()
    with pytest.raises(InsufficientDataError):
        train_svd()
    assert ModelTrainingRun.objects.latest("id").status == "failed"
    assert get_svd_model() is old


def test_success_clears_cf_cache_after_commit(grid_50x20, django_capture_on_commit_callbacks):
    book = grid_50x20[1][0]
    cache.set(similar_cf_cache_key(book.id), {"model": "svd/cu.joblib", "ids": [1]})
    with django_capture_on_commit_callbacks(execute=True):
        train_svd()
    assert cache.get(similar_cf_cache_key(book.id)) is None
