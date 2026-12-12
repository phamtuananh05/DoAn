import factory

from shopping.models import CartItem, Wishlist


class CartItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CartItem

    user = factory.SubFactory("accounts.factories.UserFactory")
    book = factory.SubFactory("catalog.factories.BookFactory")
    quantity = 1


class WishlistFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Wishlist

    user = factory.SubFactory("accounts.factories.UserFactory")
    book = factory.SubFactory("catalog.factories.BookFactory")
