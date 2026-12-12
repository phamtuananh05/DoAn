import factory

from reviews.models import Review


class ReviewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Review

    user = factory.SubFactory("accounts.factories.UserFactory")
    book = factory.SubFactory("catalog.factories.BookFactory")
    rating = 5
