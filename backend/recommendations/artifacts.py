"""Lưu và nạp mô hình gợi ý đã huấn luyện (04-goi-y.md mục 9.1), dùng chung cho TF-IDF và SVD.

- Mô hình lưu ở `ARTIFACTS_DIR/<loại>/<thời gian>.joblib`, ghi qua file tạm rồi đổi tên.
- Mô hình đang dùng của mỗi loại là dòng `model_training_runs` có `status = success` mới nhất
  (`artifact_path` tương đối với `ARTIFACTS_DIR`).
- Mỗi tiến trình giữ mô hình trong bộ nhớ; đường dẫn đổi (tiến trình khác vừa huấn luyện) thì
  nạp lại. Không bao giờ huấn luyện ở đây.
"""

import logging
import os
import threading

import joblib
from django.conf import settings

from recommendations.models import ModelTrainingRun

logger = logging.getLogger(__name__)


class TrainingError(Exception):
    """Lỗi huấn luyện có thông báo cho quản trị viên (tiếng Việt)."""


def artifacts_root():
    return settings.ARTIFACTS_DIR.resolve()


def save_artifact(model, subdir: str) -> str:
    """Ghi mô hình qua file tạm rồi đổi tên (nguyên tử). Trả đường dẫn tương đối ARTIFACTS_DIR.

    Tên file theo `model.built_at`.
    """
    folder = artifacts_root() / subdir
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{model.built_at:%Y%m%dT%H%M%S%f}.joblib"
    target = folder / name
    tmp = folder / f".{name}.tmp"
    try:
        joblib.dump(model, tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return f"{subdir}/{name}"


def finish_run(run, **fields) -> bool:
    """Kết thúc lần chạy: chỉ cập nhật nếu dòng vẫn đang `running` (B19).

    Dòng đã bị đánh dấu treo (`failed`, xem `training.mark_stale_runs`) thì không cập nhật và trả
    False: kết quả của tác vụ chạy quá giờ không được dùng. Thành công thì gán lại các trường vào
    đối tượng `run`; không thì nạp lại `run` từ DB.
    """
    updated = ModelTrainingRun.objects.filter(
        pk=run.pk, status=ModelTrainingRun.Status.RUNNING
    ).update(**fields)
    if updated:
        for name, value in fields.items():
            setattr(run, name, value)
        return True
    run.refresh_from_db()
    return False


def delete_artifact(path: str) -> None:
    """Xóa file mô hình (đường dẫn tương đối ARTIFACTS_DIR); không có thì bỏ qua."""
    root = artifacts_root()
    full_path = (root / path).resolve()
    if full_path.is_relative_to(root):
        full_path.unlink(missing_ok=True)


def current_run(model_type: str):
    """Lần huấn luyện thành công mới nhất (có file mô hình) của loại `model_type`, hoặc None."""
    return (
        ModelTrainingRun.objects.filter(
            model_type=model_type,
            status=ModelTrainingRun.Status.SUCCESS,
        )
        .exclude(artifact_path="")
        .order_by("-finished_at", "-id")
        .first()
    )


_loaded_lock = threading.Lock()
# model_type → (đường dẫn, mô hình)
_loaded: dict[str, tuple[str, object]] = {}


def load_model(model_type: str):
    """Mô hình đang dùng của loại `model_type`; None nếu chưa huấn luyện thành công lần nào.

    Mỗi lần gọi đọc đường dẫn của lần thành công mới nhất (một truy vấn); đường dẫn đổi thì nạp
    lại file. File mất hoặc đường dẫn ra ngoài ARTIFACTS_DIR thì trả None.
    """
    run = current_run(model_type)
    if run is None:
        return None
    path = run.artifact_path
    with _loaded_lock:
        cached = _loaded.get(model_type)
        if cached and cached[0] == path:
            return cached[1]
    root = artifacts_root()
    full_path = (root / path).resolve()
    if not full_path.is_relative_to(root) or not full_path.is_file():
        logger.error("Không tìm thấy file mô hình %s: %s", model_type, path)
        return None
    model = joblib.load(full_path)
    model.artifact_path = path
    with _loaded_lock:
        _loaded[model_type] = (path, model)
    return model


def clear_loaded_models(model_type: str | None = None) -> None:
    """Bỏ mô hình đang giữ trong bộ nhớ (một loại, hoặc mọi loại); dùng trong test."""
    with _loaded_lock:
        if model_type is None:
            _loaded.clear()
        else:
            _loaded.pop(model_type, None)
