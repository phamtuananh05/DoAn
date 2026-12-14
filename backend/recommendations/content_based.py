"""Content-based Filtering bằng TF-IDF (04-goi-y.md mục 3; bộ vector tìm kiếm ở mục 8).

Một lần huấn luyện `tfidf` tạo hai bộ vectorizer + ma trận trên cùng tập sách đang bán:
- bộ CB: văn bản giữ dấu, dùng cho sách tương tự và hồ sơ người dùng;
- bộ tìm kiếm: cùng văn bản đã bỏ dấu, dùng cho tìm kiếm (B18).

Mô hình lưu ở `ARTIFACTS_DIR/tfidf/<thời gian>.joblib`; mô hình đang dùng là dòng
`model_training_runs` loại `tfidf` thành công mới nhất. Request không bao giờ huấn luyện.
"""

import logging
import os
import threading
import time
from dataclasses import dataclass, field

import joblib
import numpy as np
from django.conf import settings
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from scipy import sparse
from scipy.sparse import linalg as sparse_linalg
from sklearn.feature_extraction.text import TfidfVectorizer

from accounts.models import UserPreferredCategory
from catalog.models import Book, BookAuthor
from recommendations.models import ModelTrainingRun
from recommendations.scoring import interest_scores
from recommendations.services import invalidate_similar_cb_cache
from recommendations.text import normalize_text

logger = logging.getLogger(__name__)

MODEL_VERSION = 1
MODEL_SUBDIR = "tfidf"
# Ranh giới giữa các trường (và các lần lặp của một trường): không tạo bigram qua ranh giới
SEGMENT_SEPARATOR = "\n"


class TrainingError(Exception):
    """Lỗi huấn luyện có thông báo cho quản trị viên (tiếng Việt)."""


class SyllableAnalyzer:
    """Tách n-gram âm tiết **trong từng đoạn** (đoạn cách nhau bởi SEGMENT_SEPARATOR).

    Văn bản đã chuẩn hóa nên âm tiết cách nhau đúng một khoảng trắng và giữ cả âm tiết một
    ký tự ("y học", "ở"). Tách theo đoạn để không sinh bigram nối cuối tên sách với đầu tên
    tác giả, hay nối hai lần lặp của cùng một trường.
    Là lớp ở mức module để joblib lưu và nạp được.
    """

    def __init__(self, ngram_range=(1, 2)):
        self.ngram_range = tuple(ngram_range)

    def __call__(self, document: str) -> list[str]:
        low, high = self.ngram_range
        grams = []
        for segment in document.split(SEGMENT_SEPARATOR):
            tokens = segment.split()
            for n in range(low, high + 1):
                grams.extend(" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1))
        return grams


def make_vectorizer() -> TfidfVectorizer:
    """TfidfVectorizer theo `TFIDF_PARAMS` (mục 3.3).

    Chữ thường, tách âm tiết đã xử lý ở bước tiền xử lý và SyllableAnalyzer (thay cho
    `token_pattern`); `norm="l2"` để Cosine chỉ còn là tích vô hướng.
    """
    params = dict(settings.RECOMMENDER["TFIDF_PARAMS"])
    analyzer = SyllableAnalyzer(params.pop("ngram_range"))
    return TfidfVectorizer(
        analyzer=analyzer, lowercase=False, norm="l2", dtype=np.float32, **params
    )


# ===== Văn bản của sách (mục 3.1) =====


def content_queryset():
    """Sách kèm NXB, tác giả (theo thứ tự nhập), thể loại (theo tên): tránh truy vấn N+1."""
    return Book.objects.select_related("publisher").prefetch_related(
        Prefetch(
            "bookauthor_set",
            queryset=BookAuthor.objects.select_related("author").order_by("id"),
        ),
        "categories",
    )


def book_document(book: Book, *, accentless: bool = False) -> str:
    """Ghép văn bản của sách: mỗi trường lặp theo `CB_FIELD_WEIGHTS`, mỗi lần lặp một đoạn.

    Từ dừng chỉ loại ở mô tả; tên sách, tác giả, thể loại, NXB giữ nguyên.
    """
    weights = settings.RECOMMENDER["CB_FIELD_WEIGHTS"]
    authors = " ".join(ba.author.name for ba in book.bookauthor_set.all())
    categories = " ".join(sorted(c.name for c in book.categories.all()))
    fields = {
        "title": normalize_text(book.title, accentless=accentless),
        "authors": normalize_text(authors, accentless=accentless),
        "categories": normalize_text(categories, accentless=accentless),
        "publisher": normalize_text(book.publisher.name, accentless=accentless),
        "description": normalize_text(
            book.description, accentless=accentless, remove_stopwords=True
        ),
    }
    segments = []
    for name, text in fields.items():
        if text:
            segments.extend([text] * weights[name])
    return SEGMENT_SEPARATOR.join(segments)


# ===== Mô hình =====


@dataclass
class TfidfModel:
    book_ids: np.ndarray  # id sách theo thứ tự dòng ma trận (tăng dần)
    cb_vectorizer: TfidfVectorizer
    cb_matrix: sparse.csr_matrix
    search_vectorizer: TfidfVectorizer
    search_matrix: sparse.csr_matrix
    similar_ids: np.ndarray  # (số sách × k): id sách tương tự, xếp giảm dần theo điểm
    similar_scores: np.ndarray  # (số sách × k): điểm Cosine tương ứng
    max_updated_at: object = None  # chỉ để tham khảo, không dùng để quyết định huấn luyện lại
    built_at: object = None
    version: int = MODEL_VERSION
    # Đường dẫn file (tương đối với ARTIFACTS_DIR), gán khi nạp
    artifact_path: str = ""
    _index: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self._index = {int(book_id): row for row, book_id in enumerate(self.book_ids)}

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("_index", None)
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self.__post_init__()

    def row_of(self, book_id: int) -> int | None:
        return self._index.get(int(book_id))

    def __contains__(self, book_id) -> bool:
        return int(book_id) in self._index


def rank_scores(scores: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Chỉ số sắp xếp theo điểm giảm dần, cùng điểm thì id tăng dần (kết quả tất định)."""
    return np.lexsort((ids, -scores))


def _top_similar(matrix: sparse.csr_matrix, ids: np.ndarray, k: int):
    """Top k sách tương tự cho mỗi sách (không gồm chính nó)."""
    sims = (matrix @ matrix.T).toarray()
    n = len(ids)
    np.fill_diagonal(sims, -np.inf)
    k = min(k, n - 1)
    top_ids = np.empty((n, k), dtype=np.int64)
    top_scores = np.empty((n, k), dtype=np.float32)
    for row in range(n):
        order = rank_scores(sims[row], ids)[:k]
        top_ids[row] = ids[order]
        top_scores[row] = sims[row, order]
    return top_ids, top_scores


def build_tfidf_model() -> TfidfModel:
    """Huấn luyện hai bộ vector trên các sách đang bán, tính sẵn top sách tương tự."""
    books = list(content_queryset().filter(is_active=True).order_by("id"))
    if len(books) < 2:
        raise TrainingError("Cần ít nhất 2 sách đang bán để huấn luyện TF-IDF.")

    ids = np.array([b.id for b in books], dtype=np.int64)
    cb_vectorizer = make_vectorizer()
    search_vectorizer = make_vectorizer()
    try:
        cb_matrix = cb_vectorizer.fit_transform([book_document(b) for b in books]).tocsr()
        search_matrix = search_vectorizer.fit_transform(
            [book_document(b, accentless=True) for b in books]
        ).tocsr()
    except ValueError as exc:
        # Ví dụ max_df loại hết mọi term khi quá ít sách
        raise TrainingError(f"Không tạo được bộ từ vựng TF-IDF: {exc}") from exc

    similar_ids, similar_scores = _top_similar(
        cb_matrix, ids, settings.RECOMMENDER["SIMILAR_BOOKS_STORED"]
    )
    return TfidfModel(
        book_ids=ids,
        cb_vectorizer=cb_vectorizer,
        cb_matrix=cb_matrix,
        search_vectorizer=search_vectorizer,
        search_matrix=search_matrix,
        similar_ids=similar_ids,
        similar_scores=similar_scores,
        max_updated_at=max(b.updated_at for b in books),
        built_at=timezone.now(),
    )


def _artifacts_root():
    return settings.ARTIFACTS_DIR.resolve()


def save_model(model: TfidfModel) -> str:
    """Ghi mô hình qua file tạm rồi đổi tên (nguyên tử). Trả đường dẫn tương đối ARTIFACTS_DIR."""
    folder = _artifacts_root() / MODEL_SUBDIR
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{model.built_at:%Y%m%dT%H%M%S%f}.joblib"
    target = folder / name
    tmp = folder / f".{name}.tmp"
    try:
        joblib.dump(model, tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return f"{MODEL_SUBDIR}/{name}"


def train_tfidf(trigger: str = ModelTrainingRun.Trigger.MANUAL, triggered_by=None):
    """Huấn luyện TF-IDF và ghi một dòng `model_training_runs` (mục 9.1).

    Thành công: dòng `success` kèm `artifact_path`; mô hình mới được dùng ngay và bộ nhớ đệm
    sách tương tự bị xóa. Lỗi: dòng `failed` kèm `error_message`, mô hình cũ giữ nguyên,
    lỗi được ném lại cho nơi gọi.
    """
    run = ModelTrainingRun.objects.create(
        model_type=ModelTrainingRun.ModelType.TFIDF,
        status=ModelTrainingRun.Status.RUNNING,
        trigger=trigger,
        triggered_by=triggered_by,
    )
    started = time.perf_counter()
    try:
        model = build_tfidf_model()
        artifact_path = save_model(model)
    except Exception as exc:
        run.status = ModelTrainingRun.Status.FAILED
        run.error_message = str(exc) or exc.__class__.__name__
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error_message", "finished_at"])
        logger.exception("Huấn luyện TF-IDF thất bại (run %s)", run.id)
        raise

    run.status = ModelTrainingRun.Status.SUCCESS
    run.artifact_path = artifact_path
    run.num_books = len(model.book_ids)
    run.metrics = {
        "vocab_size": len(model.cb_vectorizer.vocabulary_),
        "search_vocab_size": len(model.search_vectorizer.vocabulary_),
        "build_seconds": round(time.perf_counter() - started, 3),
    }
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "artifact_path", "num_books", "metrics", "finished_at"])
    # Xóa sau khi commit để request khác không dựng lại bộ nhớ đệm từ mô hình cũ
    transaction.on_commit(invalidate_similar_cb_cache)
    return run


# ===== Nạp mô hình (giữ trong bộ nhớ tiến trình) =====

_loaded_lock = threading.Lock()
_loaded: dict = {"path": None, "model": None}


def current_tfidf_run():
    return (
        ModelTrainingRun.objects.filter(
            model_type=ModelTrainingRun.ModelType.TFIDF,
            status=ModelTrainingRun.Status.SUCCESS,
        )
        .exclude(artifact_path="")
        .order_by("-finished_at", "-id")
        .first()
    )


def get_tfidf_model() -> TfidfModel | None:
    """Mô hình TF-IDF đang dùng; None nếu chưa huấn luyện thành công lần nào.

    Mỗi lần gọi đọc đường dẫn của lần huấn luyện thành công mới nhất (một truy vấn);
    đường dẫn đổi (tiến trình khác vừa huấn luyện) thì nạp lại file. Không huấn luyện ở đây.
    """
    run = current_tfidf_run()
    if run is None:
        return None
    path = run.artifact_path
    with _loaded_lock:
        if _loaded["path"] == path:
            return _loaded["model"]
    root = _artifacts_root()
    full_path = (root / path).resolve()
    if not full_path.is_relative_to(root) or not full_path.is_file():
        logger.error("Không tìm thấy file mô hình TF-IDF: %s", path)
        return None
    model = joblib.load(full_path)
    model.artifact_path = path
    with _loaded_lock:
        _loaded["path"], _loaded["model"] = path, model
    return model


def clear_loaded_model() -> None:
    """Bỏ mô hình đang giữ trong bộ nhớ (dùng trong test)."""
    with _loaded_lock:
        _loaded["path"], _loaded["model"] = None, None


# ===== Sách tương tự (mục 3.4) =====


def similar_book_ids(book_id: int, model: TfidfModel, *, full: bool = False):
    """Xếp hạng CB các sách tương tự `book_id`, chưa lọc: list[(book_id, điểm)].

    - Sách có trong mô hình: dùng top `SIMILAR_BOOKS_STORED` đã tính sẵn (`full=True`: mọi sách).
    - Sách chưa có (thêm hoặc hiện lại sau lần huấn luyện): vector hóa văn bản của sách bằng
      vectorizer đã huấn luyện, so với mọi sách trong mô hình.
    Chỉ giữ sách có điểm > 0 (có nội dung chung), không gồm chính nó.
    """
    row = model.row_of(book_id)
    if row is not None and not full:
        pairs = zip(model.similar_ids[row], model.similar_scores[row], strict=True)
        return [(int(i), float(s)) for i, s in pairs if s > 0]

    if row is not None:
        vector = model.cb_matrix[row]
    else:
        book = content_queryset().filter(pk=book_id).first()
        if book is None:
            return []
        vector = model.cb_vectorizer.transform([book_document(book)])
    scores = (vector @ model.cb_matrix.T).toarray().ravel()
    ranked = [
        (int(model.book_ids[i]), float(scores[i]))
        for i in rank_scores(scores, model.book_ids)
        if scores[i] > 0 and int(model.book_ids[i]) != book_id
    ]
    return ranked if full else ranked[: settings.RECOMMENDER["SIMILAR_BOOKS_STORED"]]


# ===== Hồ sơ người dùng (mục 3.5) =====


def user_profile_vector(user, model: TfidfModel):
    """Hồ sơ sở thích: trung bình có trọng số vector các sách đã tương tác + thể loại quan tâm.

    - Trọng số sách = điểm quan tâm (mục 2.2); bỏ sách đánh giá dưới `CB_PROFILE_MIN_RATING`.
    - Lấy `CB_PROFILE_RECENT_BOOKS` sách khác nhau có trong mô hình, tương tác gần nhất trước.
    - Mỗi thể loại quan tâm cộng vector tên thể loại với trọng số `CB_PREFERRED_CATEGORY_WEIGHT`.
    Trả None nếu hồ sơ rỗng.
    """
    rec = settings.RECOMMENDER
    min_rating = rec["CB_PROFILE_MIN_RATING"]
    scores = [
        s
        for s in interest_scores([user.id])
        if s.book_id in model and (s.rating is None or s.rating >= min_rating)
    ]
    scores.sort(key=lambda s: (s.last_at, s.book_id), reverse=True)
    scores = scores[: rec["CB_PROFILE_RECENT_BOOKS"]]

    category_names = list(
        UserPreferredCategory.objects.filter(user=user)
        .order_by("category_id")
        .values_list("category__name", flat=True)
    )

    parts, weights = [], []
    for s in scores:
        parts.append(model.cb_matrix[model.row_of(s.book_id)] * s.score)
        weights.append(s.score)
    if category_names:
        category_weight = rec["CB_PREFERRED_CATEGORY_WEIGHT"]
        vectors = model.cb_vectorizer.transform([normalize_text(n) for n in category_names])
        parts.append(sparse.csr_matrix(vectors.sum(axis=0)) * category_weight)
        weights.append(category_weight * len(category_names))
    if not parts:
        return None
    profile = sum(parts[1:], parts[0]) / sum(weights)
    if sparse_linalg.norm(profile) == 0:
        return None
    return profile


def user_cb_scores(user, model: TfidfModel, candidate_ids=None) -> dict[int, float]:
    """Điểm CB = Cosine(hồ sơ người dùng, vector sách), chưa lọc, chưa chuẩn hóa.

    `candidate_ids` None thì tính cho mọi sách trong mô hình. Hồ sơ rỗng trả {}.
    """
    profile = user_profile_vector(user, model)
    if profile is None:
        return {}
    norm = sparse_linalg.norm(profile)
    cosine = (profile @ model.cb_matrix.T).toarray().ravel() / norm
    if candidate_ids is None:
        rows = range(len(model.book_ids))
    else:
        rows = [r for r in (model.row_of(i) for i in candidate_ids) if r is not None]
    return {int(model.book_ids[r]): float(cosine[r]) for r in rows}


# ===== Tìm kiếm (mục 8; B18 dùng) =====


def search_similarity(keyword: str, model: TfidfModel) -> list[tuple[int, float]]:
    """Cosine giữa từ khóa (chuẩn hóa, bỏ dấu) và vector tìm kiếm của sách, giảm dần, điểm > 0."""
    query = normalize_text(keyword, accentless=True)
    if not query:
        return []
    scores = (model.search_vectorizer.transform([query]) @ model.search_matrix.T).toarray().ravel()
    order = rank_scores(scores, model.book_ids)
    return [(int(model.book_ids[i]), float(scores[i])) for i in order if scores[i] > 0]
