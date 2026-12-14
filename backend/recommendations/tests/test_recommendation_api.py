"""GET /api/recommendations/home và /api/recommendations/popular (03-api.md mục 9)."""

import pytest

from accounts.factories import AdminFactory, UserFactory, UserPreferredCategoryFactory
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory
from catalog.models import Book
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory

pytestmark = pytest.mark.django_db

HOME = "/api/recommendations/home"
POPULAR = "/api/recommendations/popular"


def result_ids(response):
    return [item["id"] for item in response.json()["results"]]


@pytest.fixture
def store():
    """2 thể loại x 4 sách và 12 sách thể loại khác bán chạy hơn; mỗi sách một tác giả."""
    novel, science, other = CategoryFactory(), CategoryFactory(), CategoryFactory()

    def make(category, sold, **kw):
        return BookFactory(categories=[category], authors=[AuthorFactory()], sold_count=sold, **kw)

    novels = [make(novel, 10 + i, avg_rating=4.0, rating_count=3) for i in range(4)]
    sciences = [make(science, 20 + i, avg_rating=4.2, rating_count=4) for i in range(4)]
    others = [make(other, 100 + i, avg_rating=4.5, rating_count=10) for i in range(12)]
    return novel, science, novels, sciences, others


# ===== /home: khách vãng lai =====


def test_guest_without_categories_gets_popularity(client, store):
    *_, others = store
    response = client.get(HOME)
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "popularity"
    assert len(body["results"]) == 12
    # Popularity = điểm kết hợp: nhóm bán chạy và đánh giá cao nhất đứng đầu
    assert result_ids(response) == [b.id for b in reversed(others)]


def test_guest_empty_category_ids_is_popularity(client, store):
    assert client.get(HOME, {"category_ids": ""}).json()["source"] == "popularity"


def test_guest_with_categories_gets_preference_then_popularity(client, store):
    novel, _, novels, sciences, others = store
    response = client.get(HOME, {"category_ids": f"{novel.id}"})
    body = response.json()
    assert body["source"] == "preference"
    ids = result_ids(response)
    assert len(ids) == 12
    # 4 sách thể loại đã chọn đứng đầu (bán chạy hơn trước), phần còn lại bổ sung Popularity
    assert ids[:4] == [b.id for b in reversed(novels)]
    assert set(ids[4:]) <= {b.id for b in sciences + others}


def test_guest_two_categories(client, store):
    novel, science, novels, sciences, _ = store
    ids = result_ids(client.get(HOME, {"category_ids": f"{novel.id},{science.id}"}))
    assert set(ids[:8]) == {b.id for b in novels + sciences}


def test_guest_unknown_category_ids_are_ignored(client, store):
    novel, _, novels, _, _ = store
    response = client.get(HOME, {"category_ids": f"99999,{novel.id}"})
    assert response.status_code == 200
    assert response.json()["source"] == "preference"
    assert result_ids(response)[:4] == [b.id for b in reversed(novels)]

    only_unknown = client.get(HOME, {"category_ids": "99998,99999"})
    assert only_unknown.status_code == 200
    assert only_unknown.json()["source"] == "popularity"


@pytest.mark.parametrize(
    "value", ["abc", "0", "1,-2", "1.5", ",".join(str(i) for i in range(1, 102))]
)
def test_guest_malformed_category_ids(client, store, value):
    response = client.get(HOME, {"category_ids": value})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "category_ids" in error["details"]


def test_category_with_only_unavailable_books_falls_back_to_popularity(client, store):
    novel, _, novels, _, _ = store
    Book.objects.filter(id__in=[b.id for b in novels[:2]]).update(is_active=False)
    Book.objects.filter(id__in=[b.id for b in novels[2:]]).update(stock=0)
    response = client.get(HOME, {"category_ids": novel.id})
    assert response.json()["source"] == "popularity"
    ids = result_ids(response)
    assert len(ids) == 12
    assert not set(ids) & {b.id for b in novels}


def test_home_never_empty_with_few_books(client):
    book = BookFactory()
    response = client.get(HOME, {"category_ids": "99999"})
    assert response.json() == {"source": "popularity", "results": response.json()["results"]}
    assert result_ids(response) == [book.id]


def test_home_results_use_common_book_format(client, store):
    item = client.get(HOME).json()["results"][0]
    assert set(item) == set(client.get("/api/books").json()["results"][0])


# ===== /home: khách hàng =====


def test_customer_uses_saved_categories_and_ignores_param(store):
    novel, science, novels, _, _ = store
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=novel)
    response = auth_client(customer).get(HOME, {"category_ids": science.id})
    assert response.json()["source"] == "preference"
    assert result_ids(response)[:4] == [b.id for b in reversed(novels)]


def test_customer_without_saved_categories_gets_popularity(store):
    novel, *_ = store
    response = auth_client(UserFactory()).get(HOME, {"category_ids": novel.id})
    assert response.json()["source"] == "popularity"


def test_customer_purchased_books_excluded(store):
    novel, _, novels, _, others = store
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=novel)
    UserInteractionFactory(user=customer, book=novels[3], type="purchase")
    UserInteractionFactory(user=customer, book=others[11], type="purchase")
    ids = result_ids(auth_client(customer).get(HOME))
    assert novels[3].id not in ids
    assert others[11].id not in ids
    assert len(ids) == 12


def test_admin_treated_as_guest(store):
    novel, _, novels, _, _ = store
    response = auth_client(AdminFactory()).get(HOME, {"category_ids": novel.id})
    assert response.json()["source"] == "preference"


def test_home_at_most_three_books_per_author(client):
    category, author = CategoryFactory(), AuthorFactory()
    for i in range(5):
        BookFactory(categories=[category], authors=[author], sold_count=50 + i)
    response = client.get(HOME, {"category_ids": category.id})
    assert response.json()["source"] == "preference"
    assert len(result_ids(response)) == 3


def test_home_does_not_record_interactions(store):
    from interactions.models import UserInteraction

    auth_client(UserFactory()).get(HOME)
    assert not UserInteraction.objects.exists()


# ===== /popular =====


def test_bestseller(client, store):
    *_, others = store
    response = client.get(POPULAR, {"type": "bestseller"})
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "popularity"
    assert result_ids(response) == [b.id for b in reversed(others)]


def test_top_rated_bayesian(client):
    one_five = BookFactory(avg_rating=5.0, rating_count=1, authors=[AuthorFactory()])
    many = BookFactory(avg_rating=4.8, rating_count=20, authors=[AuthorFactory()])
    BookFactory(avg_rating=3.5, rating_count=30, authors=[AuthorFactory()])
    ids = result_ids(client.get(POPULAR, {"type": "top_rated"}))
    assert ids.index(many.id) < ids.index(one_five.id)


def test_top_rated_padded_with_bestsellers(client):
    rated = BookFactory(avg_rating=4.0, rating_count=2, sold_count=0)
    unrated = [BookFactory(sold_count=10 + i) for i in range(3)]
    response = client.get(POPULAR, {"type": "top_rated"})
    assert response.json()["source"] == "popularity"
    assert result_ids(response) == [rated.id] + [b.id for b in reversed(unrated)]


def test_popular_filters_hidden_out_of_stock_purchased_even_from_cache(store):
    *_, others = store
    customer = UserFactory()
    client = auth_client(customer)
    first = result_ids(client.get(POPULAR, {"type": "bestseller"}))
    assert first[0] == others[11].id

    # Xếp hạng đang nằm trong bộ nhớ đệm; lọc lại khi đọc
    Book.objects.filter(pk=others[11].pk).update(is_active=False)
    Book.objects.filter(pk=others[10].pk).update(stock=0)
    UserInteractionFactory(user=customer, book=others[9], type="purchase")
    ids = result_ids(client.get(POPULAR, {"type": "bestseller"}))
    assert not {others[11].id, others[10].id, others[9].id} & set(ids)
    assert len(ids) == 12


def test_popular_at_most_three_books_per_author(client):
    author = AuthorFactory()
    for i in range(5):
        BookFactory(authors=[author], sold_count=100 + i)
    BookFactory(authors=[AuthorFactory()], sold_count=1)
    assert len(result_ids(client.get(POPULAR, {"type": "bestseller"}))) == 4


@pytest.mark.parametrize("params", [{}, {"type": "newest"}, {"type": ""}])
def test_popular_invalid_type(client, params):
    response = client.get(POPULAR, params)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "type" in error["details"]
