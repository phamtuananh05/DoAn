"""Hành vi của khách hàng với sách, đầu vào cho gợi ý (02-database.md mục 3.5)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class UserInteraction(models.Model):
    class Type(models.TextChoices):
        VIEW = "view", "Xem"
        WISHLIST = "wishlist", "Yêu thích"
        CART = "cart", "Thêm vào giỏ"
        PURCHASE = "purchase", "Mua"
        RATING = "rating", "Đánh giá"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interactions"
    )
    book = models.ForeignKey("catalog.Book", on_delete=models.CASCADE, related_name="interactions")
    type = models.CharField(max_length=20, choices=Type.choices)
    # Số sao khi type = rating
    value = models.SmallIntegerField(null=True, blank=True)
    is_simulated = models.BooleanField(default=False)
    # Với rating: cập nhật lại khi sửa đánh giá
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "user_interactions"
        # Chỉ mục (book_id) do Django tự tạo cho khóa ngoại
        indexes = [
            models.Index(fields=["user", "created_at"], name="ui_user_created_idx"),
            models.Index(fields=["type"], name="ui_type_idx"),
        ]
        constraints = [
            # Mỗi cặp (người dùng, sách) chỉ có một dòng rating
            models.UniqueConstraint(
                fields=["user", "book"],
                condition=models.Q(type="rating"),
                name="uniq_ui_rating_user_book",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} {self.type} {self.book_id}"
