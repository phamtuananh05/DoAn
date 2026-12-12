import factory

from search.models import SearchLog


class SearchLogFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = SearchLog

    user = factory.SubFactory("accounts.factories.UserFactory")
    keyword = "dac nhan tam"
    result_count = 1
