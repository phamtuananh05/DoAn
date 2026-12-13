"""Serializer field dùng chung."""

from decimal import Decimal, InvalidOperation

from rest_framework import serializers


class MoneyField(serializers.Field):
    """Tiền VNĐ: lưu NUMERIC(12,0), trả về API dạng số nguyên (86000).

    DecimalField của DRF với COERCE_DECIMAL_TO_STRING = False sẽ trả 86000.0,
    nên mọi trường tiền (price, unit_price, shipping_fee, subtotal, total...) dùng field này.
    """

    MAX_VALUE = 10**12 - 1  # vừa NUMERIC(12,0)

    default_error_messages = {
        "invalid": "Số tiền phải là số nguyên.",
        "min_value": "Số tiền không được âm.",
        "max_value": "Số tiền quá lớn.",
    }

    def to_representation(self, value):
        return int(value)

    def to_internal_value(self, data):
        if isinstance(data, bool):
            self.fail("invalid")
        if isinstance(data, int):
            amount = data
        else:
            try:
                number = Decimal(str(data).strip())
            except (InvalidOperation, ValueError):
                self.fail("invalid")
            if not number.is_finite() or number != number.to_integral_value():
                self.fail("invalid")
            amount = int(number)
        if amount < 0:
            self.fail("min_value")
        if amount > self.MAX_VALUE:
            self.fail("max_value")
        return amount


class StrictIntegerField(serializers.IntegerField):
    """Số nguyên thật: từ chối 1.5 và giá trị bool (IntegerField của DRF chấp nhận 1.0, true)."""

    def to_internal_value(self, data):
        if isinstance(data, bool) or (isinstance(data, float) and not data.is_integer()):
            self.fail("invalid")
        if isinstance(data, str) and not data.strip().lstrip("-").isdigit():
            self.fail("invalid")
        return super().to_internal_value(data)


BIGINT_MAX = 2**63 - 1


class ExistingIdListField(serializers.ListField):
    """Danh sách id phải tồn tại trong `model`: loại trùng (giữ thứ tự gửi lên).

    Id không tồn tại → lỗi liệt kê các id sai, ví dụ "Thể loại không tồn tại: 7, 9."
    """

    child = serializers.IntegerField(min_value=1, max_value=BIGINT_MAX)

    def __init__(self, *, model, missing_message: str, **kwargs):
        self.model = model
        self.missing_message = missing_message
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        ids = list(dict.fromkeys(super().to_internal_value(data)))
        existing = set(self.model.objects.filter(id__in=ids).values_list("id", flat=True))
        missing = [pk for pk in ids if pk not in existing]
        if missing:
            raise serializers.ValidationError(
                f"{self.missing_message}: " + ", ".join(str(pk) for pk in missing) + "."
            )
        return ids


class BooleanQueryField(serializers.ChoiceField):
    """Tham số query string dạng true/false; giá trị khác → 400 VALIDATION_ERROR."""

    def __init__(self, **kwargs):
        kwargs.setdefault("error_messages", {"invalid_choice": "Giá trị phải là true hoặc false."})
        super().__init__(choices=["true", "false"], **kwargs)

    def to_internal_value(self, data):
        return super().to_internal_value(data) == "true"
