"""GET /api/books/{slug}/similar: "Sách tương tự" (CB sách – sách, 03-api.md mục 9)."""

import pytest
from django.core.cache import cache

from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from recommendations import content_based
from recommendations.content_based import train_tfidf
from recommendations.services import similar_cb_cache_key

pytestmark = pytest.mark.django_db

NOVEL = "Tiểu thuyết về tình yêu, ký ức tuổi trẻ, làng quê và những mùa hè rực rỡ"
SCIENCE = "Khám phá vũ trụ, vật lý lượng tử, thuyết tiến hóa và thiên văn hiện đại"


@pytest.fixture
def shelf():
    """12 tiểu thuyết (6 tác giả × 2 sách) và 6 sách khoa học, sold_count tăng dần theo thứ tự."""
    publisher = PublisherFactory()
    novel, science = CategoryFactory(name="Tiểu thuyết"), CategoryFactory(name="Khoa học")
    novels, sciences = [], []
    for i in range(12):
        author = AuthorFactory(name=f"Nhà văn {chr(65 + i // 2)}")
        novels.append(
            BookFactory(
                title=f"Truyện {i}",
                description=f"{NOVEL}. Chương {i}.",
                publisher=publisher,
                authors=[author],
                categories=[novel],
                sold_count=i,
            )
        )
    for i in range(6):
        sciences.append(
            BookFactory(
                title=f"Khoa học {i}",
                description=f"{SCIENCE}. Phần {i}.",
                publisher=publisher,
                authors=[AuthorFactory(name=f"Nhà khoa học {i}")],
                categories=[science],
                sold_count=100 + i,
            )
        )
    return novels, sciences


def url(book):
    return f"/api/books/{book.slug}/similar"


def result_ids(response):
    return [item["id"] for item in response.json()["results"]]


def test_returns_cb_similar_books(client, shelf):
    novels, sciences = shelf
    train_tfidf()
    response = client.get(url(novels[0]))

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "cb"
    ids = result_ids(response)
    assert len(ids) == 8
    assert novels[0].id not in ids
    # Sách cùng thể loại đứng đầu, sách cùng tác giả trước tiên
    assert ids[0] == novels[1].id
    assert set(ids) <= {b.id for b in novels}


def test_results_use_common_book_format(client, shelf):
    novels, _ = shelf
    train_tfidf()
    item = client.get(url(novels[0])).json()["results"][0]
    list_item = client.get("/api/books").json()["results"][0]
    assert set(item) == set(list_item)


def test_filters_books_hidden_or_out_of_stock_after_caching(client, shelf):
    novels, _ = shelf
    train_tfidf()
    first = result_ids(client.get(url(novels[0])))
    assert cache.get(similar_cb_cache_key(novels[0].id)) is not None

    hidden, empty = (b for b in novels if b.id in first[:2])
    hidden.is_active = False
    hidden.save()
    empty.stock = 0
    empty.save()

    second = result_ids(client.get(url(novels[0])))
    assert hidden.id not in second and empty.id not in second
    assert len(second) == 8


def test_customer_does_not_see_purchased_books(customer, shelf):
    novels, _ = shelf
    train_tfidf()
    UserInteractionFactory(user=customer, book=novels[1], type="purchase")
    UserInteractionFactory(user=customer, book=novels[2], type="view")

    ids = result_ids(auth_client(customer).get(url(novels[0])))
    assert novels[1].id not in ids
    assert novels[2].id in ids


def test_at_most_three_books_per_author(client, shelf):
    novels, _ = shelf
    author = AuthorFactory(name="Tác giả sung sức")
    own = [
        BookFactory(
            title=f"Tuyển tập {i}",
            description=f"{NOVEL}. Quyển {i}.",
            authors=[author],
            categories=list(novels[0].categories.all()),
        )
        for i in range(6)
    ]
    train_tfidf()
    ids = result_ids(client.get(url(own[0])))
    assert len([i for i in ids if i in {b.id for b in own}]) == 3
    assert len(ids) == 8


def test_without_model_falls_back_to_bestsellers(client, shelf):
    novels, sciences = shelf
    response = client.get(url(sciences[5]))

    body = response.json()
    assert body["source"] == "popularity"
    ids = result_ids(response)
    # Bán chạy nhất trước; không có chính sách đang xem
    assert ids[:5] == [b.id for b in reversed(sciences[:5])]
    assert sciences[5].id not in ids
    assert len(ids) == 8


def test_fills_with_bestsellers_when_cb_runs_short(client, shelf):
    novels, sciences = shelf
    train_tfidf()
    # Chỉ còn 2 sách khoa học khác hiển thị: CB thiếu, bổ sung bán chạy
    for book in sciences[2:5]:
        book.stock = 0
        book.save()
    response = client.get(url(sciences[5]))
    ids = result_ids(response)
    assert response.json()["source"] == "cb"
    assert len(ids) == 8
    assert {sciences[0].id, sciences[1].id} <= set(ids)


def test_never_empty_when_cb_finds_nothing(client, shelf):
    novels, _ = shelf
    train_tfidf()
    loner = BookFactory(title="Zzz", description="Qqq xxx", publisher=PublisherFactory())
    response = client.get(url(loner))
    assert response.status_code == 200
    assert response.json()["source"] == "popularity"
    assert len(result_ids(response)) == 8


def test_new_book_after_training_uses_cb(client, shelf):
    novels, _ = shelf
    train_tfidf()
    newcomer = BookFactory(
        title="Truyện mới",
        description=f"{NOVEL}. Tập mới.",
        categories=list(novels[0].categories.all()),
    )
    response = client.get(url(newcomer))
    assert response.json()["source"] == "cb"
    assert set(result_ids(response)) <= {b.id for b in novels}


def test_second_call_reads_cache(client, shelf, monkeypatch):
    novels, _ = shelf
    train_tfidf()
    calls = []
    original = content_based.similar_book_ids
    monkeypatch.setattr(
        content_based,
        "similar_book_ids",
        lambda *args, **kwargs: calls.append(kwargs) or original(*args, **kwargs),
    )
    first = client.get(url(novels[0])).json()
    second = client.get(url(novels[0])).json()
    assert first == second
    assert calls == [{}]


def test_retraining_replaces_cached_ranking(client, shelf):
    novels, _ = shelf
    train_tfidf()
    client.get(url(novels[0]))
    old = cache.get(similar_cb_cache_key(novels[0].id))
    run = train_tfidf()
    client.get(url(novels[0]))
    assert (
        cache.get(similar_cb_cache_key(novels[0].id))["model"] == run.artifact_path != old["model"]
    )


def test_hidden_or_unknown_book_is_404(client, shelf):
    novels, _ = shelf
    novels[0].is_active = False
    novels[0].save()
    assert client.get(url(novels[0])).status_code == 404
    assert client.get("/api/books/khong-ton-tai/similar").status_code == 404


def test_guest_allowed_and_no_interaction_recorded(client, customer, shelf):
    novels, _ = shelf
    train_tfidf()
    assert client.get(url(novels[0])).status_code == 200
    assert auth_client(customer).get(url(novels[0])).status_code == 200
    assert not UserInteraction.objects.exists()


def test_limit_from_settings(client, shelf, settings):
    novels, _ = shelf
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SIMILAR_BOOKS_LIMIT": 3}
    train_tfidf()
    assert len(result_ids(client.get(url(novels[0])))) == 3
