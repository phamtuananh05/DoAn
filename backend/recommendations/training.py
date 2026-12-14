"""Điều phối huấn luyện mô hình gợi ý (04-goi-y.md mục 9.1, B19).

- **Chặn chạy trùng:** mỗi loại mô hình có một khóa Redis `rec:train_lock:{loại}` (giá trị là id
  lần chạy đang giữ, thời hạn `TRAINING_STALE_MINUTES`) lấy bằng `cache.add` (nguyên tử). Ngoài
  khóa, dòng `running` chưa treo trong `model_training_runs` cũng chặn lần chạy mới.
- **Lần chạy treo:** dòng `running` quá `TRAINING_STALE_MINUTES` được đánh dấu `failed` và khóa của
  nó được trả, nên không còn chặn lần huấn luyện mới. Kiểm tra mỗi khi lấy khóa và khi quản trị
  viên xem trạng thái, lịch sử.
- **Dọn file:** sau lần huấn luyện thành công, giữ file của mô hình đang dùng và
  `ARTIFACTS_KEEP_PREVIOUS` bản thành công gần nhất trước đó; xóa các file `.joblib` khác.
- **Gộp thay đổi sách:** `schedule_tfidf_retrain` lên lịch một lần tính lại TF-IDF sau
  `TFIDF_DEBOUNCE_SECONDS`, tính từ thay đổi đầu tiên; thay đổi trong khoảng đó gộp vào lần này.
- **Xóa dữ liệu mô phỏng:** `invalidate_svd_model` ngừng dùng mọi mô hình SVD đã huấn luyện.

Request không bao giờ huấn luyện: API chỉ tạo dòng `running` và gửi tác vụ Celery.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from recommendations import artifacts
from recommendations.models import ModelTrainingRun

logger = logging.getLogger(__name__)

TFIDF = ModelTrainingRun.ModelType.TFIDF
SVD = ModelTrainingRun.ModelType.SVD
MODEL_ALL = "all"
# Thứ tự huấn luyện khi chọn "all"
MODEL_TYPES = (TFIDF, SVD)

LOCK_KEY = "rec:train_lock:{model_type}"
# Đánh dấu đã có lần tính lại TF-IDF đang chờ (gộp thay đổi sách)
TFIDF_PENDING_KEY = "rec:tfidf:pending"
# Giá trị khóa trong lúc chưa có id lần chạy, hoặc khi giữ khóa để bảo trì
LOCK_PLACEHOLDER = "pending"


class TrainingRunningError(Exception):
    """Đang có lần huấn luyện cùng loại chạy."""

    def __init__(self, model_types):
        self.model_types = list(model_types)
        names = ", ".join(LABELS[t] for t in self.model_types)
        super().__init__(f"Đang có lần huấn luyện {names} chạy, vui lòng đợi hoàn tất.")


LABELS = {TFIDF: "TF-IDF", SVD: "SVD"}


def expand_model_types(model_type: str) -> list[str]:
    return list(MODEL_TYPES) if model_type == MODEL_ALL else [model_type]


def lock_key(model_type: str) -> str:
    return LOCK_KEY.format(model_type=model_type)


def _stale_minutes() -> int:
    return settings.RECOMMENDER["TRAINING_STALE_MINUTES"]


def _lock_timeout() -> int:
    return _stale_minutes() * 60


# ===== Khóa và lần chạy treo =====


def release_lock(model_type: str, owner) -> None:
    """Trả khóa nếu khóa vẫn do `owner` (id lần chạy hoặc LOCK_PLACEHOLDER) giữ."""
    key = lock_key(model_type)
    if cache.get(key) == owner:
        cache.delete(key)


def mark_stale_runs() -> list[int]:
    """Đánh dấu `failed` các lần chạy `running` quá `TRAINING_STALE_MINUTES`; trả id các dòng đó."""
    minutes = _stale_minutes()
    cutoff = timezone.now() - timedelta(minutes=minutes)
    stale = list(
        ModelTrainingRun.objects.filter(
            status=ModelTrainingRun.Status.RUNNING, started_at__lt=cutoff
        ).values_list("id", "model_type")
    )
    if not stale:
        return []
    ids = [run_id for run_id, _ in stale]
    ModelTrainingRun.objects.filter(pk__in=ids, status=ModelTrainingRun.Status.RUNNING).update(
        status=ModelTrainingRun.Status.FAILED,
        error_message=(
            f"Quá {minutes} phút không hoàn tất (tiến trình huấn luyện có thể đã dừng giữa chừng)."
        ),
        finished_at=timezone.now(),
    )
    for run_id, model_type in stale:
        release_lock(model_type, run_id)
        logger.warning("Đánh dấu lần huấn luyện %s (run %s) bị treo", model_type, run_id)
    return ids


def running_types() -> set[str]:
    """Các loại mô hình đang có lần chạy `running` (sau khi đã đánh dấu lần chạy treo)."""
    return set(
        ModelTrainingRun.objects.filter(status=ModelTrainingRun.Status.RUNNING).values_list(
            "model_type", flat=True
        )
    )


def acquire_locks(model_types) -> None:
    """Lấy khóa của mọi loại trong `model_types` (giá trị LOCK_PLACEHOLDER).

    Loại nào đang chạy (khóa bị giữ hoặc còn dòng `running` chưa treo) thì trả các khóa vừa lấy và
    ném TrainingRunningError kèm các loại đang chạy.
    """
    mark_stale_runs()
    running = running_types()
    acquired, busy = [], []
    for model_type in model_types:
        if model_type not in running and cache.add(
            lock_key(model_type), LOCK_PLACEHOLDER, timeout=_lock_timeout()
        ):
            acquired.append(model_type)
        else:
            busy.append(model_type)
    if busy:
        for model_type in acquired:
            release_lock(model_type, LOCK_PLACEHOLDER)
        raise TrainingRunningError(busy)


def start_runs(model_types, trigger: str, triggered_by=None) -> list[ModelTrainingRun]:
    """Lấy khóa rồi tạo một dòng `running` cho mỗi loại; khóa giữ id của dòng đó.

    Đang chạy thì ném TrainingRunningError, không tạo dòng nào.
    """
    model_types = list(model_types)
    acquire_locks(model_types)
    runs = []
    try:
        for model_type in model_types:
            run = ModelTrainingRun.objects.create(
                model_type=model_type,
                status=ModelTrainingRun.Status.RUNNING,
                trigger=trigger,
                triggered_by=triggered_by,
            )
            cache.set(lock_key(model_type), run.id, timeout=_lock_timeout())
            runs.append(run)
    except Exception:
        for run in runs:
            fail_run(run, "Không tạo được lần huấn luyện.")
        for model_type in model_types:
            release_lock(model_type, LOCK_PLACEHOLDER)
        raise
    return runs


def fail_run(run: ModelTrainingRun, message: str) -> None:
    """Đánh dấu `failed` một lần chạy chưa bắt đầu huấn luyện (ví dụ không gửi được tác vụ)."""
    artifacts.finish_run(
        run,
        status=ModelTrainingRun.Status.FAILED,
        error_message=message,
        finished_at=timezone.now(),
    )
    release_lock(run.model_type, run.id)


# ===== Huấn luyện =====


def _trainer(model_type: str):
    # Nạp trễ: content_based, collaborative nạp sklearn, Surprise
    if model_type == TFIDF:
        from recommendations.content_based import train_tfidf

        return train_tfidf
    from recommendations.collaborative import train_svd

    return train_svd


def execute_run(run: ModelTrainingRun) -> ModelTrainingRun:
    """Huấn luyện cho dòng `running` đã tạo bằng start_runs; luôn trả khóa khi xong.

    Lỗi huấn luyện được ném lại (dòng đã là `failed`). Thành công thì dọn file mô hình cũ.
    """
    try:
        result = _trainer(run.model_type)(run=run)
        if result.status == ModelTrainingRun.Status.SUCCESS:
            try:
                cleanup_artifacts(run.model_type)
            except OSError:
                logger.exception("Không dọn được file mô hình %s cũ", run.model_type)
        return result
    finally:
        release_lock(run.model_type, run.id)


def train_now(model_types, trigger: str, triggered_by=None) -> tuple[list, list[str]]:
    """Huấn luyện ngay trong tiến trình hiện tại (lệnh train_recommender, tác vụ định kỳ).

    Mỗi loại lấy khóa và chạy riêng: một loại đang chạy hoặc lỗi không chặn loại kia.
    Trả (các lần chạy đã hoàn tất, các thông báo lỗi).
    """
    done, errors = [], []
    for model_type in model_types:
        try:
            (run,) = start_runs([model_type], trigger, triggered_by)
        except TrainingRunningError as exc:
            errors.append(str(exc))
            logger.info("Bỏ qua huấn luyện %s: %s", model_type, exc)
            continue
        try:
            run = execute_run(run)
        except Exception as exc:
            errors.append(f"Huấn luyện {model_type} thất bại: {exc}")
            continue
        if run.status != ModelTrainingRun.Status.SUCCESS:
            errors.append(f"Huấn luyện {model_type} thất bại: {run.error_message}")
            continue
        done.append(run)
    return done, errors


# ===== Dọn file mô hình cũ =====


def cleanup_artifacts(model_type: str) -> list[str]:
    """Xóa file mô hình cũ của `model_type`; trả các đường dẫn đã xóa.

    Giữ file của mô hình đang dùng và `ARTIFACTS_KEEP_PREVIOUS` lần thành công gần nhất trước đó
    (theo `model_training_runs`). Không động vào file tạm `.tmp` và không sửa dòng nào trong DB.
    Gọi khi đang giữ khóa của loại này, nên không có lần huấn luyện cùng loại nào đang ghi file.
    """
    keep_previous = settings.RECOMMENDER["ARTIFACTS_KEEP_PREVIOUS"]
    successes = (
        ModelTrainingRun.objects.filter(
            model_type=model_type, status=ModelTrainingRun.Status.SUCCESS
        )
        .exclude(artifact_path="")
        .order_by("-finished_at", "-id")
        .values_list("artifact_path", flat=True)
    )
    # Dòng đầu là mô hình đang dùng (cùng thứ tự với artifacts.current_run)
    keep = set(successes[: keep_previous + 1])
    folder = artifacts.artifacts_root() / model_type
    if not folder.is_dir():
        return []
    deleted = []
    for path in sorted(folder.glob("*.joblib")):
        relative = f"{model_type}/{path.name}"
        if relative not in keep:
            path.unlink(missing_ok=True)
            deleted.append(relative)
    if deleted:
        logger.info("Đã xóa %s file mô hình %s cũ", len(deleted), model_type)
    return deleted


# ===== Tính lại TF-IDF khi sách thay đổi =====


def schedule_tfidf_retrain() -> bool:
    """Lên lịch tính lại TF-IDF sau `TFIDF_DEBOUNCE_SECONDS` (gộp các thay đổi trong khoảng đó).

    Đã có lần đang chờ thì không làm gì. Trả True nếu vừa lên lịch. Lỗi Redis/broker chỉ ghi log:
    việc sửa sách không bị ảnh hưởng, lần huấn luyện hằng ngày sẽ cập nhật mô hình.
    """
    from recommendations.tasks import debounced_tfidf_task

    delay = settings.RECOMMENDER["TFIDF_DEBOUNCE_SECONDS"]
    try:
        if not cache.add(TFIDF_PENDING_KEY, 1, timeout=delay):
            return False
    except Exception:
        logger.exception("Không lên lịch được việc tính lại TF-IDF (Redis)")
        return False
    try:
        debounced_tfidf_task.apply_async(countdown=delay)
    except Exception:
        logger.exception("Không gửi được tác vụ tính lại TF-IDF")
        cache.delete(TFIDF_PENDING_KEY)
        return False
    return True


def run_debounced_tfidf() -> ModelTrainingRun | None:
    """Chạy lần tính lại TF-IDF đã lên lịch (trigger `data_change`).

    TF-IDF đang chạy thì lên lịch lại thêm một khoảng: lần đang chạy có thể chưa thấy thay đổi.
    """
    cache.delete(TFIDF_PENDING_KEY)
    try:
        (run,) = start_runs([TFIDF], ModelTrainingRun.Trigger.DATA_CHANGE)
    except TrainingRunningError:
        logger.info("TF-IDF đang huấn luyện, lên lịch tính lại sau")
        schedule_tfidf_retrain()
        return None
    try:
        return execute_run(run)
    except Exception:
        # Dòng đã là failed, lỗi đã ghi log trong train_tfidf
        return run


# ===== Xóa dữ liệu mô phỏng =====


def invalidate_svd_model() -> int:
    """Ngừng dùng mọi mô hình SVD đã huấn luyện (gọi trong transaction xóa dữ liệu mô phỏng).

    Mô hình SVD chứa người dùng mô phỏng vừa bị xóa. Xóa trống `artifact_path` của các dòng
    `svd` thành công: `artifacts.current_run` bỏ qua dòng không có file nên `get_svd_model()` trả
    None, Hybrid dùng α = 1 (`source = cb`). Trả số dòng đã đổi.
    """
    from recommendations.services import invalidate_similar_cf_cache

    note = f"Ngừng dùng do xóa dữ liệu mô phỏng lúc {timezone.localtime():%d/%m/%Y %H:%M}."
    count = (
        ModelTrainingRun.objects.filter(model_type=SVD, status=ModelTrainingRun.Status.SUCCESS)
        .exclude(artifact_path="")
        .update(artifact_path="", error_message=note)
    )
    if count:
        transaction.on_commit(invalidate_similar_cf_cache)
    return count


# ===== API quản trị (03-api.md mục 10.3) =====


def start_manual_training(model_type: str, user) -> list[int]:
    """ "Huấn luyện lại ngay": tạo dòng `running` cho từng loại rồi gửi tác vụ Celery.

    Trả id các lần chạy. Đang chạy thì ném TrainingRunningError. Không gửi được tác vụ thì các
    dòng chưa gửi được đánh dấu `failed`, khóa được trả và lỗi được ném lại.
    """
    from recommendations.tasks import train_model_task

    runs = start_runs(expand_model_types(model_type), ModelTrainingRun.Trigger.MANUAL, user)
    for index, run in enumerate(runs):
        try:
            train_model_task.delay(run.id)
        except Exception:
            logger.exception("Không gửi được tác vụ huấn luyện run %s", run.id)
            for pending in runs[index:]:
                fail_run(pending, "Không gửi được tác vụ huấn luyện (Celery/Redis không phản hồi).")
            raise
    return [run.id for run in runs]


def recommender_status() -> dict:
    """Trạng thái cho trang "Mô hình gợi ý": mô hình đang dùng, lần chạy gần nhất mỗi loại,
    số liệu dữ liệu hiện tại, có lần nào đang chạy không. Lần chạy treo được đánh dấu trước."""
    from accounts.models import User
    from catalog.models import Book
    from interactions.models import UserInteraction

    mark_stale_runs()
    running = running_types()
    models = {}
    for model_type in MODEL_TYPES:
        latest = (
            ModelTrainingRun.objects.filter(model_type=model_type)
            .select_related("triggered_by")
            .order_by("-started_at", "-id")
            .first()
        )
        models[model_type] = {
            "current": artifacts.current_run(model_type),
            "latest": latest,
            "is_running": model_type in running,
        }
    return {
        "models": models,
        "data": {
            "num_customers": User.objects.filter(role=User.Role.CUSTOMER).count(),
            "num_active_books": Book.objects.filter(is_active=True).count(),
            "num_interactions": UserInteraction.objects.count(),
        },
        "is_running": bool(running),
    }


def training_runs(model_type: str | None = None):
    """Lịch sử huấn luyện, mới nhất trước (lần chạy treo được đánh dấu trước)."""
    mark_stale_runs()
    runs = ModelTrainingRun.objects.select_related("triggered_by").order_by("-started_at", "-id")
    if model_type:
        runs = runs.filter(model_type=model_type)
    return runs
