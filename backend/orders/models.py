"""Đơn hàng (02-database.md mục 3.3). Thông tin nhận hàng, phí vận chuyển,
tên sách, đơn giá là snapshot lúc đặt hàng (mục 2)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Chờ xác nhận"
        CONFIRMED = "confirmed", "Đã xác nhận"
        SHIPPING = "shipping", "Đang giao"
        COMPLETED = "completed", "Hoàn thành"
        CANCELLED = "cancelled", "Đã hủy"

    class PaymentMethod(models.TextChoices):
        COD = "COD", "Thanh toán khi nhận hàng"

    # "DH" + YYYYMMDD + id đệm 6 chữ số (orders/services.py::format_order_code)
    code = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    recipient_name = models.CharField(max_length=100)
    recipient_phone = models.CharField(max_length=15)
    shipping_address = models.CharField(max_length=255)
    note = models.TextField(blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=0)
    # Không có giá trị mặc định: luôn chép từ settings.SHIPPING_FEE lúc đặt hàng
    shipping_fee = models.DecimalField(max_digits=12, decimal_places=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=0)
    payment_method = models.CharField(
        max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.COD
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "orders"

    def __str__(self):
        return self.code


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    book = models.ForeignKey("catalog.Book", on_delete=models.PROTECT, related_name="order_items")
    book_title = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=12, decimal_places=0)
    quantity = models.IntegerField()

    class Meta:
        db_table = "order_items"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1), name="order_items_quantity_gte_1"
            ),
        ]

    def __str__(self):
        return f"{self.book_title} x {self.quantity}"
