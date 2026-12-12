"""Tiện ích cho danh mục sách."""

from django.utils.text import slugify


def vietnamese_slugify(text):
    """slugify bỏ mất chữ "đ" (không tách được dấu), nên đổi sang "d" trước."""
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    return slugify(text)


def make_slug(text, model, max_length, exclude_pk=None):
    """Tạo slug không trùng trong `model`: thêm hậu tố -2, -3... nếu đã có."""
    base = vietnamese_slugify(text)[:max_length].strip("-") or "item"
    queryset = model.objects.all()
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)

    slug = base
    suffix = 2
    while queryset.filter(slug=slug).exists():
        tail = f"-{suffix}"
        slug = base[: max_length - len(tail)].rstrip("-") + tail
        suffix += 1
    return slug
