from catalog.factories import BookFactory
from interactions.models import UserInteraction
from orders import services
from orders.models import Order
from shopping.models import CartItem

ORDER_BODY = {
    "recipient_name": "Nguyễn Văn A",
    "recipient_phone": "0987654321",
    "shipping_address": "1 Lê Lợi, Quận 1, TP.HCM",
    "note": "Giao giờ hành chính",
}


def fill_cart(user, *entries):
    """entries: (book, quantity). Thêm thẳng vào DB, bỏ qua kiểm tra của API giỏ hàng."""
    for book, quantity in entries:
        CartItem.objects.create(user=user, book=book, quantity=quantity)


def purchases(user) -> list[int]:
    return sorted(
        UserInteraction.objects.filter(user=user, type="purchase").values_list("book_id", flat=True)
    )


def stock_of(book) -> int:
    book.refresh_from_db(fields=["stock"])
    return book.stock


def place(user, *entries, **body) -> Order:
    """Đặt một đơn qua service với giỏ gồm các (book, quantity)."""
    fill_cart(user, *entries)
    data = {key: ORDER_BODY[key] for key in ("recipient_name", "recipient_phone")}
    data["shipping_address"] = ORDER_BODY["shipping_address"]
    data.update(body)
    return services.place_order(user, **data)


def book(**kwargs):
    kwargs.setdefault("price", 86000)
    kwargs.setdefault("stock", 10)
    return BookFactory(**kwargs)


def error_code(response) -> str:
    return response.json()["error"]["code"]
