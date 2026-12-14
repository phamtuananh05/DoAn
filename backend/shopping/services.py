"""Giỏ hàng và yêu thích (03-api.md mục 5, 6; BR03, BR04, BR10).

Chống mất dữ liệu khi nhiều request cùng ghi giỏ của một người (ví dụ hai lần cộng dồn
cùng một sách gần như đồng thời): mọi thao tác ghi giỏ chạy trong transaction và khóa dòng
`users` của chính người đó trước khi đọc giỏ. Các request của cùng người dùng vì vậy chạy
tuần tự; request sau đọc được số lượng request trước đã ghi.

Thứ tự khóa cố định để tránh deadlock: `users` → `orders` → `books` (theo id tăng dần),
xem accounts/services.py::lock_user. Giỏ hàng không giữ hàng nên chỉ đọc tồn kho, không khóa sách.
"""

from dataclasses import dataclass

from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from accounts.services import lock_user
from catalog.models import Book
from catalog.services import authors_prefetch
from config.exceptions import ApiError
from interactions.models import UserInteraction
from interactions.services import record_interaction
from recommendations.services import (
    invalidate_user_recommendations,
    invalidate_user_recommendations_on_commit,
)
from shopping.models import CartItem, Wishlist


@dataclass
class CartLine:
    item: CartItem

    @property
    def book(self) -> Book:
        return self.item.book

    @property
    def quantity(self) -> int:
        return self.item.quantity

    @property
    def is_available(self) -> bool:
        return self.item.book.is_active

    @property
    def line_total(self) -> int:
        return int(self.item.book.price) * self.item.quantity


@dataclass
class Cart:
    lines: list[CartLine]

    @property
    def subtotal(self) -> int:
        # Chỉ tính sách còn hiển thị; sách bị ẩn vẫn nằm trong giỏ để khách thấy và xóa
        return sum(line.line_total for line in self.lines if line.is_available)


def _get_book_for_adding(book_id: int) -> Book:
    book = Book.objects.filter(pk=book_id).first()
    if book is None:
        raise ValidationError({"book_id": ["Sách không tồn tại."]})
    if not book.is_active:
        raise ApiError("BOOK_UNAVAILABLE", details={"book_id": book_id})
    return book


def _out_of_stock(book: Book, in_cart: int) -> ApiError:
    # available = tồn kho hiện tại; in_cart = số lượng đang có trong giỏ server
    return ApiError(
        "OUT_OF_STOCK",
        details={"book_id": book.id, "available": book.stock, "in_cart": in_cart},
    )


def get_cart(user) -> Cart:
    items = (
        CartItem.objects.filter(user=user)
        .select_related("book")
        .prefetch_related(authors_prefetch("book__"))
        .order_by("-added_at", "-id")
    )
    return Cart(lines=[CartLine(item) for item in items])


@transaction.atomic
def add_to_cart(user, book_id: int, quantity: int) -> bool:
    """Thêm sách vào giỏ, đã có thì cộng dồn. Trả về True nếu sách mới vào giỏ.

    Vượt tồn kho thì báo lỗi, không tự cắt (BR04).
    """
    lock_user(user.pk)
    book = _get_book_for_adding(book_id)
    item = CartItem.objects.filter(user=user, book=book).first()
    in_cart = item.quantity if item else 0
    if in_cart + quantity > book.stock:
        raise _out_of_stock(book, in_cart)

    if item:
        item.quantity = in_cart + quantity
        item.save(update_fields=["quantity"])
        return False

    CartItem.objects.create(user=user, book=book, quantity=quantity)
    # Chỉ ghi hành vi và xóa đệm gợi ý khi sách mới vào giỏ; cộng dồn thì không
    record_interaction(user, book, UserInteraction.Type.CART)
    invalidate_user_recommendations_on_commit(user.pk)
    return True


@transaction.atomic
def update_cart_item(user, book_id: int, quantity: int) -> None:
    """Đặt lại số lượng (không cộng dồn)."""
    lock_user(user.pk)
    item = CartItem.objects.select_related("book").filter(user=user, book_id=book_id).first()
    if item is None:
        raise NotFound("Sách không có trong giỏ hàng.")
    book = item.book
    if not book.is_active:
        raise ApiError("BOOK_UNAVAILABLE", details={"book_id": book.id})
    if quantity > book.stock:
        raise _out_of_stock(book, item.quantity)
    if item.quantity != quantity:
        item.quantity = quantity
        item.save(update_fields=["quantity"])


def remove_cart_item(user, book_id: int) -> None:
    """Xóa sách khỏi giỏ; sách không có trong giỏ cũng không báo lỗi (idempotent)."""
    CartItem.objects.filter(user=user, book_id=book_id).delete()


@transaction.atomic
def merge_cart(user, items: list[dict]) -> None:
    """Gộp giỏ của khách vãng lai vào giỏ server sau khi đăng nhập (BR03).

    - Bỏ qua sách không tồn tại, bị ẩn hoặc hết hàng.
    - Số lượng = max(giỏ server, giỏ khách), rồi cắt về tồn kho.
    - Chỉ ghi hành vi cart cho sách mới được thêm vào giỏ server; có sách mới thì xóa đệm gợi ý.
    """
    lock_user(user.pk)

    guest: dict[int, int] = {}
    for entry in items:
        book_id, quantity = entry["book_id"], entry["quantity"]
        guest[book_id] = max(guest.get(book_id, 0), quantity)
    if not guest:
        return

    books = Book.objects.filter(pk__in=guest, is_active=True, stock__gt=0)
    existing = {item.book_id: item for item in CartItem.objects.filter(user=user, book__in=books)}

    added = False
    for book in books.order_by("id"):
        item = existing.get(book.id)
        quantity = min(max(item.quantity if item else 0, guest[book.id]), book.stock)
        if item is None:
            CartItem.objects.create(user=user, book=book, quantity=quantity)
            record_interaction(user, book, UserInteraction.Type.CART)
            added = True
        elif item.quantity != quantity:
            item.quantity = quantity
            item.save(update_fields=["quantity"])
    if added:
        invalidate_user_recommendations_on_commit(user.pk)


# ===== Yêu thích =====


def add_to_wishlist(user, book_id: int) -> tuple[Wishlist, bool]:
    """Thêm sách yêu thích. Đã có thì bỏ qua (idempotent). Trả về (dòng, có tạo mới không)."""
    book = _get_book_for_adding(book_id)
    # get_or_create tự xử lý hai request đồng thời: gặp vi phạm UNIQUE thì đọc lại dòng đã có
    entry, created = Wishlist.objects.get_or_create(user=user, book=book)
    if created:
        record_interaction(user, book, UserInteraction.Type.WISHLIST)
        invalidate_user_recommendations(user.id)
    return entry, created


def remove_from_wishlist(user, book_id: int) -> None:
    """Bỏ yêu thích; sách chưa có trong danh sách cũng không báo lỗi (idempotent)."""
    Wishlist.objects.filter(user=user, book_id=book_id).delete()


def wishlist_items(user):
    """Danh sách yêu thích, mới nhất trước. Sách bị ẩn không hiển thị (dòng vẫn giữ)."""
    return (
        Wishlist.objects.filter(user=user, book__is_active=True)
        .select_related("book")
        .prefetch_related(authors_prefetch("book__"))
        .order_by("-created_at", "-id")
    )
