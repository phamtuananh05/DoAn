from decimal import Decimal

import pytest
from rest_framework import serializers
from rest_framework.renderers import JSONRenderer

from config.fields import MoneyField


class PriceSerializer(serializers.Serializer):
    price = MoneyField()


def test_representation_is_int():
    data = PriceSerializer({"price": Decimal("86000")}).data
    assert data["price"] == 86000
    assert type(data["price"]) is int


def test_json_output_is_integer_literal():
    data = PriceSerializer({"price": Decimal("86000")}).data
    assert JSONRenderer().render(data) == b'{"price":86000}'


@pytest.mark.parametrize("value", [86000, "86000", Decimal("86000"), 0, 86000.0])
def test_valid_input(value):
    serializer = PriceSerializer(data={"price": value})
    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["price"] == int(value)
    assert type(serializer.validated_data["price"]) is int


@pytest.mark.parametrize("value", ["abc", "86000.5", 86000.5, True, "", None, "NaN", [1]])
def test_invalid_input(value):
    serializer = PriceSerializer(data={"price": value})
    assert not serializer.is_valid()
    assert "price" in serializer.errors


def test_negative_rejected():
    serializer = PriceSerializer(data={"price": -1})
    assert not serializer.is_valid()
    assert serializer.errors["price"] == ["Số tiền không được âm."]


def test_too_large_rejected():
    serializer = PriceSerializer(data={"price": 10**12})
    assert not serializer.is_valid()
