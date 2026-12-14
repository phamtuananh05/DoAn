"""Tham số của API tìm kiếm (03-api.md mục 4)."""

from django.conf import settings
from rest_framework import serializers

from recommendations.serializers import HomeQuerySerializer
from search.services import normalize_keyword


def _validate_length(keyword: str) -> str:
    limit = settings.RECOMMENDER["SEARCH_MAX_KEYWORD_LENGTH"]
    if len(keyword) > limit:
        raise serializers.ValidationError(f"Từ khóa tìm kiếm tối đa {limit} ký tự.")
    return keyword


class SuggestionQuerySerializer(HomeQuerySerializer):
    """`q` rỗng: trạng thái 1 (kèm `category_ids` của khách vãng lai); có `q`: trạng thái 2."""

    q = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)

    def validate_q(self, value):
        return _validate_length(normalize_keyword(value))


class SearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(
        trim_whitespace=False,
        error_messages={
            "required": "Vui lòng nhập từ khóa tìm kiếm.",
            "blank": "Vui lòng nhập từ khóa tìm kiếm.",
        },
    )
    category = serializers.CharField(required=False, allow_blank=True)

    def validate_q(self, value):
        keyword = normalize_keyword(value)
        if not keyword:
            raise serializers.ValidationError("Vui lòng nhập từ khóa tìm kiếm.")
        return _validate_length(keyword)

    def validate_category(self, value):
        return value.strip()
