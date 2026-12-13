"""Serializer cho API quản trị đánh giá (03-api.md mục 10.2)."""

from rest_framework import serializers

from accounts.admin_serializers import REQUIRED_ERRORS, UserBriefSerializer
from catalog.models import Book
from config.fields import BIGINT_MAX, BooleanQueryField
from reviews.models import Review


class ReviewBookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ["id", "title", "slug"]


class AdminReviewSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer()
    book = ReviewBookSerializer()

    class Meta:
        model = Review
        fields = [
            "id",
            "rating",
            "comment",
            "is_visible",
            "created_at",
            "updated_at",
            "user",
            "book",
        ]


class AdminReviewQuerySerializer(serializers.Serializer):
    is_visible = BooleanQueryField(required=False)
    book = serializers.IntegerField(required=False, min_value=1, max_value=BIGINT_MAX)


class ReviewVisibilitySerializer(serializers.Serializer):
    is_visible = serializers.BooleanField(error_messages=REQUIRED_ERRORS)
