"""Tác vụ Celery huấn luyện mô hình gợi ý (04-goi-y.md mục 9.1). Logic nằm trong training.py."""

import logging

from celery import shared_task
from django.conf import settings

from recommendations import training
from recommendations.models import ModelTrainingRun

logger = logging.getLogger(__name__)

# Celery dừng tác vụ quá TRAINING_STALE_MINUTES (lúc đó dòng running cũng bị coi là treo).
# Giới hạn mềm sớm hơn 30 giây để train_* kịp ghi `failed` và trả khóa.
_HARD_LIMIT = settings.RECOMMENDER["TRAINING_STALE_MINUTES"] * 60
_SOFT_LIMIT = max(_HARD_LIMIT - 30, 1)


@shared_task(soft_time_limit=_SOFT_LIMIT, time_limit=_HARD_LIMIT)
def train_model_task(run_id: int) -> str | None:
    """Huấn luyện cho dòng `running` do API tạo sẵn ("Huấn luyện lại ngay")."""
    run = ModelTrainingRun.objects.filter(pk=run_id).first()
    if run is None or run.status != ModelTrainingRun.Status.RUNNING:
        # Dòng đã bị đánh dấu treo trước khi worker nhận tác vụ
        logger.warning("Bỏ qua tác vụ huấn luyện run %s: không còn ở trạng thái running", run_id)
        if run is not None:
            training.release_lock(run.model_type, run.id)
        return None
    try:
        run = training.execute_run(run)
    except Exception:
        # Dòng đã là failed, lỗi đã ghi log trong train_*
        run.refresh_from_db()
    return run.status


@shared_task(soft_time_limit=_SOFT_LIMIT, time_limit=_HARD_LIMIT)
def scheduled_training_task() -> dict:
    """Huấn luyện TF-IDF rồi SVD hằng ngày (Celery Beat, `DAILY_TRAINING_TIME`).

    Loại đang chạy thì bỏ qua; một loại lỗi không chặn loại kia.
    """
    done, errors = training.train_now(training.MODEL_TYPES, ModelTrainingRun.Trigger.SCHEDULE)
    for message in errors:
        logger.warning("Huấn luyện định kỳ: %s", message)
    return {"run_ids": [run.id for run in done], "errors": errors}


@shared_task(soft_time_limit=_SOFT_LIMIT, time_limit=_HARD_LIMIT)
def debounced_tfidf_task() -> int | None:
    """Tính lại TF-IDF sau khi sách thay đổi (gộp thay đổi trong `TFIDF_DEBOUNCE_SECONDS`)."""
    run = training.run_debounced_tfidf()
    return run.id if run else None
