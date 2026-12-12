"""Lịch sử tìm kiếm (02-database.md mục 3.5)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class SearchLog(models.Model):
    # NULL nếu là khách vãng lai
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_logs",
    )
    # Từ khóa đã chuẩn hóa (chữ thường, bỏ khoảng trắng thừa)
    keyword = models.CharField(max_length=255)
    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="search_logs",
    )
    result_count = models.IntegerField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "search_logs"
        indexes = [
            models.Index(fields=["keyword"], name="sl_keyword_idx"),
            models.Index(fields=["user", "created_at"], name="sl_user_created_idx"),
        ]

    def __str__(self):
        return self.keyword
