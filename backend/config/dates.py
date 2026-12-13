"""Khoảng ngày theo giờ Việt Nam cho bộ lọc `?from=&to=` (03-api.md mục 10.2, 10.4).

Ngày gửi lên dạng YYYY-MM-DD, tính cả hai đầu. Khi truy vấn đổi thành khoảng nửa mở
[from 00:00, to + 1 ngày 00:00) theo múi giờ TIME_ZONE (Asia/Ho_Chi_Minh).
"""

from datetime import date, datetime, time, timedelta

from django.utils import timezone
from rest_framework import serializers

DATE_ERRORS = {
    "invalid": "Ngày không hợp lệ, cần dạng YYYY-MM-DD.",
    "datetime": "Ngày không hợp lệ, cần dạng YYYY-MM-DD.",
}
OUT_OF_RANGE_MESSAGE = "Ngày nằm ngoài phạm vi hỗ trợ."


def day_start(day: date) -> datetime:
    """00:00 của `day` theo giờ Việt Nam, có múi giờ."""
    return timezone.make_aware(datetime.combine(day, time.min), timezone.get_default_timezone())


def day_range(start: date, end: date) -> tuple[datetime, datetime]:
    """[start 00:00, end + 1 ngày 00:00) theo giờ Việt Nam. Ngày quá lớn → OverflowError."""
    return day_start(start), day_start(end + timedelta(days=1))


class DateRangeQuerySerializer(serializers.Serializer):
    """Tham số `from`, `to` (đều tùy chọn); có cả hai thì `from` ≤ `to`.

    `from` là từ khóa của Python nên khai báo là `from_` rồi đổi tên trong get_fields.
    validated_data dùng khóa "from", "to".
    """

    from_ = serializers.DateField(required=False, error_messages=DATE_ERRORS)
    to = serializers.DateField(required=False, error_messages=DATE_ERRORS)

    def get_fields(self):
        fields = super().get_fields()
        fields["from"] = fields.pop("from_")
        return fields

    def validate(self, attrs):
        start, end = attrs.get("from"), attrs.get("to")
        if start and end and start > end:
            raise serializers.ValidationError(
                {"from": ["Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."]}
            )
        try:
            day_range(start or end or date.today(), end or start or date.today())
        except OverflowError as exc:
            raise serializers.ValidationError({"to": [OUT_OF_RANGE_MESSAGE]}) from exc
        return attrs
