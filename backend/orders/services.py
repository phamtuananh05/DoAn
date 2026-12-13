"""Nghiệp vụ đơn hàng: tóm tắt thanh toán, đặt hàng, hủy đơn (03-api.md mục 7, 1.6).

Thứ tự khóa cố định để tránh deadlock: `users` → `orders` → `books` (theo id tăng dần).
- Đặt hàng: khóa người dùng (chặn thao tác giỏ và lần đặt hàng thứ hai chạy song song),
  rồi khóa các sách trong giỏ.
- Hủy đơn: khóa chủ đơn, khóa dòng đơn (kiểm tra trạng thái không bị hai lần hủy cùng
  vượt qua), rồi khóa các sách để hoàn tồn kho.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from django.conf import settings
from django.db import connection, transaction
from django.db.models import F, Prefetch
from django.utils import timezone
from rest_framework.exceptions import NotFound

from accounts.services import lock_user
from catalog.models import Book
from config.exceptions import ApiError
from interactions.models import UserInteraction
from interactions.services import record_interaction
from orders.models import Order, OrderItem
from recommendations.services import invalidate_user_recommendations
from shopping.models import CartItem
from shopping.services import Cart, get_cart


def format_order_code(order_id, created_at):
    """Mã đơn = "DH" + ngày đặt YYYYMMDD (giờ Việt Nam) + id đệm 6 chữ số.

    Ví dụ id = 123 đặt ngày 15/01/2027 → DH20270115000123 (02-database.md mục 3.3).
    """
    local_date = timezone.localtime(created_at).strftime("%Y%m%d")
    return f"DH{local_date}{order_id:06d}"


def _next_order_id() -> int:
    """Lấy trước id của đơn từ sequence, để tạo đơn kèm `code` trong một lần INSERT."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(pg_get_serial_sequence('orders', 'id'))")
        return cursor.fetchone()[0]


def _invalidate_after_commit(user_id: int) -> None:
    # Xóa sau khi commit: request khác không kịp dựng lại bộ nhớ đệm từ dữ liệu chưa commit
    transaction.on_commit(lambda: invalidate_user_recommendations(user_id))


# ===== Tóm tắt thanh toán =====


@dataclass
class CheckoutSummary:
    cart: Cart
    shipping_fee: int
    recipient_name: str
    recipient_phone: str
    shipping_address: str

    @property
    def items(self):
        return self.cart.lines

    @property
    def subtotal(self) -> int:
        return self.cart.subtotal

    @property
    def total_amount(self) -> int:
        return self.subtotal + self.shipping_fee


def checkout_summary(user) -> CheckoutSummary:
    """Giỏ hàng, tiền và thông tin nhận hàng mặc định từ hồ sơ (để frontend điền sẵn)."""
    return CheckoutSummary(
        cart=get_cart(user),
        shipping_fee=settings.SHIPPING_FEE,
        recipient_name=user.full_name,
        recipient_phone=user.phone or "",
        shipping_address=user.address or "",
    )


# ===== Đặt hàng =====


@transaction.atomic
def place_order(
    user, *, recipient_name: str, recipient_phone: str, shipping_address: str, note: str = ""
) -> Order:
    """Đặt hàng từ giỏ trong một transaction (03-api.md mục 7).

    Bấm "Đặt hàng" hai lần liên tiếp: request sau chờ ở bước khóa người dùng; khi được chạy
    thì giỏ đã bị xóa nên nhận CART_EMPTY. Chỉ có một đơn được tạo.
    """
    lock_user(user.pk)

    quantities = dict(CartItem.objects.filter(user=user).values_list("book_id", "quantity"))
    if not quantities:
        raise ApiError("CART_EMPTY")

    # Khóa sách theo id tăng dần; snapshot lấy từ chính các dòng vừa khóa (dữ liệu mới nhất)
    books = list(Book.objects.select_for_update().filter(pk__in=quantities).order_by("id"))

    # Sách bị ẩn báo trước, sau đó mới tới thiếu hàng; nhiều sách lỗi thì báo sách id nhỏ nhất
    for book in books:
        if not book.is_active:
            raise ApiError("BOOK_UNAVAILABLE", details={"book_id": book.id})
    for book in books:
        if quantities[book.id] > book.stock:
            raise ApiError("OUT_OF_STOCK", details={"book_id": book.id, "available": book.stock})

    subtotal = sum(int(book.price) * quantities[book.id] for book in books)
    shipping_fee = settings.SHIPPING_FEE
    now = timezone.now()
    order_id = _next_order_id()
    order = Order.objects.create(
        id=order_id,
        code=format_order_code(order_id, now),
        user=user,
        recipient_name=recipient_name,
        recipient_phone=recipient_phone,
        shipping_address=shipping_address,
        note=note,
        subtotal=subtotal,
        shipping_fee=shipping_fee,
        total_amount=subtotal + shipping_fee,
        payment_method=Order.PaymentMethod.COD,
        status=Order.Status.PENDING,
        created_at=now,
    )
    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            book=book,
            book_title=book.title,
            unit_price=book.price,
            quantity=quantities[book.id],
        )
        for book in books
    )

    for book in books:
        # update() không chạm updated_at (cột dùng để biết nội dung sách thay đổi, cho TF-IDF)
        Book.objects.filter(pk=book.pk).update(stock=F("stock") - quantities[book.id])
    CartItem.objects.filter(user=user).delete()

    for book in books:
        record_interaction(user, book, UserInteraction.Type.PURCHASE)
    _invalidate_after_commit(user.pk)
    return order


# ===== Hủy đơn =====


@transaction.atomic
def cancel_order(order_id: int, *, allowed_statuses: Iterable[str]) -> Order:
    """Hủy đơn, dùng chung cho khách hàng (B07) và quản trị viên (B09).

    - Khách hàng gọi với allowed_statuses = {pending} (BR09); quản trị viên với
      {pending, confirmed}. Trạng thái khác → CANNOT_CANCEL.
    - Hoàn tồn kho (BR07), ghi cancelled_at.
    - Xóa `purchase` theo quy tắc 03-api.md mục 1.6, rồi xóa bộ nhớ đệm gợi ý.
    """
    user_id = Order.objects.values_list("user_id", flat=True).get(pk=order_id)
    lock_user(user_id)
    order = Order.objects.select_for_update().get(pk=order_id)
    # Kiểm tra trên dòng đã khóa: hai lần hủy đồng thời thì lần sau thấy cancelled
    if order.status not in set(allowed_statuses):
        raise ApiError("CANNOT_CANCEL", details={"status": order.status})

    items = list(order.items.all())
    book_ids = sorted({item.book_id for item in items})
    list(Book.objects.select_for_update().filter(pk__in=book_ids).order_by("id"))
    for item in items:
        Book.objects.filter(pk=item.book_id).update(stock=F("stock") + item.quantity)

    order.status = Order.Status.CANCELLED
    order.cancelled_at = timezone.now()
    order.save(update_fields=["status", "cancelled_at", "updated_at"])

    # Sách còn nằm trong đơn khác chưa hủy của khách thì giữ purchase; còn lại thì xóa
    still_bought = set(
        OrderItem.objects.filter(order__user_id=user_id, book_id__in=book_ids)
        .exclude(order__status=Order.Status.CANCELLED)
        .values_list("book_id", flat=True)
    )
    UserInteraction.objects.filter(
        user_id=user_id,
        type=UserInteraction.Type.PURCHASE,
        book_id__in=[book_id for book_id in book_ids if book_id not in still_bought],
    ).delete()

    _invalidate_after_commit(user_id)
    return order


def cancel_customer_order(user, code: str) -> Order:
    """Khách hàng hủy đơn của chính mình, chỉ khi đơn đang `pending` (BR09)."""
    order_id = Order.objects.filter(user=user, code=code).values_list("id", flat=True).first()
    if order_id is None:
        raise NotFound("Không tìm thấy đơn hàng.")
    cancel_order(order_id, allowed_statuses={Order.Status.PENDING})
    return get_customer_order(user, code)


# ===== Lịch sử, chi tiết =====


def orders_with_items():
    """Đơn kèm dòng sách (và sách hiện tại cho ảnh bìa, slug) để tránh truy vấn N+1."""
    return Order.objects.prefetch_related(
        Prefetch("items", queryset=OrderItem.objects.select_related("book").order_by("id"))
    )


def customer_orders(user, status: str | None = None):
    orders = orders_with_items().filter(user=user)
    if status:
        orders = orders.filter(status=status)
    return orders.order_by("-created_at", "-id")


def get_customer_order(user, code: str) -> Order:
    """Đơn của chính khách hàng; đơn của người khác cũng trả 404 (không lộ mã đơn)."""
    order = orders_with_items().filter(user=user, code=code).first()
    if order is None:
        raise NotFound("Không tìm thấy đơn hàng.")
    return order
