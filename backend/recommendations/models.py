"""Lịch sử huấn luyện mô hình gợi ý (02-database.md mục 3.5)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class ModelTrainingRun(models.Model):
    class ModelType(models.TextChoices):
        TFIDF = "tfidf", "TF-IDF"
        SVD = "svd", "SVD"

    class Status(models.TextChoices):
        RUNNING = "running", "Đang chạy"
        SUCCESS = "success", "Thành công"
        FAILED = "failed", "Thất bại"

    class Trigger(models.TextChoices):
        SCHEDULE = "schedule", "Định kỳ"
        MANUAL = "manual", "Thủ công"
        DATA_CHANGE = "data_change", "Dữ liệu thay đổi"

    model_type = models.CharField(max_length=20, choices=ModelType.choices)
    status = models.CharField(max_length=20, choices=Status.choices)
    trigger = models.CharField(max_length=20, choices=Trigger.choices)
    # Quản trị viên bấm huấn luyện lại; tên cột theo tài liệu
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="triggered_by",
        related_name="training_runs",
    )
    num_users = models.IntegerField(null=True, blank=True)
    num_books = models.IntegerField(null=True, blank=True)
    num_interactions = models.IntegerField(null=True, blank=True)
    metrics = models.JSONField(null=True, blank=True)
    artifact_path = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "model_training_runs"

    def __str__(self):
        return f"{self.model_type} {self.status} {self.started_at:%Y-%m-%d %H:%M}"
