import pytest
from django.db import IntegrityError

from shopping.factories import CartItemFactory, WishlistFactory
from shopping.models import CartItem, Wishlist

pytestmark = pytest.mark.django_db


def test_cart_item_unique_user_book():
    item = CartItemFactory()
    with pytest.raises(IntegrityError):
        CartItemFactory(user=item.user, book=item.book)


def test_cart_item_quantity_at_least_one():
    with pytest.raises(IntegrityError):
        CartItemFactory(quantity=0)


def test_wishlist_unique_user_book():
    item = WishlistFactory()
    with pytest.raises(IntegrityError):
        WishlistFactory(user=item.user, book=item.book)


def test_delete_user_cascades_cart_and_wishlist():
    cart = CartItemFactory()
    WishlistFactory(user=cart.user)
    cart.user.delete()
    assert not CartItem.objects.exists()
    assert not Wishlist.objects.exists()


def test_delete_book_cascades_cart_and_wishlist():
    cart = CartItemFactory()
    WishlistFactory(book=cart.book)
    cart.book.delete()
    assert not CartItem.objects.exists()
    assert not Wishlist.objects.exists()
