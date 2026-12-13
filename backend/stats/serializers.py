"""Tham số và định dạng trả về của API thống kê (03-api.md mục 10.4)."""

from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from catalog.models import Book
from catalog.serializers import BookListSerializer
from config.dates import OUT_OF_RANGE_MESSAGE, DateRangeQuerySerializer, day_range

DEFAULT_DAYS = 30
MAX_DAILY_DAYS = 366
DEFAULT_TOP_LIMIT = 10
MAX_TOP_LIMIT = 50


class StatsRangeSerializer(DateRangeQuerySerializer):
    """`from`, `to` gửi cả hai hoặc không gửi; mặc định 30 ngày gần nhất (giờ Việt Nam)."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start, end = attrs.get("from"), attrs.get("to")
        if (start is None) != (end is None):
            missing = "to" if end is None else "from"
            raise serializers.ValidationError({missing: ["Cần gửi cả from và to."]})
        if start is None:
            end = timezone.localdate()
            start = end - timedelta(days=DEFAULT_DAYS - 1)
            attrs["from"], attrs["to"] = start, end
        return attrs


class OverviewQuerySerializer(StatsRangeSerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        days = (attrs["to"] - attrs["from"]).days + 1
        try:
            # Kỳ trước cùng độ dài, nằm ngay trước `from`
            day_range(attrs["from"] - timedelta(days=days), attrs["from"])
        except OverflowError as exc:
            raise serializers.ValidationError({"from": [OUT_OF_RANGE_MESSAGE]}) from exc
        return attrs


class RevenueQuerySerializer(StatsRangeSerializer):
    group_by = serializers.ChoiceField(
        choices=["day", "month"],
        default="day",
        error_messages={"invalid_choice": "group_by phải là day hoặc month."},
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        days = (attrs["to"] - attrs["from"]).days + 1
        if attrs["group_by"] == "day" and days > MAX_DAILY_DAYS:
            raise serializers.ValidationError(
                {"to": [f"Xem theo ngày tối đa {MAX_DAILY_DAYS} ngày; hãy chọn theo tháng."]}
            )
        return attrs


class TopBooksQuerySerializer(StatsRangeSerializer):
    limit = serializers.IntegerField(
        default=DEFAULT_TOP_LIMIT,
        min_value=1,
        max_value=MAX_TOP_LIMIT,
        error_messages={
            "invalid": "limit phải là số nguyên.",
            "min_value": "limit tối thiểu là 1.",
            "max_value": f"limit tối đa là {MAX_TOP_LIMIT}.",
        },
    )


class TopBookSerializer(serializers.ModelSerializer):
    cover_image = serializers.SerializerMethodField()

    class Meta:
        model = Book
        fields = ["id", "title", "slug", "cover_image", "is_active"]

    get_cover_image = BookListSerializer.get_cover_image
