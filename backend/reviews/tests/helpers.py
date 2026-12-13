from decimal import Decimal

from catalog.factories import BookFactory
from interactions.models import UserInteraction
from orders.factories import OrderFactory, OrderItemFactory
from orders.models import Order


def purchase(user, *books, status=Order.Status.COMPLETED) -> Order:
    """Tạo một đơn của `user` ở trạng thái `status` chứa các sách."""
    order = OrderFactory(user=user, status=status)
    for book in books:
        OrderItemFactory(order=order, book=book)
    return order


def book(**kwargs):
    return BookFactory(**kwargs)


def create_url(book) -> str:
    return f"/api/books/{book.slug}/reviews"


def review_url(review_id) -> str:
    return f"/api/reviews/{review_id}"


def rating_of(book) -> tuple[Decimal, int]:
    book.refresh_from_db(fields=["avg_rating", "rating_count"])
    return book.avg_rating, book.rating_count


def ratings(user, book) -> list[int]:
    return list(
        UserInteraction.objects.filter(user=user, book=book, type="rating").values_list(
            "value", flat=True
        )
    )


def error_code(response) -> str:
    return response.json()["error"]["code"]
