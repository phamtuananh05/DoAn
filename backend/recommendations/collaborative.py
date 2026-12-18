"""Collaborative Filtering: SVD của Surprise và PureSVD (04-goi-y.md mục 2, 4).

- Ma trận điểm: điểm quan tâm 1–5 của mọi cặp (người dùng, sách đang bán) từ
  `scoring.interest_scores`, gồm cả người dùng thật và người dùng mô phỏng. Lọc lặp đến khi ổn
  định: người dùng ≥ `CF_MIN_USER_BOOKS` sách, sách ≥ `CF_MIN_BOOK_USERS` người dùng. Vì vậy có
  trong mô hình nghĩa là đủ điều kiện dùng CF (mục 4.3).
- Chỉ huấn luyện khi (sau lọc) có ≥ `SVD_MIN_USERS` người dùng và ≥ `SVD_MIN_PAIRS` cặp; không
  đủ thì lần huấn luyện `failed`, mô hình cũ (nếu có) vẫn được dùng.
- Một lần huấn luyện dựng hai mô hình trên cùng ma trận đã lọc (B21d):
  - SVD của Surprise (`SVD_PARAMS`): r̂(u, i) cho RMSE, vector sách q_i cho "Người đọc sách này
    cũng thích" (mục 7);
  - PureSVD (`PURESVD_PARAMS`, Cremonesi và cộng sự, 2010): ma trận người dùng × sách, ô trống =
    0, giá trị nhị phân (hoặc điểm 1–5); điểm(u, ·) = r_u·Vᵀ·V, dùng cho "Dành cho bạn", giỏ
    hàng, cá nhân hóa tìm kiếm (`user_cf_scores`). B21c chọn cấu hình này trên tập kiểm định.
- Mô hình lưu ở `ARTIFACTS_DIR/svd/<thời gian>.joblib` dưới dạng mảng numpy (`p_u`, `q_i`, độ
  lệch, nhân tố PureSVD), không lưu đối tượng Surprise: nạp và dự đoán không cần Surprise.
  Request không bao giờ huấn luyện.
"""

import logging
import time
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from sklearn.decomposition import TruncatedSVD
from surprise import SVD, Dataset, Reader

from catalog.models import Book
from recommendations import artifacts
from recommendations.artifacts import TrainingError
from recommendations.content_based import top_k_similar
from recommendations.models import ModelTrainingRun
from recommendations.scoring import interest_scores
from recommendations.services import invalidate_similar_cf_cache

logger = logging.getLogger(__name__)

# 2: thêm nhân tố PureSVD (B21d); file phiên bản 1 nạp được, `ps_user`, `ps_item` = None
MODEL_VERSION = 2
MODEL_SUBDIR = "svd"
# Thang điểm quan tâm (mục 2.2): là định nghĩa của dữ liệu, không phải tham số tinh chỉnh
RATING_SCALE = (1, 5)


class InsufficientDataError(TrainingError):
    """Chưa đủ dữ liệu để huấn luyện SVD (mục 4.3); kèm ma trận đã lọc để ghi số liệu."""

    def __init__(self, message: str, matrix: "RatingMatrix"):
        super().__init__(message)
        self.matrix = matrix


# ===== Ma trận điểm =====


@dataclass
class RatingMatrix:
    # (user_id, book_id, điểm) sau khi lọc, sắp xếp theo (user_id, book_id)
    pairs: list[tuple[int, int, int]]
    raw_users: int
    raw_books: int
    raw_pairs: int
    # Số vòng lọc có loại bỏ dữ liệu
    filter_rounds: int

    @property
    def num_users(self) -> int:
        return len({u for u, _, _ in self.pairs})

    @property
    def num_books(self) -> int:
        return len({b for _, b, _ in self.pairs})

    @property
    def num_pairs(self) -> int:
        return len(self.pairs)

    @property
    def density(self) -> float:
        cells = self.num_users * self.num_books
        return self.num_pairs / cells if cells else 0.0

    def summary(self) -> dict:
        return {
            "raw_users": self.raw_users,
            "raw_books": self.raw_books,
            "raw_pairs": self.raw_pairs,
            "filter_rounds": self.filter_rounds,
            "density": round(self.density, 4),
        }


def filter_min_counts(
    scores: dict[tuple[int, int], int], min_user_books: int, min_book_users: int
) -> tuple[dict[tuple[int, int], int], int]:
    """Lọc lặp đến khi ổn định: bỏ người dùng dưới `min_user_books` sách, rồi sách dưới
    `min_book_users` người dùng; bỏ sách có thể làm người dùng tụt dưới ngưỡng nên lặp lại.

    Trả (cặp còn lại, số vòng có loại bỏ).
    """
    rounds = 0
    while True:
        users = Counter(u for u, _ in scores)
        kept = {k: v for k, v in scores.items() if users[k[0]] >= min_user_books}
        books = Counter(b for _, b in kept)
        kept = {k: v for k, v in kept.items() if books[k[1]] >= min_book_users}
        if len(kept) == len(scores):
            return kept, rounds
        scores = kept
        rounds += 1


def build_rating_matrix(scores=None) -> RatingMatrix:
    """Ma trận điểm cho SVD: sách đang bán, mọi người dùng có hành vi (thật và mô phỏng).

    Tài khoản quản trị không có hành vi (không ghi). Tài khoản bị khóa vẫn giữ: hành vi đã có
    là dữ liệu thật về sở thích. `scores`: điểm quan tâm đã tính sẵn (đánh giá thuật toán dùng
    điểm trên tập huấn luyện); None thì tính trên toàn bộ hành vi.
    """
    rec = settings.RECOMMENDER
    if scores is None:
        scores = interest_scores()
    active = set(Book.objects.filter(is_active=True).values_list("id", flat=True))
    raw = {(s.user_id, s.book_id): s.score for s in scores if s.book_id in active}
    kept, rounds = filter_min_counts(raw, rec["CF_MIN_USER_BOOKS"], rec["CF_MIN_BOOK_USERS"])
    return RatingMatrix(
        pairs=[(u, b, r) for (u, b), r in sorted(kept.items())],
        raw_users=len({u for u, _ in raw}),
        raw_books=len({b for _, b in raw}),
        raw_pairs=len(raw),
        filter_rounds=rounds,
    )


def check_thresholds(matrix: RatingMatrix) -> None:
    """Ngưỡng toàn hệ thống (mục 4.3), tính trên ma trận đã lọc."""
    rec = settings.RECOMMENDER
    min_users, min_pairs = rec["SVD_MIN_USERS"], rec["SVD_MIN_PAIRS"]
    if matrix.num_users < min_users or matrix.num_pairs < min_pairs:
        raise InsufficientDataError(
            f"Chưa đủ dữ liệu: {matrix.num_users} người dùng, {matrix.num_pairs} cặp "
            f"(cần ≥ {min_users} người dùng, ≥ {min_pairs} cặp).",
            matrix,
        )


# ===== Mô hình =====


@dataclass
class SvdModel:
    user_ids: np.ndarray  # id người dùng theo dòng của pu, bu (tăng dần)
    book_ids: np.ndarray  # id sách theo dòng của qi, bi (tăng dần)
    global_mean: float
    bu: np.ndarray  # độ lệch người dùng
    bi: np.ndarray  # độ lệch sách
    pu: np.ndarray  # (số người dùng × n_factors)
    qi: np.ndarray  # (số sách × n_factors)
    similar_ids: np.ndarray  # (số sách × k): id sách tương tự theo cosine q_i
    similar_scores: np.ndarray  # (số sách × k): cosine tương ứng (≤ 0 là không tương tự)
    params: dict = field(default_factory=dict)
    built_at: object = None
    version: int = MODEL_VERSION
    # PureSVD (cùng thứ tự hàng với user_ids, book_ids): điểm = ps_user[u] @ ps_item.T
    ps_user: np.ndarray | None = None  # (số người dùng × f) = R·Vᵀ
    ps_item: np.ndarray | None = None  # (số sách × f) = Vᵀ
    ps_params: dict = field(default_factory=dict)  # tham số và số nhân tố thực tế
    # Đường dẫn file (tương đối với ARTIFACTS_DIR), gán khi nạp
    artifact_path: str = ""
    _user_index: dict = field(default_factory=dict, repr=False)
    _book_index: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self._user_index = {int(i): row for row, i in enumerate(self.user_ids)}
        self._book_index = {int(i): row for row, i in enumerate(self.book_ids)}

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("_user_index", None)
        state.pop("_book_index", None)
        return state

    def __setstate__(self, state):
        # File mô hình cũ (phiên bản 1) chưa có PureSVD
        state.setdefault("ps_user", None)
        state.setdefault("ps_item", None)
        state.setdefault("ps_params", {})
        self.__dict__.update(state)
        self.__post_init__()

    @property
    def has_puresvd(self) -> bool:
        return self.ps_user is not None and self.ps_item is not None

    def user_row(self, user_id: int) -> int | None:
        return self._user_index.get(int(user_id))

    def book_row(self, book_id: int) -> int | None:
        return self._book_index.get(int(book_id))

    def has_user(self, user_id: int) -> bool:
        return int(user_id) in self._user_index

    def has_book(self, book_id: int) -> bool:
        return int(book_id) in self._book_index

    def predict_rows(self, user_row: int, book_rows) -> np.ndarray:
        """r̂(u, i) = μ + b_u + b_i + q_i·p_u, cắt về thang điểm (giống `SVD.predict`)."""
        book_rows = np.asarray(book_rows, dtype=np.int64)
        est = (
            self.global_mean
            + self.bu[user_row]
            + self.bi[book_rows]
            + self.qi[book_rows] @ self.pu[user_row]
        )
        return np.clip(est, *RATING_SCALE)

    def puresvd_rows(self, user_row: int, book_rows) -> np.ndarray:
        """Điểm PureSVD: hàng `user_row` của R·Vᵀ·V tại các cột `book_rows` (không có thang)."""
        book_rows = np.asarray(book_rows, dtype=np.int64)
        return self.ps_item[book_rows] @ self.ps_user[user_row]


def _item_similarity(qi: np.ndarray) -> np.ndarray:
    """Cosine giữa các vector sách q_i."""
    norms = np.linalg.norm(qi, axis=1, keepdims=True)
    unit = np.divide(qi, norms, out=np.zeros_like(qi), where=norms > 0)
    return unit @ unit.T


def puresvd_factors(
    pairs, user_ids, book_ids, n_factors: int, binary: bool, random_state: int
) -> tuple[np.ndarray, np.ndarray, int]:
    """PureSVD trên các cặp (user_id, book_id, điểm): ô trống = 0, nhị phân thì giá trị = 1.

    `user_ids`, `book_ids`: thứ tự hàng, cột của ma trận. `TruncatedSVD(algorithm="arpack")`:
    phân rã chính xác, vector khởi tạo theo `random_state` nên tất định. Số nhân tố thực tế =
    min(`n_factors`, min(số người dùng, số sách) − 1) (arpack cần nhỏ hơn kích thước ma trận).
    Trả (R·Vᵀ, Vᵀ, số nhân tố thực tế); điểm(u, ·) = (R·Vᵀ)[u] @ V.
    """
    user_row = {int(u): i for i, u in enumerate(user_ids)}
    book_col = {int(b): j for j, b in enumerate(book_ids)}
    factors = min(int(n_factors), min(len(user_row), len(book_col)) - 1)
    if factors < 1:
        raise TrainingError("Ma trận quá nhỏ để tính PureSVD.")
    matrix = np.zeros((len(user_row), len(book_col)), dtype=np.float64)
    for user_id, book_id, score in pairs:
        matrix[user_row[user_id], book_col[book_id]] = 1.0 if binary else float(score)
    svd = TruncatedSVD(n_components=factors, algorithm="arpack", random_state=random_state)
    # explained_variance_ratio_ (không dùng) chia cho 0 khi mọi cột không đổi (ví dụ lưới toàn 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        svd.fit(matrix)
    v = svd.components_  # (f × số sách), các hàng trực chuẩn
    return matrix @ v.T, v.T, factors


def fit_svd(
    matrix: RatingMatrix, params: dict | None = None, puresvd: dict | bool | None = None
) -> tuple[SvdModel, float]:
    """Huấn luyện Surprise SVD và PureSVD trên ma trận đã lọc. Trả (mô hình, giây của bước fit).

    `params` None thì dùng `SVD_PARAMS`; đánh giá thuật toán (B21) truyền tham số đã tinh chỉnh.
    `puresvd` None thì dùng `PURESVD_PARAMS`; False thì không tính PureSVD (mô hình chỉ dùng cho
    RMSE, hoặc mốc so sánh của B21c). Phần Surprise không phụ thuộc `puresvd`.
    """
    params = dict(settings.RECOMMENDER["SVD_PARAMS"] if params is None else params)
    frame = pd.DataFrame(matrix.pairs, columns=["user_id", "book_id", "score"])
    trainset = Dataset.load_from_df(frame, Reader(rating_scale=RATING_SCALE)).build_full_trainset()
    algo = SVD(**params)
    started = time.perf_counter()
    algo.fit(trainset)
    fit_seconds = time.perf_counter() - started

    # Sắp xếp lại theo id tăng dần (inner id của Surprise theo thứ tự xuất hiện)
    raw_users = np.array([trainset.to_raw_uid(i) for i in range(trainset.n_users)], dtype=np.int64)
    raw_books = np.array([trainset.to_raw_iid(i) for i in range(trainset.n_items)], dtype=np.int64)
    user_order, book_order = np.argsort(raw_users), np.argsort(raw_books)
    book_ids = raw_books[book_order]
    qi = np.asarray(algo.qi)[book_order]
    similar_ids, similar_scores = top_k_similar(
        _item_similarity(qi), book_ids, settings.RECOMMENDER["SIMILAR_BOOKS_STORED"]
    )
    model = SvdModel(
        user_ids=raw_users[user_order],
        book_ids=book_ids,
        global_mean=float(trainset.global_mean),
        bu=np.asarray(algo.bu)[user_order],
        bi=np.asarray(algo.bi)[book_order],
        pu=np.asarray(algo.pu)[user_order],
        qi=qi,
        similar_ids=similar_ids,
        similar_scores=similar_scores,
        params=params,
        built_at=timezone.now(),
    )
    if puresvd is not False:
        ps = dict(settings.RECOMMENDER["PURESVD_PARAMS"] if puresvd in (None, True) else puresvd)
        started = time.perf_counter()
        model.ps_user, model.ps_item, factors = puresvd_factors(
            matrix.pairs,
            model.user_ids,
            model.book_ids,
            ps["n_factors"],
            ps["binary"],
            ps["random_state"],
        )
        fit_seconds += time.perf_counter() - started
        model.ps_params = {**ps, "factors": factors}
    return model, fit_seconds


def rmse_on_pairs(model: SvdModel, pairs) -> float:
    """RMSE của dự đoán trên các cặp cho trước (ở đây: chính tập huấn luyện)."""
    errors = []
    for user_id, book_id, score in pairs:
        est = model.predict_rows(model.user_row(user_id), [model.book_row(book_id)])[0]
        errors.append(est - score)
    return float(np.sqrt(np.mean(np.square(errors)))) if errors else 0.0


def build_svd_model(matrix: RatingMatrix | None = None) -> tuple[SvdModel, RatingMatrix, float]:
    """Xây ma trận (nếu chưa có), kiểm tra ngưỡng, huấn luyện. Trả (mô hình, ma trận, giây fit)."""
    matrix = matrix if matrix is not None else build_rating_matrix()
    check_thresholds(matrix)
    model, fit_seconds = fit_svd(matrix)
    return model, matrix, fit_seconds


def save_model(model: SvdModel) -> str:
    """Ghi mô hình vào `ARTIFACTS_DIR/svd/` (nguyên tử). Trả đường dẫn tương đối ARTIFACTS_DIR."""
    return artifacts.save_artifact(model, MODEL_SUBDIR)


def train_svd(trigger: str = ModelTrainingRun.Trigger.MANUAL, triggered_by=None, run=None):
    """Huấn luyện SVD và ghi một dòng `model_training_runs` (mục 9.1).

    `run`: dòng `running` đã tạo sẵn (API, tác vụ Celery ở B19); không có thì tạo mới.
    Thành công: dòng `success` kèm `artifact_path`, số người dùng, số sách, số cặp (sau lọc) và
    `metrics`; mô hình mới được dùng ngay, bộ nhớ đệm `similar_cf` bị xóa sau khi commit.
    Lỗi (kể cả chưa đủ dữ liệu): dòng `failed` kèm `error_message`, mô hình cũ giữ nguyên, lỗi
    được ném lại cho nơi gọi. Dòng đã bị đánh dấu treo trong lúc chạy thì kết quả bị bỏ (không
    đổi mô hình, xóa file vừa ghi) và trả `run` ở trạng thái `failed`.

    `metrics.rmse_train` là RMSE của SVD Surprise trên **chính tập huấn luyện** (mức khớp dữ
    liệu), không phải kết quả đánh giá; đánh giá trên tập kiểm tra ở `evaluate_recommender`
    (B21). `metrics.puresvd_factors`: số nhân tố PureSVD thực tế (nhỏ hơn `PURESVD_PARAMS` khi
    ma trận nhỏ).
    """
    if run is None:
        run = ModelTrainingRun.objects.create(
            model_type=ModelTrainingRun.ModelType.SVD,
            status=ModelTrainingRun.Status.RUNNING,
            trigger=trigger,
            triggered_by=triggered_by,
        )
    started = time.perf_counter()
    try:
        model, matrix, fit_seconds = build_svd_model()
        artifact_path = save_model(model)
    except Exception as exc:
        fields = {
            "status": ModelTrainingRun.Status.FAILED,
            "error_message": str(exc) or exc.__class__.__name__,
            "finished_at": timezone.now(),
        }
        if isinstance(exc, InsufficientDataError):
            m = exc.matrix
            fields.update(
                num_users=m.num_users,
                num_books=m.num_books,
                num_interactions=m.num_pairs,
                metrics=m.summary(),
            )
            logger.warning("Bỏ qua huấn luyện SVD (run %s): %s", run.id, exc)
        else:
            logger.exception("Huấn luyện SVD thất bại (run %s)", run.id)
        artifacts.finish_run(run, **fields)
        raise

    promoted = artifacts.finish_run(
        run,
        status=ModelTrainingRun.Status.SUCCESS,
        artifact_path=artifact_path,
        num_users=matrix.num_users,
        num_books=matrix.num_books,
        num_interactions=matrix.num_pairs,
        metrics={
            **matrix.summary(),
            "rmse_train": round(rmse_on_pairs(model, matrix.pairs), 4),
            "puresvd_factors": model.ps_params["factors"],
            "fit_seconds": round(fit_seconds, 3),
            "build_seconds": round(time.perf_counter() - started, 3),
        },
        finished_at=timezone.now(),
    )
    if not promoted:
        artifacts.delete_artifact(artifact_path)
        logger.warning("Bỏ kết quả SVD (run %s): lần chạy đã bị đánh dấu treo", run.id)
        return run
    # Xóa sau khi commit để request khác không dựng lại bộ nhớ đệm từ mô hình cũ
    transaction.on_commit(invalidate_similar_cf_cache)
    return run


# ===== Nạp mô hình =====


def current_svd_run():
    return artifacts.current_run(ModelTrainingRun.ModelType.SVD)


def get_svd_model() -> SvdModel | None:
    """Mô hình SVD đang dùng; None nếu chưa huấn luyện thành công lần nào (dùng CB thay thế).

    Đường dẫn của lần thành công mới nhất đổi thì nạp lại file. Không huấn luyện ở đây.
    """
    return artifacts.load_model(ModelTrainingRun.ModelType.SVD)


# ===== Dùng mô hình =====


def _user_book_rows(user, model: SvdModel, candidate_ids):
    """(hàng người dùng, các hàng sách ứng viên có trong mô hình); người dùng không có → None."""
    user_row = model.user_row(getattr(user, "id", user))
    if user_row is None:
        return None, None
    if candidate_ids is None:
        return user_row, np.arange(len(model.book_ids))
    rows = [r for r in (model.book_row(i) for i in dict.fromkeys(candidate_ids)) if r is not None]
    return user_row, np.array(rows, dtype=np.int64)


def _scores_dict(model: SvdModel, rows, values) -> dict[int, float]:
    return {int(model.book_ids[r]): float(v) for r, v in zip(rows, values, strict=True)}


def rating_estimates(user, model: SvdModel, candidate_ids=None) -> dict[int, float]:
    """Điểm dự đoán r̂(u, i) của SVD Surprise (thang 1–5), cùng quy ước với `user_cf_scores`.

    Dùng cho RMSE, mốc so sánh của B21c và mô hình cũ chưa có PureSVD.
    """
    user_row, rows = _user_book_rows(user, model, candidate_ids)
    if user_row is None or rows.size == 0:
        return {}
    return _scores_dict(model, rows, model.predict_rows(user_row, rows))


def user_cf_scores(user, model: SvdModel, candidate_ids=None) -> dict[int, float]:
    """Điểm CF của người dùng cho các sách ứng viên (B17 dùng cho Hybrid): điểm PureSVD (B21d).

    - Chỉ sách có trong mô hình; `candidate_ids` None thì mọi sách trong mô hình.
    - Người dùng không có trong mô hình (chưa đủ điều kiện CF) trả {}: B17 dùng α = 1.
    - Không lọc (sách đã tương tác, ẩn, hết hàng do nơi gọi xử lý), không chuẩn hóa (Hybrid
      chuẩn hóa Min-Max, mục 5.1; điểm PureSVD có thể âm).
    - Mô hình cũ chưa có PureSVD: tạm dùng r̂ (`rating_estimates`) và ghi cảnh báo cho tới khi
      huấn luyện lại.
    """
    if not model.has_puresvd:
        logger.warning(
            "Mô hình SVD %s chưa có PureSVD: dùng tạm r̂, cần huấn luyện lại.",
            model.artifact_path or "(chưa lưu)",
        )
        return rating_estimates(user, model, candidate_ids)
    user_row, rows = _user_book_rows(user, model, candidate_ids)
    if user_row is None or rows.size == 0:
        return {}
    return _scores_dict(model, rows, model.puresvd_rows(user_row, rows))


def similar_book_ids(book_id: int, model: SvdModel) -> list[tuple[int, float]]:
    """ "Người đọc sách này cũng thích": top sách theo cosine q_i đã tính sẵn, chưa lọc.

    Chỉ giữ cosine > 0, không gồm chính nó. Sách không có trong mô hình (ít hơn
    `CF_MIN_BOOK_USERS` người dùng lúc huấn luyện, hoặc thêm sau đó) trả [] để dùng CB.
    """
    row = model.book_row(book_id)
    if row is None:
        return []
    pairs = zip(model.similar_ids[row], model.similar_scores[row], strict=True)
    return [(int(i), float(s)) for i, s in pairs if s > 0]
