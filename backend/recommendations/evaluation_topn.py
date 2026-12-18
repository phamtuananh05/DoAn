"""Thử nghiệm cải thiện CF/Hybrid cho top-N, có tập kiểm định riêng (04-goi-y.md 11.6; B21c).

Giao thức (chống dùng tập kiểm tra để chọn):

- Mốc `T` giống B21 (`evaluation.split_interactions`). Trong các dòng trước `T`, chia tiếp theo
  thời gian: mốc `T_val` ở vị trí (1 − `EVAL_VALIDATION_RATIO`); dòng trước `T_val` là train',
  dòng trong `[T_val, T)` là tập kiểm định (validation, chỉ cặp mới như tập kiểm tra của B21).
- **Giai đoạn chọn** (`run_selection`) chỉ nhận phần chia của các dòng trước `T`: mọi mô hình học
  trên train', mọi lựa chọn (biến thể CF, rồi α của Hybrid) quyết định trên validation bằng
  `select_best`, hàm chỉ nhận các dòng kết quả validation. Tiêu chí: P@k (sách liên quan: mọi
  tương tác), bằng nhau thì R@k, vẫn bằng thì cấu hình đứng trước; mốc so sánh (SVD của
  Surprise, α của B21) luôn đứng đầu nên "không hơn thì giữ cấu hình mốc".
- **Đánh giá cuối** (`evaluate_test`): học lại cấu hình đã chọn trên toàn bộ dữ liệu trước `T`,
  đánh giá trên tập kiểm tra đúng một lần, cùng quy trình xếp hạng của B21.

Biến thể CF (cùng ma trận đã lọc 5/5 của `collaborative.build_rating_matrix`, nên cùng tập người
dùng đủ điều kiện CF):

a) SVD của Surprise với `SVD_PARAMS` (hệ thống ở B21, mốc so sánh): điểm r̂(u, i).
b) PureSVD (Cremonesi, Koren, Turrin, RecSys 2010): ma trận người dùng × sách, ô trống = 0, giá
   trị là điểm 1–5 hoặc nhị phân; `TruncatedSVD` của scikit-learn; điểm = hàng của tích tái tạo
   R·Vᵀ·V; số nhân tố trong `EVAL_PURESVD_FACTORS`.
c) Theo vector sách q_i của (a): điểm(u, i) = Σ_j w_uj · max(0, cos(q_i, q_j)) trên các sách j
   người dùng đã tương tác, w_uj là điểm quan tâm (giống "Người đọc sách này cũng thích").

Mốc so sánh cố định theo B21c (B21d đã áp dụng cấu hình chọn vào hệ thống): CF mốc là r̂ của
Surprise (`collaborative.rating_estimates`), α mốc lấy từ `EVAL_TOPN_REFERENCE_ALPHA` (không theo
`HYBRID_ALPHA`), nên chạy lại cho cùng kết quả với `reports/topn*` của B21c.

Chỉ đọc DB, không đổi mô hình đang dùng, không đổi settings; tất định (`EVAL_SEED`).
"""

import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from django.conf import settings

from accounts.models import User, UserPreferredCategory
from catalog.models import Book
from recommendations import collaborative, content_based
from recommendations import evaluation as ev
from recommendations.collaborative import RatingMatrix
from recommendations.scoring import InterestScore

# Họ biến thể CF
SVD_FAMILY = "svd"
PURESVD_FAMILY = "puresvd"
ITEM_FAMILY = "svd_item"
BASELINE_CF = "svd"
RATING_VALUES = "rating"
BINARY_VALUES = "binary"

# Nhóm người dùng theo số sách đã tương tác (mục 5.2)
LOW, MID, HIGH = "low", "mid", "high"

# Phương pháp trong bảng kiểm tra cuối (thứ tự cố định)
TEST_METHODS = (
    "popularity",
    "cb",
    "cf_current",
    "cf_chosen",
    "hybrid_current",
    "hybrid_chosen",
)
TOP_ALPHA_COMBOS = 5


# ===== Mô hình =====


@dataclass
class PureSvdModel:
    """PureSVD: điểm(u, ·) = r_u · Vᵀ · V, V là f vector suy biến phải đầu tiên."""

    user_ids: np.ndarray
    book_ids: np.ndarray
    scores: np.ndarray  # (số người dùng × số sách): ma trận tái tạo hạng f
    factors: int
    binary: bool
    _user_index: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self._user_index = {int(u): row for row, u in enumerate(self.user_ids)}

    def has_user(self, user_id: int) -> bool:
        return int(user_id) in self._user_index

    def user_scores(self, user_id: int) -> dict[int, float]:
        row = self._user_index.get(int(user_id))
        if row is None:
            return {}
        return {int(b): float(s) for b, s in zip(self.book_ids, self.scores[row], strict=True)}


def fit_puresvd(pairs, factors: int, binary: bool, seed: int) -> PureSvdModel:
    """PureSVD trên các cặp (user_id, book_id, điểm); ô trống = 0, nhị phân thì giá trị = 1.

    Tính bằng `collaborative.puresvd_factors` (cùng cách hệ thống dùng từ B21d), lưu cả ma trận
    tái tạo. Cần `factors < min(số người dùng, số sách)` (thử nghiệm không tự giảm số nhân tố).
    """
    user_ids = np.array(sorted({u for u, _, _ in pairs}), dtype=np.int64)
    book_ids = np.array(sorted({b for _, b, _ in pairs}), dtype=np.int64)
    if factors >= min(len(user_ids), len(book_ids)):
        raise ValueError(
            f"Số nhân tố {factors} phải nhỏ hơn min(số người dùng, số sách) = "
            f"{min(len(user_ids), len(book_ids))}."
        )
    user_factors, item_factors, _ = collaborative.puresvd_factors(
        pairs, user_ids, book_ids, factors, binary, seed
    )
    return PureSvdModel(user_ids, book_ids, user_factors @ item_factors.T, factors, binary)


@dataclass
class ItemFactorModel:
    """Điểm theo vector sách q_i: Σ_j w_j · max(0, cos(q_i, q_j)) trên lịch sử của người dùng."""

    book_ids: np.ndarray
    similarity: np.ndarray  # (số sách × số sách): cosine giữa các q_i
    _book_index: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self._book_index = {int(b): row for row, b in enumerate(self.book_ids)}

    @classmethod
    def from_qi(cls, book_ids, qi) -> "ItemFactorModel":
        return cls(
            np.asarray(book_ids), collaborative._item_similarity(np.asarray(qi, dtype=float))
        )

    def user_scores(self, history) -> dict[int, float]:
        """`history`: [(book_id, trọng số)]; sách không có trong mô hình bị bỏ qua."""
        rows, weights = [], []
        for book_id, weight in history:
            row = self._book_index.get(int(book_id))
            if row is not None:
                rows.append(row)
                weights.append(float(weight))
        if not rows:
            return {}
        positive = np.clip(self.similarity[rows], 0.0, None)
        scores = np.asarray(weights) @ positive
        return {int(b): float(s) for b, s in zip(self.book_ids, scores, strict=True)}


# ===== Biến thể CF =====


@dataclass
class CfVariant:
    key: str
    label: str
    family: str
    params: dict
    # user_id → điểm CF thô của mọi sách trong mô hình ({} nếu người dùng không có trong mô hình)
    scorer: Callable[[int], dict[int, float]]


def _puresvd_key(values: str, factors: int) -> str:
    return f"{PURESVD_FAMILY}_{values}_{factors}"


def _puresvd_label(values: str, factors: int) -> str:
    kind = "điểm 1–5" if values == RATING_VALUES else "nhị phân"
    return f"PureSVD ({kind}, f = {factors})"


def build_cf_variants(
    matrix: RatingMatrix,
    svd_model,
    train_by_user: dict[int, list[InterestScore]],
    factors_list,
    seed: int,
    only: set[str] | None = None,
) -> tuple[list[CfVariant], list[str]]:
    """Mọi biến thể CF (thứ tự cố định, mốc so sánh đứng đầu) trên cùng ma trận đã lọc.

    `only`: chỉ dựng các biến thể có khóa thuộc tập này (đánh giá cuối chỉ cần cấu hình đã
    chọn và mốc so sánh). Trả (biến thể, ghi chú cho cấu hình bị bỏ qua).
    """
    in_model = {u for u, _, _ in matrix.pairs}
    variants, notes = [], []

    def wanted(key):
        return only is None or key in only

    if wanted(BASELINE_CF):
        variants.append(
            CfVariant(
                BASELINE_CF,
                "SVD (Surprise)",
                SVD_FAMILY,
                dict(svd_model.params),
                lambda u: collaborative.rating_estimates(u, svd_model),
            )
        )
    limit = min(matrix.num_users, matrix.num_books)
    for values in (RATING_VALUES, BINARY_VALUES):
        for factors in factors_list:
            key = _puresvd_key(values, factors)
            if not wanted(key):
                continue
            if factors >= limit:
                notes.append(
                    f"Bỏ qua {_puresvd_label(values, factors)}: số nhân tố phải nhỏ hơn {limit}."
                )
                continue
            model = fit_puresvd(matrix.pairs, factors, values == BINARY_VALUES, seed)
            variants.append(
                CfVariant(
                    key,
                    _puresvd_label(values, factors),
                    PURESVD_FAMILY,
                    {"values": values, "factors": factors},
                    model.user_scores,
                )
            )
    if wanted(ITEM_FAMILY):
        item_model = ItemFactorModel.from_qi(svd_model.book_ids, svd_model.qi)

        def item_scorer(user_id, model=item_model):
            if user_id not in in_model:
                return {}
            return model.user_scores((s.book_id, s.score) for s in train_by_user.get(user_id, []))

        variants.append(
            CfVariant(
                ITEM_FAMILY,
                "SVD theo vector sách q_i",
                ITEM_FAMILY,
                {"cosine": "positive", "weights": "interest_score"},
                item_scorer,
            )
        )
    return variants, notes


# ===== Dữ liệu của một lần chia =====


@dataclass
class UserEval:
    user_id: int
    user: User
    scores: list[InterestScore]
    exclude: set[int]
    cb: dict[int, float]
    relevant: dict[str, set[int]]
    in_model: bool

    @property
    def num_books(self) -> int:
        return len(self.exclude)


@dataclass
class Fold:
    """Một lần chia (validation hoặc kiểm tra) và mọi thứ học từ phần huấn luyện của nó."""

    split: ev.Split
    ctx: ev.Context
    matrix: RatingMatrix
    svd_ok: bool
    svd_note: str
    train_by_user: dict[int, list[InterestScore]]
    users: list[UserEval]

    @property
    def num_candidates(self) -> int:
        return len(self.ctx.candidates)


def prepare_fold(split: ev.Split, tfidf) -> Fold:
    """Dữ liệu dùng chung khi xếp hạng, đều tính từ phần huấn luyện của `split` (như B21)."""
    rec = settings.RECOMMENDER
    min_score = rec["EVAL_RELEVANT_MIN_SCORE"]
    candidates = {int(i) for i in tfidf.book_ids}
    pop_rows, pop_mean = ev.train_popularity_rows(split.cutoff, candidates)
    _, pop_order = ev.popularity_order(pop_rows, pop_mean)
    matrix = collaborative.build_rating_matrix(split.train_scores)
    svd_ok, svd_note = True, ""
    try:
        collaborative.check_thresholds(matrix)
    except collaborative.InsufficientDataError as exc:
        svd_ok, svd_note = False, str(exc)
    in_model = {u for u, _, _ in matrix.pairs} if svd_ok else set()

    train_by_user = defaultdict(list)
    for s in split.train_scores:
        train_by_user[s.user_id].append(s)
    relevant = defaultdict(lambda: {ev.REL_ALL: set(), ev.REL_MIN_SCORE: set()})
    for (user_id, book_id), score in split.test_scores.items():
        if book_id not in candidates or user_id not in train_by_user:
            continue
        relevant[user_id][ev.REL_ALL].add(book_id)
        if score >= min_score:
            relevant[user_id][ev.REL_MIN_SCORE].add(book_id)
    user_ids = sorted(relevant)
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
    ctx = ev.Context(
        tfidf=tfidf,
        candidates=candidates,
        pop_rows=pop_rows,
        pop_mean=pop_mean,
        pop_order=pop_order,
        preferred=preferred,
        category_books=category_books,
        k=rec["EVAL_K"],
        candidates_per_method=rec["CANDIDATES_PER_METHOD"],
    )
    evals = []
    for user_id in user_ids:
        scores = train_by_user[user_id]
        cb_raw = content_based.user_cb_scores(users[user_id], tfidf, scores=scores)
        evals.append(
            UserEval(
                user_id=user_id,
                user=users[user_id],
                scores=scores,
                exclude={s.book_id for s in scores},
                cb={i: s for i, s in cb_raw.items() if s > 0},
                relevant=relevant[user_id],
                in_model=user_id in in_model,
            )
        )
    return Fold(split, ctx, matrix, svd_ok, svd_note, train_by_user, evals)


def alpha_group(num_books: int, in_model: bool) -> str:
    """Nhóm α của người dùng (mục 5.2): low dùng α = 1 (chỉ CB), mid 5–19 sách, high ≥ 20."""
    low, high = settings.RECOMMENDER["HYBRID_THRESHOLDS"]
    if not in_model or num_books < low:
        return LOW
    return MID if num_books < high else HIGH


def reference_alphas() -> tuple[float, float]:
    """α của cấu hình mốc B21 (trước B21d), không theo `HYBRID_ALPHA` đang dùng."""
    weights = settings.RECOMMENDER["EVAL_TOPN_REFERENCE_ALPHA"]
    return weights["mid"], weights["high"]


def _reference_alpha_of(u) -> float:
    """α của Hybrid mốc cho người dùng `u` (nhóm low vẫn theo `HYBRID_ALPHA["low"]` = 1)."""
    group = alpha_group(u.num_books, u.in_model)
    if group == LOW:
        return settings.RECOMMENDER["HYBRID_ALPHA"]["low"]
    mid, high = reference_alphas()
    return mid if group == MID else high


# ===== Chỉ số =====


def score_lists(fold: Fold, lists: dict[int, list[int]], user_ids=None) -> dict[str, dict]:
    """P@k, R@k (trung bình theo người dùng), độ phủ cho cả hai định nghĩa sách liên quan.

    `user_ids`: chỉ tính trên các người dùng này (None: mọi người được đánh giá). Không làm tròn.
    """
    k = fold.ctx.k
    out = {}
    for relevance in (ev.REL_ALL, ev.REL_MIN_SCORE):
        values, recommended = [], set()
        for u in fold.users:
            if user_ids is not None and u.user_id not in user_ids:
                continue
            targets = u.relevant[relevance]
            if not targets:
                continue
            ids = lists[u.user_id]
            values.append(ev.precision_recall_at_k(ids, targets, k))
            recommended.update(ids)
        precision, recall = ev.mean_metrics(values)
        out[relevance] = {
            "users": len(values),
            "precision_at_k": precision,
            "recall_at_k": recall,
            "coverage": len(recommended) / fold.num_candidates if fold.num_candidates else 0.0,
        }
    return out


def select_best(rows: list[dict]) -> dict:
    """Chọn cấu hình trên **kết quả validation**: P@k (mọi tương tác) cao nhất, bằng thì R@k,
    vẫn bằng thì dòng đứng trước (mốc so sánh luôn đứng đầu).

    Mỗi dòng có `metrics[REL_ALL]` với `precision_at_k`, `recall_at_k`. Hàm chỉ nhận các dòng này,
    không nhận dữ liệu nào khác.
    """
    if not rows:
        raise ValueError("Không có cấu hình nào để chọn.")
    best = rows[0]
    for row in rows[1:]:
        main, top = row["metrics"][ev.REL_ALL], best["metrics"][ev.REL_ALL]
        if (main["precision_at_k"], main["recall_at_k"]) > (
            top["precision_at_k"],
            top["recall_at_k"],
        ):
            best = row
    return best


# ===== Giai đoạn chọn (chỉ dữ liệu trước T) =====


def _cf_lists(fold: Fold, variant: CfVariant | None) -> dict[int, list[int]]:
    lists = {}
    for u in fold.users:
        cf = variant.scorer(u.user_id) if variant is not None and u.in_model else {}
        lists[u.user_id] = ev.rank_cf(fold.ctx, cf, u.exclude)
    return lists


def _hybrid_lists(fold: Fold, variant: CfVariant | None, alpha_of) -> dict[int, list[int]]:
    """Danh sách Hybrid của mọi người; `alpha_of(user)` trả α."""
    lists = {}
    for u in fold.users:
        cf = variant.scorer(u.user_id) if variant is not None and u.in_model else {}
        ids, _, _ = ev.rank_hybrid(
            fold.ctx, u.user_id, u.num_books, u.cb, cf, u.in_model, u.exclude, alpha=alpha_of(u)
        )
        lists[u.user_id] = ids
    return lists


def _alpha_grid_lists(fold: Fold, variant: CfVariant, grid) -> tuple[dict, dict]:
    """Danh sách Hybrid cho từng α của lưới (chỉ người nhóm mid/high), và danh sách nhóm low.

    Trả (lists_by_alpha: α → {user_id: ids}, low_lists: {user_id: ids}).
    """
    by_alpha = {alpha: {} for alpha in grid}
    low_lists = {}
    for u in fold.users:
        group = alpha_group(u.num_books, u.in_model)
        cf = variant.scorer(u.user_id) if u.in_model else {}
        if group == LOW:
            ids, _, _ = ev.rank_hybrid(
                fold.ctx, u.user_id, u.num_books, u.cb, cf, u.in_model, u.exclude
            )
            low_lists[u.user_id] = ids
            continue
        for alpha in grid:
            ids, _, _ = ev.rank_hybrid(
                fold.ctx, u.user_id, u.num_books, u.cb, cf, u.in_model, u.exclude, alpha=alpha
            )
            by_alpha[alpha][u.user_id] = ids
    return by_alpha, low_lists


def alpha_combos(grid, current: tuple[float, float]) -> list[tuple[float, float]]:
    """Mọi tổ hợp (α_mid, α_high) của lưới; cấu hình mốc đứng đầu (thắng khi bằng điểm)."""
    combos = [current]
    combos.extend((a, b) for a in grid for b in grid if (a, b) != current)
    return combos


def run_selection(split: ev.Split, tfidf, seed: int, progress=None) -> dict:
    """Giai đoạn chọn trên train'/validation. `split` là phần chia của các dòng trước `T`
    (`evaluation.split_by_time(..., end=T)`): hàm không đọc dòng nào từ `T` trở đi.
    """
    rec = settings.RECOMMENDER
    log = progress or (lambda message: None)
    fold = prepare_fold(split, tfidf)
    current = reference_alphas()
    result = {
        "split": split.summary(),
        "users": {
            "evaluated": len(fold.users),
            "in_cf_model": sum(u.in_model for u in fold.users),
            "alpha_groups": _group_counts(fold),
        },
        "matrix": _matrix_summary(fold.matrix),
        "svd_available": fold.svd_ok,
        "notes": [],
        "cf_variants": [],
        "chosen_cf": BASELINE_CF,
        "chosen_cf_label": "SVD (Surprise)",
        "hybrid": None,
        "chosen_alpha": {"mid": current[0], "high": current[1]},
    }
    if not fold.svd_ok:
        result["notes"].append(
            f"Không có mô hình CF trên train': {fold.svd_note} Giữ cấu hình mốc B21."
        )
        return result

    log(f"Validation: học trên train' (trước {split.cutoff.isoformat()}), {len(fold.users)} người.")
    svd_model, _ = collaborative.fit_svd(fold.matrix, puresvd=False)
    variants, notes = build_cf_variants(
        fold.matrix, svd_model, fold.train_by_user, rec["EVAL_PURESVD_FACTORS"], seed
    )
    result["notes"].extend(notes)
    rows = []
    for variant in variants:
        log(f"  CF: {variant.label}")
        rows.append(
            {
                "key": variant.key,
                "label": variant.label,
                "family": variant.family,
                "params": variant.params,
                "metrics": score_lists(fold, _cf_lists(fold, variant)),
            }
        )
    best_cf = select_best(rows)
    chosen = next(v for v in variants if v.key == best_cf["key"])
    result["cf_variants"] = rows
    result["chosen_cf"] = chosen.key
    result["chosen_cf_label"] = chosen.label

    log(f"  Hybrid: lưới α với CF {chosen.label}")
    grid = list(rec["EVAL_HYBRID_ALPHA_GRID"])
    by_alpha, low_lists = _alpha_grid_lists(fold, chosen, grid)
    groups = {
        g: {u.user_id for u in fold.users if alpha_group(u.num_books, u.in_model) == g}
        for g in (MID, HIGH)
    }
    combo_rows = []
    for a_mid, a_high in alpha_combos(grid, current):
        lists = dict(low_lists)
        lists.update({u: by_alpha[a_mid][u] for u in groups[MID]})
        lists.update({u: by_alpha[a_high][u] for u in groups[HIGH]})
        combo_rows.append(
            {
                "alpha_mid": a_mid,
                "alpha_high": a_high,
                "is_current": (a_mid, a_high) == current,
                "metrics": score_lists(fold, lists),
                "metrics_mid": score_lists(fold, lists, groups[MID]),
                "metrics_high": score_lists(fold, lists, groups[HIGH]),
            }
        )
    best_combo = select_best(combo_rows)
    reference = None
    if chosen.key != BASELINE_CF:
        # Tham khảo (không dùng để chọn): Hybrid của cấu hình mốc B21 trên validation
        baseline = next(v for v in variants if v.key == BASELINE_CF)
        reference = score_lists(fold, _hybrid_lists(fold, baseline, _reference_alpha_of))
    result["hybrid"] = {
        "cf": chosen.key,
        "grid": grid,
        "combos": combo_rows,
        "top": _top_combos(combo_rows, best_combo),
        "current_svd_reference": reference,
    }
    result["chosen_alpha"] = {"mid": best_combo["alpha_mid"], "high": best_combo["alpha_high"]}
    return result


def _top_combos(rows: list[dict], best: dict) -> list[dict]:
    """5 tổ hợp tốt nhất (thứ tự của `select_best`) và cấu hình mốc B21, kèm chênh lệch P@k,
    R@k so với tổ hợp được chọn."""
    order = sorted(
        range(len(rows)),
        key=lambda i: (
            -rows[i]["metrics"][ev.REL_ALL]["precision_at_k"],
            -rows[i]["metrics"][ev.REL_ALL]["recall_at_k"],
            i,
        ),
    )
    picked = [rows[i] for i in order[:TOP_ALPHA_COMBOS]]
    current = next(r for r in rows if r["is_current"])
    if current not in picked:
        picked.append(current)
    top = best["metrics"][ev.REL_ALL]
    out = []
    for row in picked:
        main = row["metrics"][ev.REL_ALL]
        out.append(
            {
                "alpha_mid": row["alpha_mid"],
                "alpha_high": row["alpha_high"],
                "is_current": row["is_current"],
                "is_chosen": row is best,
                "rank": order.index(rows.index(row)) + 1,
                "precision_at_k": main["precision_at_k"],
                "recall_at_k": main["recall_at_k"],
                "precision_gap": main["precision_at_k"] - top["precision_at_k"],
                "recall_gap": main["recall_at_k"] - top["recall_at_k"],
            }
        )
    return out


# ===== Đánh giá cuối trên tập kiểm tra =====


def evaluate_test(split: ev.Split, tfidf, chosen: dict, seed: int, progress=None) -> dict:
    """Học lại trên mọi dòng trước `T`, đánh giá trên tập kiểm tra một lần.

    `chosen`: {"cf": khóa biến thể, "alpha_mid": .., "alpha_high": ..} đã chọn trên validation.
    """
    rec = settings.RECOMMENDER
    log = progress or (lambda message: None)
    fold = prepare_fold(split, tfidf)
    log(f"Kiểm tra: học trên mọi dòng trước {split.cutoff.isoformat()}, {len(fold.users)} người.")
    notes = []
    baseline = chosen_variant = None
    if fold.svd_ok:
        svd_model, _ = collaborative.fit_svd(fold.matrix, puresvd=False)
        variants, skipped = build_cf_variants(
            fold.matrix,
            svd_model,
            fold.train_by_user,
            rec["EVAL_PURESVD_FACTORS"],
            seed,
            only={BASELINE_CF, chosen["cf"]},
        )
        notes.extend(skipped)
        by_key = {v.key: v for v in variants}
        baseline = by_key.get(BASELINE_CF)
        chosen_variant = by_key.get(chosen["cf"])
    else:
        notes.append(f"Không có mô hình CF trên tập huấn luyện: {fold.svd_note}")

    current = reference_alphas()
    weights = rec["HYBRID_ALPHA"]

    def chosen_alpha(u):
        group = alpha_group(u.num_books, u.in_model)
        if group == LOW:
            return weights["low"]
        return chosen["alpha_mid"] if group == MID else chosen["alpha_high"]

    lists = {
        "popularity": {u.user_id: ev.rank_popularity(fold.ctx, u.exclude) for u in fold.users},
        "cb": {u.user_id: ev.rank_cb(fold.ctx, u.cb, u.exclude) for u in fold.users},
        "cf_current": _cf_lists(fold, baseline),
        "cf_chosen": _cf_lists(fold, chosen_variant),
        "hybrid_current": _hybrid_lists(fold, baseline, _reference_alpha_of),
        "hybrid_chosen": _hybrid_lists(fold, chosen_variant, chosen_alpha),
    }
    labels = final_method_labels(chosen.get("cf_label", chosen["cf"]), chosen, current)
    rows = [
        {"method": m, "label": labels[m], "metrics": score_lists(fold, lists[m])}
        for m in TEST_METHODS
    ]
    return {
        "split": split.summary(),
        "users": {
            "evaluated": len(fold.users),
            "in_cf_model": sum(u.in_model for u in fold.users),
            "alpha_groups": _group_counts(fold),
        },
        "matrix": _matrix_summary(fold.matrix),
        "svd_available": fold.svd_ok,
        "methods": rows,
        "notes": notes,
    }


def final_method_labels(cf_label: str, chosen: dict, current: tuple[float, float]) -> dict:
    def alphas(mid, high):
        return f"α {_vn(mid)} / {_vn(high)}"

    return {
        "popularity": "Popularity",
        "cb": "Content-based",
        "cf_current": "CF: SVD (B21)",
        "cf_chosen": f"CF: {cf_label} (chọn)",
        "hybrid_current": f"Hybrid: SVD, {alphas(*current)} (B21)",
        "hybrid_chosen": (
            f"Hybrid: {cf_label}, {alphas(chosen['alpha_mid'], chosen['alpha_high'])} (chọn)"
        ),
    }


def _vn(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _group_counts(fold: Fold) -> dict[str, int]:
    counts = {LOW: 0, MID: 0, HIGH: 0}
    for u in fold.users:
        counts[alpha_group(u.num_books, u.in_model)] += 1
    return counts


def _matrix_summary(matrix: RatingMatrix) -> dict:
    return {
        "users": matrix.num_users,
        "books": matrix.num_books,
        "pairs": matrix.num_pairs,
        **matrix.summary(),
    }


# ===== Chạy toàn bộ =====


def run(*, seed: int | None = None, progress=None) -> dict:
    """Giao thức đầy đủ: chọn trên validation, rồi đánh giá cấu hình đã chọn trên test một lần."""
    started = time.perf_counter()
    rec = settings.RECOMMENDER
    seed = rec["EVAL_SEED"] if seed is None else seed
    log = progress or (lambda message: None)

    test_split = ev.split_interactions()
    # Chỉ các dòng trước T: tập kiểm tra không đi vào giai đoạn chọn
    validation_split = ev.split_by_time(rec["EVAL_VALIDATION_RATIO"], end=test_split.cutoff)
    log(
        f"Mốc T_val: {validation_split.cutoff.isoformat()}; mốc T: {test_split.cutoff.isoformat()}."
    )
    tfidf = content_based.build_tfidf_model()

    selection = run_selection(validation_split, tfidf, seed, progress=log)
    chosen = {
        "cf": selection["chosen_cf"],
        "cf_label": selection["chosen_cf_label"],
        "alpha_mid": selection["chosen_alpha"]["mid"],
        "alpha_high": selection["chosen_alpha"]["high"],
    }
    current = reference_alphas()
    chosen["cf_is_baseline"] = chosen["cf"] == BASELINE_CF
    chosen["alpha_is_current"] = (chosen["alpha_mid"], chosen["alpha_high"]) == current

    test = evaluate_test(test_split, tfidf, chosen, seed, progress=log)
    return {
        "k": rec["EVAL_K"],
        "seed": seed,
        "test_ratio": rec["EVAL_TEST_RATIO"],
        "validation_ratio": rec["EVAL_VALIDATION_RATIO"],
        "relevant_min_score": rec["EVAL_RELEVANT_MIN_SCORE"],
        "books": {"candidates": len(tfidf.book_ids)},
        "current": {
            "cf": BASELINE_CF,
            "svd_params": dict(rec["SVD_PARAMS"]),
            "alpha_mid": current[0],
            "alpha_high": current[1],
        },
        "validation": _rounded(selection),
        "chosen": chosen,
        "test": _rounded(test),
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }


def _rounded(value):
    """Làm tròn mọi số thực 4 chữ số khi ghi kết quả (việc chọn dùng giá trị chưa làm tròn)."""
    if isinstance(value, float):
        return round(value, 4)
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value
