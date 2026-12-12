"""Giỏ hàng và yêu thích (02-database.md mục 3.3)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class CartItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items"
    )
    book = models.ForeignKey("catalog.Book", on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.IntegerField()
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "cart_items"
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_cart_user_book"),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1), name="cart_items_quantity_gte_1"
            ),
        ]

    def __str__(self):
        return f"{self.user_id} - {self.book_id} x {self.quantity}"


class Wishlist(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_items"
    )
    book = models.ForeignKey(
        "catalog.Book", on_delete=models.CASCADE, related_name="wishlist_items"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "wishlists"
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_wishlist_user_book"),
        ]

    def __str__(self):
        return f"{self.user_id} - {self.book_id}"
