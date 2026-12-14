"""GET /api/books/{slug}/also-liked: "Người đọc sách này cũng thích" (CF sách – sách, dự phòng CB).

03-api.md mục 9, 04-goi-y.md mục 4.2, 7.
"""

import pytest
from django.core.cache import cache

from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.services import set_book_authors
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from recommendations import collaborative
from recommendations.collaborative import get_svd_model, train_svd
from recommendations.content_based import train_tfidf
from recommendations.services import similar_cf_cache_key
from recommendations.tests.test_collaborative import make_users, rate

pytestmark = pytest.mark.django_db

NOVEL = "Tiểu thuyết về tình yêu, ký ức tuổi trẻ, làng quê và những mùa hè rực rỡ"
SCIENCE = "Khám phá vũ trụ, vật lý lượng tử, thuyết tiến hóa và thiên văn hiện đại"


@pytest.fixture
def library(settings):
    """12 tiểu thuyết, 12 sách khoa học (mỗi sách một tác giả); 30 người dùng đánh giá mọi sách:
    nửa thích tiểu thuyết, nửa thích khoa học. Ngưỡng SVD hạ cho dữ liệu nhỏ.
    """
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SVD_MIN_USERS": 20, "SVD_MIN_PAIRS": 500}
    publisher = PublisherFactory()
    novel, science = CategoryFactory(name="Tiểu thuyết"), CategoryFactory(name="Khoa học")
    novels = [
        BookFactory(
            title=f"Truyện {i}",
            description=f"{NOVEL}. Chương {i}.",
            publisher=publisher,
            authors=[AuthorFactory(name=f"Nhà văn {i}")],
            categories=[novel],
            sold_count=i,
        )
        for i in range(12)
    ]
    sciences = [
        BookFactory(
            title=f"Khoa học {i}",
            description=f"{SCIENCE}. Phần {i}.",
            publisher=publisher,
            authors=[AuthorFactory(name=f"Nhà khoa học {i}")],
            categories=[science],
            sold_count=100 + i,
        )
        for i in range(12)
    ]
    readers = make_users(30, prefix="reader")
    pairs = []
    for index, user in enumerate(readers):
        liked, other = (novels, sciences) if index < 15 else (sciences, novels)
        pairs += [(user, b, 5 if (index + i) % 4 else 4) for i, b in enumerate(liked)]
        pairs += [(user, b, 1 if (index + i) % 3 else 2) for i, b in enumerate(other)]
    rate(pairs)
    return novels, sciences


def url(book):
    return f"/api/books/{book.slug}/also-liked"


def result_ids(response):
    return [item["id"] for item in response.json()["results"]]


def cf_ranking(book):
    return [i for i, _ in collaborative.similar_book_ids(book.id, get_svd_model())]


def test_returns_cf_ranking(client, library):
    novels, _ = library
    train_svd()
    response = client.get(url(novels[0]))

    assert response.status_code == 200
    assert response.json()["source"] == "cf"
    ids = result_ids(response)
    assert len(ids) == 8
    assert novels[0].id not in ids
    ranking = cf_ranking(novels[0])
    assert ids == ranking[:8]


def test_results_use_common_book_format(client, library):
    novels, _ = library
    train_svd()
    item = client.get(url(novels[0])).json()["results"][0]
    assert set(item) == set(client.get("/api/books").json()["results"][0])


def test_filters_hidden_out_of_stock_after_caching(client, library):
    novels, _ = library
    train_svd()
    first = result_ids(client.get(url(novels[0])))
    assert cache.get(similar_cf_cache_key(novels[0].id))["ids"] == cf_ranking(novels[0])

    hidden, empty = (b for b in novels + library[1] if b.id in first[:2])
    hidden.is_active = False
    hidden.save()
    empty.stock = 0
    empty.save()

    second = result_ids(client.get(url(novels[0])))
    assert hidden.id not in second and empty.id not in second
    assert len(second) == 8


def test_customer_does_not_see_purchased_books(customer, library):
    novels, _ = library
    train_svd()
    top = cf_ranking(novels[0])[0]
    UserInteractionFactory(user=customer, book_id=top, type="purchase")
    ids = result_ids(auth_client(customer).get(url(novels[0])))
    assert top not in ids
    assert len(ids) == 8


def test_at_most_three_books_per_author(client, library):
    novels, sciences = library
    train_svd()
    author = AuthorFactory(name="Tác giả sung sức")
    for book in cf_ranking(novels[0])[:5]:
        book_obj = next(b for b in novels + sciences if b.id == book)
        set_book_authors(book_obj, [author.id])
    ids = result_ids(client.get(url(novels[0])))
    by_author = [b for b in novels + sciences if b.id in ids and author in b.authors.all()]
    assert len(by_author) == 3
    assert len(ids) == 8


def test_without_svd_model_uses_cb(client, library):
    novels, _ = library
    train_tfidf()
    response = client.get(url(novels[0]))
    assert response.json()["source"] == "cb"
    assert set(result_ids(response)) <= {b.id for b in novels}
    assert len(result_ids(response)) == 8


def test_book_not_in_model_uses_cb(client, library):
    """Sách thêm sau lần huấn luyện SVD (chưa đủ người tương tác) dùng CB."""
    novels, _ = library
    train_svd()
    train_tfidf()
    newcomer = BookFactory(
        title="Truyện mới",
        description=f"{NOVEL}. Tập mới.",
        categories=list(novels[0].categories.all()),
    )
    response = client.get(url(newcomer))
    assert response.json()["source"] == "cb"
    assert set(result_ids(response)) <= {b.id for b in novels}


def test_without_any_model_falls_back_to_popularity(client, library):
    _, sciences = library
    response = client.get(url(sciences[0]))
    assert response.json()["source"] == "popularity"
    ids = result_ids(response)
    assert len(ids) == 8
    assert ids[0] == sciences[11].id


def test_fills_when_cf_runs_short(client, library):
    novels, sciences = library
    train_svd()
    train_tfidf()
    keep = set(cf_ranking(novels[0])[:2])
    for book in novels + sciences:
        if book.id not in keep and book.id != novels[0].id:
            book.stock = 0
            book.save()
    extra = BookFactory(title="Sách còn hàng", description=f"{NOVEL}. Thêm.")
    ids = result_ids(client.get(url(novels[0])))
    assert ids[:2] == [i for i in cf_ranking(novels[0]) if i in keep]
    assert extra.id in ids
    assert client.get(url(novels[0])).json()["source"] == "cf"


def test_retraining_replaces_cached_ranking(client, library):
    novels, _ = library
    train_svd()
    client.get(url(novels[0]))
    old = cache.get(similar_cf_cache_key(novels[0].id))
    run = train_svd()
    client.get(url(novels[0]))
    assert cache.get(similar_cf_cache_key(novels[0].id))["model"] == run.artifact_path
    assert run.artifact_path != old["model"]


def test_hidden_or_unknown_book_is_404(client, library):
    novels, _ = library
    novels[0].is_active = False
    novels[0].save()
    assert client.get(url(novels[0])).status_code == 404
    assert client.get("/api/books/khong-ton-tai/also-liked").status_code == 404


def test_guest_allowed_and_no_interaction_recorded(client, customer, library):
    novels, _ = library
    train_svd()
    before = UserInteraction.objects.count()
    assert client.get(url(novels[0])).status_code == 200
    assert auth_client(customer).get(url(novels[0])).status_code == 200
    assert UserInteraction.objects.count() == before


def test_limit_from_settings(client, library, settings):
    novels, _ = library
    settings.RECOMMENDER = {**settings.RECOMMENDER, "ALSO_LIKED_LIMIT": 3}
    train_svd()
    assert len(result_ids(client.get(url(novels[0])))) == 3
