import factory

from interactions.models import UserInteraction


class UserInteractionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UserInteraction

    user = factory.SubFactory("accounts.factories.UserFactory")
    book = factory.SubFactory("catalog.factories.BookFactory")
    type = UserInteraction.Type.VIEW
