import factory

from orders.models import Order, OrderItem


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    code = factory.Sequence(lambda n: f"DH20270101{n:06d}")
    user = factory.SubFactory("accounts.factories.UserFactory")
    recipient_name = "Nguyễn Văn A"
    recipient_phone = "0901234567"
    shipping_address = "1 Lê Lợi, Quận 1, TP.HCM"
    subtotal = 86000
    shipping_fee = 30000
    total_amount = 116000


class OrderItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = OrderItem

    order = factory.SubFactory(OrderFactory)
    book = factory.SubFactory("catalog.factories.BookFactory")
    book_title = factory.LazyAttribute(lambda o: o.book.title)
    unit_price = factory.LazyAttribute(lambda o: o.book.price)
    quantity = 1
