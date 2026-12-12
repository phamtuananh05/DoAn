"""Nghiệp vụ đơn hàng. Đặt hàng, hủy đơn (cancel_order) được bổ sung ở B07."""

from django.utils import timezone


def format_order_code(order_id, created_at):
    """Mã đơn = "DH" + ngày đặt YYYYMMDD (giờ Việt Nam) + id đệm 6 chữ số.

    Ví dụ id = 123 đặt ngày 15/01/2027 → DH20270115000123 (02-database.md mục 3.3).
    Khi đặt hàng (B07): lấy id trước bằng nextval của sequence bảng orders rồi tạo đơn
    với id và code này, trong cùng transaction.
    """
    local_date = timezone.localtime(created_at).strftime("%Y%m%d")
    return f"DH{local_date}{order_id:06d}"
