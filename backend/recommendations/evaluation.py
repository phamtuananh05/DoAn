"""Đánh giá offline thuật toán gợi ý (04-goi-y.md mục 11; B21).

- **Chia theo một mốc thời gian chung:** sắp xếp mọi dòng `user_interactions` theo thời gian, mốc
  `T` là thời điểm của dòng ở vị trí (1 − `EVAL_TEST_RATIO`). Dòng trước `T` là tập huấn luyện,
  từ `T` trở đi là tập kiểm tra. Cắt theo **dòng**, không theo cặp (người dùng, sách): một cặp
  xem trước `T`, mua sau `T` thì điểm huấn luyện chỉ tính lượt xem.
- **Cặp kiểm tra** chỉ gồm cặp **mới** (không có dòng nào trước `T`): hệ thống thật loại sách đã
  tương tác khỏi ứng viên (mục 5.3), nên cặp "tiếp diễn" không thể là lượt trúng.
- **Không rò rỉ:** điểm quan tâm, ma trận SVD, hồ sơ CB, α, số liệu Popularity chỉ tính từ dữ
  liệu trước `T`; không dùng `books.sold_count`, `avg_rating`, `rating_count`, bộ nhớ đệm hay mô
  hình trong `artifacts/`. TF-IDF (nội dung sách) dựng lại trong bộ nhớ.
- **Chỉ đọc DB:** không ghi file mô hình, không tạo `model_training_runs`, không đổi mô hình
  đang dùng.
- **Cấu hình (B21d):** bảng Precision/Recall đánh giá đúng cấu hình hệ thống: CF là điểm PureSVD
  (`collaborative.user_cf_scores`), Hybrid theo `HYBRID_ALPHA`. Bảng RMSE đánh giá SVD của
  Surprise (r̂), gồm tham số mặc định và tham số tinh chỉnh bằng GridSearchCV (chỉ cho RMSE).
"""

import math
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd
from django.conf import settings
from django.db.models import Avg, Count, Sum
from surprise import SVD, Dataset, Reader
from surprise.model_selection import GridSearchCV, KFold, cross_validate

from accounts.models import User, UserPreferredCategory
from catalog.models import Book
from interactions.models import UserInteraction
from orders.models import Order, OrderItem
from recommendations import collaborative, content_based, hybrid
from recommendations.collaborative import RATING_SCALE, RatingMatrix
from recommendations.popularity import popularity_scores
from recommendations.scoring import InterestScore, interest_scores
from reviews.models import Review

POPULARITY = "popularity"
CB = "cb"
CF = "cf"
HYBRID = "hybrid"
METHODS = (POPULARITY, CB, CF, HYBRID)
METHOD_LABELS = {
    POPULARITY: "Popularity",
    CB: "Content-based",
    CF: "Collaborative (PureSVD)",
    HYBRID: "Hybrid",
}
# Cấu hình SVD của bảng RMSE: tham số mặc định (`SVD_PARAMS`) và tham số đã tinh chỉnh bằng
# GridSearchCV. Bảng P/R: CF, Hybrid dùng cấu hình hệ thống (SYSTEM: PureSVD, `HYBRID_ALPHA`);
# Popularity, CB không dùng mô hình CF nên có cấu hình NO_SVD.
DEFAULT = "default"
TUNED = "tuned"
SYSTEM = "system"
NO_SVD = "none"
# Định nghĩa sách liên quan: mọi tương tác mới trong tập kiểm tra (chính, theo đề cương) và chỉ
# sách có điểm quan tâm ≥ EVAL_RELEVANT_MIN_SCORE (phụ, yêu thích/giỏ/mua/đánh giá ≥ 3 sao)
REL_ALL = "all"
REL_MIN_SCORE = "min_score"
# Nhóm người dùng: mọi người được đánh giá / chỉ người có trong mô hình SVD huấn luyện
GROUP_ALL = "all_users"
GROUP_CF = "cf_users"


class EvaluationError(Exception):
    """Không đủ dữ liệu để đánh giá (ví dụ chưa có tương tác)."""


# ===== Công thức chỉ số =====


def precision_recall_at_k(recommended, relevant, k: int) -> tuple[float, float]:
    """Precision@k = số sách trúng / k (mẫu số luôn là k, kể cả danh sách ngắn hơn);
    Recall@k = số sách trúng / số sách liên quan. Không có sách liên quan thì (0, 0).
    """
    relevant = set(relevant)
    if not relevant or k <= 0:
        return 0.0, 0.0
    hits = len(set(list(recommended)[:k]) & relevant)
    return hits / k, hits / len(relevant)


def rmse(predicted, actual) -> float:
    """Căn bậc hai của trung bình bình phương sai số; danh sách rỗng trả NaN."""
    predicted = np.asarray(predicted, dtype=np.float64)
    actual = np.asarray(actual, dtype=np.float64)
    if predicted.size == 0:
        return float("nan")
    return float(np.sqrt(np.mean(np.square(predicted - actual))))


def mean_metrics(per_user: list[tuple[float, float]]) -> tuple[float, float]:
    """Trung bình theo người dùng của (precision, recall)."""
    if not per_user:
        return 0.0, 0.0
    return (
        sum(p for p, _ in per_user) / len(per_user),
        sum(r for _, r in per_user) / len(per_user),
    )


# ===== Chia dữ liệu =====


@dataclass
class Split:
    cutoff: datetime
    train_rows: int
    test_rows: int
    # Điểm quan tâm (mục 2.2) chỉ từ các dòng trước mốc
    train_scores: list[InterestScore]
    # Cặp mới (không có dòng trước mốc) → điểm tính chỉ từ các dòng từ mốc trở đi
    test_scores: dict[tuple[int, int], int]
    # Số cặp có dòng ở cả hai phía mốc (bị loại khỏi tập kiểm tra)
    continued_pairs: int

    def summary(self) -> dict:
        return {
            "cutoff": self.cutoff.isoformat(),
            "train_rows": self.train_rows,
            "test_rows": self.test_rows,
            "train_pairs": len(self.train_scores),
            "test_new_pairs": len(self.test_scores),
            "continued_pairs_excluded": self.continued_pairs,
        }


def split_interactions(test_ratio: float | None = None) -> Split:
    """Chia mọi dòng tương tác theo một mốc thời gian chung (xem docstring module).

    Mốc là `created_at` của dòng ở vị trí floor(n × (1 − test_ratio)) sau khi sắp xếp theo
    (created_at, id); các dòng cùng thời điểm luôn nằm chung một phía.
    """
    if test_ratio is None:
        test_ratio = settings.RECOMMENDER["EVAL_TEST_RATIO"]
    return split_by_time(test_ratio)


def split_by_time(test_ratio: float, end: datetime | None = None) -> Split:
    """Chia các dòng có `created_at < end` (None: mọi dòng) theo một mốc thời gian chung.

    B21c dùng `end = T` để tách tập kiểm định (validation) từ phần huấn luyện: dòng từ `end` trở
    đi (tập kiểm tra) không được đọc ở bất kỳ bước nào.
    """
    qs = UserInteraction.objects.all()
    if end is not None:
        qs = qs.filter(created_at__lt=end)
    times = list(qs.order_by("created_at", "id").values_list("created_at", flat=True))
    n = len(times)
    if n < 2:
        raise EvaluationError("Cần ít nhất 2 dòng tương tác để chia tập huấn luyện/kiểm tra.")
    index = min(max(int(n * (1 - test_ratio)), 1), n - 1)
    cutoff = times[index]
    train_rows = sum(1 for t in times if t < cutoff)
    if train_rows == 0:
        raise EvaluationError("Mọi tương tác cùng thời điểm: không chia được theo thời gian.")

    train_scores = interest_scores(before=cutoff)
    train_pairs = {(s.user_id, s.book_id) for s in train_scores}
    test_all = {(s.user_id, s.book_id): s.score for s in interest_scores(since=cutoff, before=end)}
    test_scores = {k: v for k, v in test_all.items() if k not in train_pairs}
    return Split(
        cutoff=cutoff,
        train_rows=train_rows,
        test_rows=n - train_rows,
        train_scores=train_scores,
        test_scores=test_scores,
        continued_pairs=len(test_all) - len(test_scores),
    )


# ===== Popularity trên tập huấn luyện =====


def train_popularity_rows(cutoff: datetime, book_ids) -> tuple[list[tuple], float]:
    """Số liệu Popularity tính lại chỉ từ dữ liệu trước mốc, cho các sách `book_ids`.

    - Lượt bán: tổng `quantity` của dòng đơn thuộc đơn `completed` có `completed_at < cutoff`
      (cùng định nghĩa `sold_count`).
    - Điểm đánh giá: đánh giá đang hiển thị có `created_at < cutoff`; `m` là trung bình mọi
      đánh giá đó của các sách `book_ids` (sách đang bán).
    Trả (rows dạng (id, sold, avg_rating, rating_count) theo id tăng dần, m).
    """
    book_ids = sorted(set(book_ids))
    sold = dict(
        OrderItem.objects.filter(
            order__status=Order.Status.COMPLETED,
            order__completed_at__lt=cutoff,
            book_id__in=book_ids,
        )
        .values("book_id")
        .annotate(total=Sum("quantity"))
        .values_list("book_id", "total")
    )
    ratings = {
        row["book_id"]: (float(row["avg"]), row["count"])
        for row in Review.objects.filter(
            is_visible=True, created_at__lt=cutoff, book_id__in=book_ids
        )
        .values("book_id")
        .annotate(avg=Avg("rating"), count=Count("id"))
    }
    rows = []
    total = count = 0.0
    for book_id in book_ids:
        avg, n = ratings.get(book_id, (0.0, 0))
        rows.append((book_id, int(sold.get(book_id) or 0), avg, n))
        total += avg * n
        count += n
    return rows, (total / count if count else 0.0)


def popularity_order(rows, mean: float) -> tuple[dict[int, float], list[int]]:
    """Điểm phổ biến kết hợp (mục 6.3) và thứ tự: điểm giảm dần, lượt bán giảm dần, id tăng dần."""
    scores = popularity_scores(rows, mean)
    ordered = sorted(rows, key=lambda r: (-scores[r[0]], -r[1], r[0]))
    return scores, [r[0] for r in ordered]


# ===== Tinh chỉnh SVD =====


def _surprise_data(matrix: RatingMatrix):
    frame = pd.DataFrame(matrix.pairs, columns=["user_id", "book_id", "score"])
    return Dataset.load_from_df(frame, Reader(rating_scale=RATING_SCALE))


def tune_svd(matrix: RatingMatrix, grid: dict, folds: int, seed: int) -> dict:
    """GridSearchCV trên ma trận huấn luyện đã lọc (không đụng tập kiểm tra), đo RMSE.

    KFold xáo trộn với `random_state=seed` (mọi tổ hợp dùng cùng các lượt chia); SVD dùng
    `random_state` của `SVD_PARAMS`; `n_jobs=1` để tất định. Trả tham số tốt nhất, RMSE kiểm
    định chéo của tham số tốt nhất và của tham số mặc định, 5 tổ hợp đứng đầu.
    """
    default = dict(settings.RECOMMENDER["SVD_PARAMS"])
    data = _surprise_data(matrix)
    param_grid = {key: list(values) for key, values in grid.items()}
    param_grid["random_state"] = [default["random_state"]]
    search = GridSearchCV(
        SVD,
        param_grid,
        measures=["rmse"],
        cv=KFold(n_splits=folds, random_state=seed, shuffle=True),
        n_jobs=1,
    )
    search.fit(data)
    best = {key: _plain(value) for key, value in search.best_params["rmse"].items()}
    default_cv = cross_validate(
        SVD(**default),
        data,
        measures=["rmse"],
        cv=KFold(n_splits=folds, random_state=seed, shuffle=True),
        n_jobs=1,
    )
    results = search.cv_results
    order = np.argsort(results["rank_test_rmse"], kind="stable")[:5]
    top = [
        {
            "params": {k: _plain(v) for k, v in results["params"][i].items()},
            "cv_rmse": round(float(results["mean_test_rmse"][i]), 4),
        }
        for i in order
    ]
    return {
        "best_params": best,
        "best_cv_rmse": round(float(search.best_score["rmse"]), 4),
        "default_params": default,
        "default_cv_rmse": round(float(np.mean(default_cv["test_rmse"])), 4),
        "folds": folds,
        "seed": seed,
        "combinations": len(results["params"]),
        "top": top,
    }


def _plain(value):
    """Đổi kiểu numpy về kiểu Python để ghi JSON."""
    return value.item() if hasattr(value, "item") else value


# ===== Xếp hạng của từng phương pháp =====


@dataclass
class Context:
    """Dữ liệu dùng chung khi xếp hạng, đều tính từ tập huấn luyện."""

    tfidf: object
    candidates: set[int]  # sách đang bán có trong mô hình TF-IDF
    pop_rows: list[tuple]
    pop_mean: float
    pop_order: list[int]
    preferred: dict[int, list[int]]  # người dùng → id thể loại quan tâm
    category_books: dict[int, set[int]]  # thể loại → sách
    k: int
    candidates_per_method: int


def _top(scores: dict[int, float], allowed: set[int], k: int) -> list[int]:
    """k sách điểm cao nhất trong `allowed`, bằng điểm thì id tăng dần."""
    items = sorted(((-s, i) for i, s in scores.items() if i in allowed))
    return [i for _, i in items[:k]]


def rank_popularity(ctx: Context, exclude: set[int]) -> list[int]:
    return [i for i in ctx.pop_order if i not in exclude][: ctx.k]


def rank_cb(ctx: Context, cb: dict[int, float], exclude: set[int]) -> list[int]:
    return _top(cb, ctx.candidates - exclude, ctx.k)


def rank_cf(ctx: Context, cf: dict[int, float], exclude: set[int]) -> list[int]:
    return _top(cf, ctx.candidates - exclude, ctx.k)


def _preference(ctx: Context, user_id: int, allowed: set[int]) -> list[int]:
    """Preference (mục 6.3): sách thuộc thể loại quan tâm, điểm phổ biến chuẩn hóa trên tập đó."""
    books = set()
    for category_id in ctx.preferred.get(user_id, []):
        books |= ctx.category_books.get(category_id, set())
    rows = [r for r in ctx.pop_rows if r[0] in books and r[0] in allowed]
    if not rows:
        return []
    _, order = popularity_order(rows, ctx.pop_mean)
    return order


def rank_hybrid(
    ctx: Context,
    user_id: int,
    num_books: int,
    cb: dict[int, float],
    cf: dict[int, float],
    in_svd: bool,
    exclude: set[int],
    alpha: float | None = None,
) -> tuple[list[int], str | None, float]:
    """Quy trình "Dành cho bạn" (mục 5.3) trên dữ liệu huấn luyện.

    α theo số sách đã tương tác trong tập huấn luyện; ứng viên là top CB ∪ top CF; Min-Max;
    thiếu thì bổ sung CB (mọi sách) → Preference → Popularity. Không lọc tồn kho, không giới hạn
    tác giả (so sánh thuần thuật toán). Trả (danh sách, source của bước xếp hạng, α).
    `alpha`: α thử nghiệm (B21c, lưới α); None thì theo `hybrid.hybrid_alpha` (settings).
    """
    if alpha is None:
        alpha = hybrid.hybrid_alpha(num_books, in_svd)
    allowed = ctx.candidates - exclude
    cf = cf if alpha < 1 else {}
    limit = ctx.candidates_per_method
    pool = set(_top(cb, allowed, limit)) | set(_top(cf, allowed, limit))
    cb_pool = {i: s for i, s in cb.items() if i in pool}
    cf_pool = {i: s for i, s in cf.items() if i in pool}
    ranking = hybrid._rank(alpha, cb_pool, cf_pool, pool)

    ids = list(ranking.ids)
    for fallback in (
        lambda: _top(cb, allowed, len(allowed)),
        lambda: _preference(ctx, user_id, allowed),
        lambda: [i for i in ctx.pop_order if i in allowed],
    ):
        if len(ids) >= ctx.k:
            break
        seen = set(ids)
        ids.extend(i for i in fallback() if i not in seen)
    return ids[: ctx.k], ranking.source, alpha


# ===== Chạy đánh giá =====


@dataclass
class Collector:
    """Gom (precision, recall) theo (phương pháp, cấu hình, định nghĩa, nhóm)."""

    values: dict = field(default_factory=lambda: defaultdict(list))
    recommended: dict = field(default_factory=lambda: defaultdict(set))

    def add(self, method, config, relevance, group, metrics, ids):
        self.values[(method, config, relevance, group)].append(metrics)
        self.recommended[(method, config, relevance, group)].update(ids)


def _svd_models(matrix: RatingMatrix, tuned_params: dict | None):
    """SVD và mô hình chỉ có độ lệch (n_factors = 0) cho từng cấu hình, cùng ma trận huấn luyện.

    Chỉ mô hình `DEFAULT` (cấu hình hệ thống) có PureSVD, dùng cho bảng P/R; các mô hình khác chỉ
    dùng cho bảng RMSE.
    """
    default = dict(settings.RECOMMENDER["SVD_PARAMS"])
    configs = {DEFAULT: default}
    if tuned_params is not None:
        configs[TUNED] = {**default, **tuned_params}
    models = {}
    for name, params in configs.items():
        svd, _ = collaborative.fit_svd(matrix, params, puresvd=None if name == DEFAULT else False)
        bias, _ = collaborative.fit_svd(matrix, {**params, "n_factors": 0}, puresvd=False)
        models[name] = {"params": params, "svd": svd, "bias_only": bias}
    return models


def _rmse_rows(models: dict, split: Split, matrix: RatingMatrix) -> tuple[list[dict], int]:
    """RMSE trên các cặp kiểm tra mới có cả người dùng và sách trong mô hình SVD huấn luyện."""
    any_model = next(iter(models.values()))["svd"]
    pairs = sorted(
        (u, b, score)
        for (u, b), score in split.test_scores.items()
        if any_model.has_user(u) and any_model.has_book(b)
    )
    actual = [score for _, _, score in pairs]

    def predict(model):
        return [
            float(model.predict_rows(model.user_row(u), [model.book_row(b)])[0])
            for u, b, _ in pairs
        ]

    rows = [
        {
            "model": "global_mean",
            "config": NO_SVD,
            "rmse": rmse([any_model.global_mean] * len(pairs), actual),
            "rmse_train": rmse(
                [any_model.global_mean] * matrix.num_pairs, [s for _, _, s in matrix.pairs]
            ),
        }
    ]
    for name, entry in models.items():
        for kind in ("bias_only", "svd"):
            model = entry[kind]
            rows.append(
                {
                    "model": kind,
                    "config": name,
                    "rmse": rmse(predict(model), actual),
                    "rmse_train": collaborative.rmse_on_pairs(model, matrix.pairs),
                }
            )
    for row in rows:
        row["rmse"] = round(row["rmse"], 4) if not math.isnan(row["rmse"]) else None
        row["rmse_train"] = round(row["rmse_train"], 4)
        row["pairs"] = len(pairs)
    return rows, len(pairs)


def evaluate(*, tune: bool = True, seed: int | None = None, progress=None) -> dict:
    """Chạy toàn bộ đánh giá, trả dict kết quả (ghi file ở lệnh `evaluate_recommender`).

    `tune`: chạy GridSearchCV cho bảng RMSE (không ảnh hưởng bảng P/R). Thiếu dữ liệu cho SVD
    (ma trận huấn luyện chưa đủ ngưỡng mục 4.3) thì CF không có danh sách (P = R = 0), Hybrid
    dùng α = 1; kết quả ghi chú `svd_available = False`.
    """
    started = time.perf_counter()
    rec = settings.RECOMMENDER
    seed = rec["EVAL_SEED"] if seed is None else seed
    k = rec["EVAL_K"]
    min_score = rec["EVAL_RELEVANT_MIN_SCORE"]
    log = progress or (lambda message: None)

    split = split_interactions()
    log(f"Mốc chia: {split.cutoff.isoformat()} ({split.train_rows} dòng huấn luyện).")

    tfidf = content_based.build_tfidf_model()
    candidates = {int(i) for i in tfidf.book_ids}
    pop_rows, pop_mean = train_popularity_rows(split.cutoff, candidates)
    _, pop_order = popularity_order(pop_rows, pop_mean)

    matrix = collaborative.build_rating_matrix(split.train_scores)
    notes = []
    svd_available = True
    tuning = None
    try:
        collaborative.check_thresholds(matrix)
    except collaborative.InsufficientDataError as exc:
        svd_available = False
        notes.append(f"Không có mô hình SVD trên tập huấn luyện: {exc}")
    models = {}
    rmse_rows, rmse_pairs = [], 0
    if svd_available:
        if tune:
            log("Đang tinh chỉnh SVD bằng GridSearchCV...")
            tuning = tune_svd(matrix, rec["EVAL_SVD_PARAM_GRID"], rec["EVAL_CV_FOLDS"], seed)
        models = _svd_models(matrix, tuning["best_params"] if tuning else None)
        rmse_rows, rmse_pairs = _rmse_rows(models, split, matrix)

    # Dữ liệu theo người dùng, đều từ tập huấn luyện
    train_by_user = defaultdict(list)
    for s in split.train_scores:
        train_by_user[s.user_id].append(s)
    relevant = {REL_ALL: defaultdict(set), REL_MIN_SCORE: defaultdict(set)}
    for (user_id, book_id), score in split.test_scores.items():
        if book_id not in candidates or user_id not in train_by_user:
            continue
        relevant[REL_ALL][user_id].add(book_id)
        if score >= min_score:
            relevant[REL_MIN_SCORE][user_id].add(book_id)
    user_ids = sorted(relevant[REL_ALL])
    users = User.objects.in_bulk(user_ids)
    preferred = defaultdict(list)
    for user_id, category_id in (
        UserPreferredCategory.objects.filter(user_id__in=user_ids)
        .order_by("user_id", "category_id")
        .values_list("user_id", "category_id")
    ):
        preferred[user_id].append(category_id)
    category_books = defaultdict(set)
    for book_id, category_id in Book.categories.through.objects.filter(
        book_id__in=candidates
    ).values_list("book_id", "category_id"):
        category_books[category_id].add(book_id)

    ctx = Context(
        tfidf=tfidf,
        candidates=candidates,
        pop_rows=pop_rows,
        pop_mean=pop_mean,
        pop_order=pop_order,
        preferred=preferred,
        category_books=category_books,
        k=k,
        candidates_per_method=rec["CANDIDATES_PER_METHOD"],
    )

    system_model = models[DEFAULT]["svd"] if models else None
    collector = Collector()
    alphas = defaultdict(int)
    in_svd_users = 0
    log(f"Đang xếp hạng cho {len(user_ids)} người dùng...")
    for user_id in user_ids:
        scores = train_by_user[user_id]
        exclude = {s.book_id for s in scores}
        num_books = len(exclude)
        cb_raw = content_based.user_cb_scores(users[user_id], tfidf, scores=scores)
        cb = {i: s for i, s in cb_raw.items() if s > 0}
        in_svd = system_model is not None and system_model.has_user(user_id)
        in_svd_users += in_svd
        groups = [GROUP_ALL] + ([GROUP_CF] if in_svd else [])

        lists = {
            (POPULARITY, NO_SVD): rank_popularity(ctx, exclude),
            (CB, NO_SVD): rank_cb(ctx, cb, exclude),
        }
        cf = collaborative.user_cf_scores(users[user_id], system_model) if in_svd else {}
        lists[(CF, SYSTEM)] = rank_cf(ctx, cf, exclude)
        ids, _, alpha = rank_hybrid(ctx, user_id, num_books, cb, cf, in_svd, exclude)
        lists[(HYBRID, SYSTEM)] = ids
        alphas[alpha] += 1

        for relevance, by_user in relevant.items():
            targets = by_user.get(user_id)
            if not targets:
                continue
            for (method, config), ids in lists.items():
                metrics = precision_recall_at_k(ids, targets, k)
                for group in groups:
                    collector.add(method, config, relevance, group, metrics, ids)

    metric_rows = []
    for (method, config, relevance, group), values in sorted(
        collector.values.items(), key=lambda item: _row_order(item[0])
    ):
        precision, recall = mean_metrics(values)
        metric_rows.append(
            {
                "method": method,
                "config": config,
                "relevance": relevance,
                "group": group,
                "users": len(values),
                "precision_at_k": round(precision, 4),
                "recall_at_k": round(recall, 4),
                "coverage": round(
                    len(collector.recommended[(method, config, relevance, group)])
                    / len(candidates),
                    4,
                ),
            }
        )

    relevant_counts = {
        name: {
            "users": len(by_user),
            "mean_relevant_per_user": round(sum(len(v) for v in by_user.values()) / len(by_user), 2)
            if by_user
            else 0.0,
        }
        for name, by_user in relevant.items()
    }
    return {
        "k": k,
        "seed": seed,
        "test_ratio": rec["EVAL_TEST_RATIO"],
        "relevant_min_score": min_score,
        "split": split.summary(),
        "books": {"candidates": len(candidates)},
        "users": {
            "evaluated": len(user_ids),
            "in_svd_model": in_svd_users,
            "relevance": relevant_counts,
        },
        "svd_available": svd_available,
        "matrix": {
            "users": matrix.num_users,
            "books": matrix.num_books,
            "pairs": matrix.num_pairs,
            **matrix.summary(),
        },
        "svd_params": {name: entry["params"] for name, entry in models.items()},
        "puresvd_params": dict(system_model.ps_params) if system_model else None,
        "hybrid_alpha": dict(rec["HYBRID_ALPHA"]),
        "tuning": tuning,
        "hybrid_alpha_users": {str(a): n for a, n in sorted(alphas.items())},
        "metrics": metric_rows,
        "rmse": rmse_rows,
        "rmse_pairs": rmse_pairs,
        "notes": notes,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }


def _row_order(key):
    method, config, relevance, group = key
    return (
        [GROUP_ALL, GROUP_CF].index(group),
        [REL_ALL, REL_MIN_SCORE].index(relevance),
        METHODS.index(method),
        [NO_SVD, SYSTEM].index(config),
    )
