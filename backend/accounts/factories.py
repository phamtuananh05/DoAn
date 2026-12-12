import factory

from accounts.models import User, UserPreferredCategory

DEFAULT_PASSWORD = "MatKhau@123"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Sequence(lambda n: f"Người dùng {n}")
    password = factory.django.Password(DEFAULT_PASSWORD)


class AdminFactory(UserFactory):
    role = User.Role.ADMIN


class UserPreferredCategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UserPreferredCategory

    user = factory.SubFactory(UserFactory)
    category = factory.SubFactory("catalog.factories.CategoryFactory")
