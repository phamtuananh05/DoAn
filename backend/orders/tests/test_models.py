from datetime import UTC, datetime

import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError

from accounts.factories import UserFactory
from catalog.factories import BookFactory
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order, OrderItem
from orders.services import format_order_code


@pytest.mark.django_db
class TestOrderModel:
    def test_shipping_fee_has_no_default(self):
        assert not Order._meta.get_field("shipping_fee").has_default()

    def test_create_without_shipping_fee_fails(self):
        with pytest.raises(IntegrityError):
            Order.objects.create(
                code="DH20270115000001",
                user=UserFactory(),
                recipient_name="A",
                recipient_phone="0900000000",
                shipping_address="Hà Nội",
                subtotal=86000,
                total_amount=86000,
            )

    def test_defaults(self):
        order = OrderFactory()
        assert order.status == Order.Status.PENDING
        assert order.payment_method == "COD"
        assert order.completed_at is None
        assert order.cancelled_at is None

    def test_code_unique(self):
        OrderFactory(code="DH20270115000123")
        with pytest.raises(IntegrityError):
            OrderFactory(code="DH20270115000123")

    def test_item_quantity_at_least_one(self):
        with pytest.raises(IntegrityError):
            OrderItemFactory(quantity=0)

    def test_snapshot_fields_are_independent_of_book(self):
        book = BookFactory(title="Tên cũ", price=86000)
        item = OrderItemFactory(book=book)
        book.title = "Tên mới"
        book.price = 99000
        book.save()
        item.refresh_from_db()
        assert (item.book_title, item.unit_price) == ("Tên cũ", 86000)

    # ----- Quy tắc xóa -----

    def test_delete_user_with_orders_is_protected(self):
        order = OrderFactory()
        with pytest.raises(ProtectedError):
            order.user.delete()

    def test_delete_book_in_order_is_protected(self):
        item = OrderItemFactory()
        with pytest.raises(ProtectedError):
            item.book.delete()

    def test_delete_order_cascades_items(self):
        item = OrderItemFactory()
        item.order.delete()
        assert not OrderItem.objects.exists()


def test_format_order_code():
    created_at = datetime(2027, 1, 15, 9, 0, tzinfo=UTC)
    assert format_order_code(123, created_at) == "DH20270115000123"


def test_format_order_code_uses_vietnam_date():
    # 18:30 UTC ngày 14/01 là 01:30 ngày 15/01 giờ Việt Nam
    created_at = datetime(2027, 1, 14, 18, 30, tzinfo=UTC)
    assert format_order_code(5, created_at) == "DH20270115000005"


def test_format_order_code_large_id_fits_column():
    code = format_order_code(1234567, datetime(2027, 1, 15, tzinfo=UTC))
    assert code == "DH202701151234567"
    assert len(code) <= Order._meta.get_field("code").max_length
