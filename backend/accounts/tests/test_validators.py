"""Quy tắc kiểm tra dữ liệu dùng cho thông tin nhận hàng (03-api.md mục 1.7)."""

import pytest
from rest_framework.exceptions import ValidationError

from accounts.validators import (
    validate_order_note,
    validate_review_comment,
    validate_shipping_address,
)


def test_shipping_address_trimmed():
    assert validate_shipping_address("  1 Lê Lợi  ") == "1 Lê Lợi"


@pytest.mark.parametrize("value", ["", "   ", None, "A" * 256])
def test_shipping_address_invalid(value):
    with pytest.raises(ValidationError):
        validate_shipping_address(value)


def test_shipping_address_max_length():
    assert validate_shipping_address("A" * 255) == "A" * 255


@pytest.mark.parametrize(
    ("value", "expected"), [(None, ""), ("", ""), ("  Gọi trước  ", "Gọi trước")]
)
def test_order_note(value, expected):
    assert validate_order_note(value) == expected


def test_order_note_too_long():
    assert validate_order_note("A" * 500) == "A" * 500
    with pytest.raises(ValidationError):
        validate_order_note("A" * 501)


@pytest.mark.parametrize(
    ("value", "expected"), [(None, ""), ("", ""), ("  Sách hay  ", "Sách hay")]
)
def test_review_comment(value, expected):
    assert validate_review_comment(value) == expected


def test_review_comment_too_long():
    assert validate_review_comment("A" * 2000) == "A" * 2000
    with pytest.raises(ValidationError):
        validate_review_comment("A" * 2001)
