"""Đánh giá sách (02-database.md mục 3.4)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Review(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews"
    )
    book = models.ForeignKey("catalog.Book", on_delete=models.PROTECT, related_name="reviews")
    rating = models.SmallIntegerField()
    comment = models.TextField(blank=True)
    # Quản trị viên ẩn đánh giá vi phạm (UC24)
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "reviews"
        constraints = [
            # Mỗi khách hàng chỉ đánh giá một sách một lần (BR11)
            models.UniqueConstraint(fields=["user", "book"], name="uniq_review_user_book"),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5), name="reviews_rating_1_5"
            ),
        ]

    def __str__(self):
        return f"{self.user_id} - {self.book_id}: {self.rating}"
