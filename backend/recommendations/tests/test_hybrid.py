"""Hybrid Filtering, "Dành cho bạn" có bộ nhớ đệm, "Có thể bạn cần thêm" (B17).

04-goi-y.md mục 5, 7, 9.2; 03-api.md mục 1.6, 9.
"""

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from accounts.factories import AdminFactory, UserFactory, UserPreferredCategoryFactory
from accounts.services import set_preferred_categories
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Book
from catalog.services import set_book_authors
from catalog.tests.conftest import auth_client
from interactions.factories import UserInteractionFactory
from interactions.models import UserInteraction
from interactions.services import record_interaction, view_dedup_cache_key
from recommendations import content_based, hybrid, lists
from recommendations.collaborative import get_svd_model, train_svd
from recommendations.content_based import get_tfidf_model, train_tfidf
from recommendations.services import user_home_cache_key
from recommendations.tests.test_collaborative import make_users, rate
from shopping.factories import CartItemFactory
from shopping.services import add_to_cart, add_to_wishlist, merge_cart

HOME = "/api/recommendations/home"
CART = "/api/recommendations/cart"
T = UserInteraction.Type

NOVEL = "Tiểu thuyết về tình yêu, ký ức tuổi trẻ, làng quê và những mùa hè rực rỡ"
SCIENCE = "Khám phá vũ trụ, vật lý lượng tử, thuyết tiến hóa và thiên văn hiện đại"


def result_ids(response):
    return [item["id"] for item in response.json()["results"]]


# ===== α và chấm điểm (không cần DB) =====


@pytest.mark.parametrize(
    ("num_books", "uses_cf", "alpha"),
    [
        (1, True, 1.0),
        (4, True, 1.0),
        (5, True, 0.5),
        (19, True, 0.5),
        (20, True, 0.2),
        (60, True, 0.2),
        # Không có trong mô hình SVD (hoặc chưa có mô hình): luôn α = 1
        (5, False, 1.0),
        (25, False, 1.0),
    ],
)
def test_alpha_by_number_of_books(num_books, uses_cf, alpha):
    assert hybrid.hybrid_alpha(num_books, uses_cf) == alpha


def test_alpha_follows_settings(settings):
    settings.RECOMMENDER = {
        **settings.RECOMMENDER,
        "HYBRID_ALPHA": {"low": 0.9, "mid": 0.5, "high": 0.2},
        "HYBRID_THRESHOLDS": (3, 10),
    }
    assert [hybrid.hybrid_alpha(n, True) for n in (2, 3, 9, 10)] == [0.9, 0.5, 0.5, 0.2]


def test_combine_min_max_and_missing_scores():
    cb = {1: 0.2, 2: 0.4, 3: 0.6}
    # Sách 3 không có trong mô hình SVD: phần CF = 0
    cf = {1: 5.0, 2: 1.0}
    ranked = hybrid.combine_scores(cb, cf, [1, 2, 3], 0.7)
    assert [i for i, _ in ranked] == [3, 2, 1]
    scores = dict(ranked)
    assert scores[3] == pytest.approx(0.7)
    assert scores[2] == pytest.approx(0.35)
    assert scores[1] == pytest.approx(0.3)


def test_combine_equal_values_normalize_to_one_and_ties_by_id():
    # max = min thì gán 1,0 (mục 5.1); bằng điểm thì id tăng dần
    ranked = hybrid.combine_scores({9: 0.5, 4: 0.5, 7: 0.5}, {}, [9, 4, 7], 1.0)
    assert ranked == [(4, 1.0), (7, 1.0), (9, 1.0)]


def test_combine_is_deterministic():
    cb = {i: (i * 37 % 11) / 10 for i in range(1, 30)}
    cf = {i: 1 + (i * 13 % 5) for i in range(1, 30)}
    first = hybrid.combine_scores(cb, cf, list(range(1, 30)), 0.4)
    assert first == hybrid.combine_scores(cb, cf, list(reversed(range(1, 30))), 0.4)


# ===== Dữ liệu dùng chung =====


@pytest.fixture
def library(db, settings):
    """12 tiểu thuyết, 12 sách khoa học (mỗi sách một tác giả); 30 người đọc đánh giá mọi sách:
    nửa thích tiểu thuyết, nửa thích khoa học. Ngưỡng SVD hạ cho dữ liệu nhỏ.
    """
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SVD_MIN_USERS": 20, "SVD_MIN_PAIRS": 500}
    publisher = PublisherFactory()
    novel, science = CategoryFactory(name="Tiểu thuyết"), CategoryFactory(name="Khoa học")

    def make(i, title, description, category, sold):
        return BookFactory(
            title=title,
            description=description,
            publisher=publisher,
            authors=[AuthorFactory(name=f"Tác giả {i}")],
            categories=[category],
            sold_count=sold,
        )

    novels = [make(i, f"Truyện {i}", f"{NOVEL}. Chương {i}.", novel, i) for i in range(12)]
    sciences = [
        make(100 + i, f"Khoa học {i}", f"{SCIENCE}. Phần {i}.", science, 100 + i) for i in range(12)
    ]
    readers = make_users(30, prefix="reader")
    pairs = []
    for index, user in enumerate(readers):
        liked, other = (novels, sciences) if index < 15 else (sciences, novels)
        pairs += [(user, b, 5 if (index + i) % 4 else 4) for i, b in enumerate(liked)]
        pairs += [(user, b, 1 if (index + i) % 3 else 2) for i, b in enumerate(other)]
    rate(pairs)
    return novels, sciences


def interact(user, books, type_=T.VIEW, value=None):
    for book in books:
        UserInteractionFactory(user=user, book=book, type=type_, value=value)


def cached_home(user):
    return cache.get(user_home_cache_key(user.id))


def home(user):
    return auth_client(user).get(HOME)


# ===== /home: α và source =====


def test_few_interactions_use_cb(library):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:4])
    train_tfidf()
    train_svd()

    response = home(me)
    assert response.status_code == 200
    assert response.json()["source"] == "cb"
    ids = result_ids(response)
    assert len(ids) == 12
    # Không gợi ý sách đã tương tác; CB đưa tiểu thuyết còn lại lên đầu
    assert not set(ids) & {b.id for b in novels[:4]}
    assert set(ids[:8]) == {b.id for b in novels[4:]}
    assert cached_home(me)["alpha"] == 1.0


@pytest.mark.parametrize(("num_books", "alpha"), [(5, 0.5), (19, 0.5), (20, 0.2)])
def test_alpha_in_api_when_user_in_svd(library, num_books, alpha):
    novels, sciences = library
    me = UserFactory()
    # Đánh giá trước khi huấn luyện nên có trong mô hình SVD
    rate((me, b, 5) for b in (novels + sciences)[:num_books])
    train_tfidf()
    train_svd()
    assert get_svd_model().has_user(me.id)

    response = home(me)
    assert response.json()["source"] == "hybrid"
    assert cached_home(me)["alpha"] == alpha
    assert len(result_ids(response)) == 12


def test_user_not_in_svd_uses_alpha_one(library):
    novels, sciences = library
    me = UserFactory()
    train_tfidf()
    train_svd()
    # Tương tác sau lần huấn luyện: đủ 20 sách nhưng chưa có trong mô hình
    interact(me, (novels + sciences)[:20])
    assert not get_svd_model().has_user(me.id)

    response = home(me)
    assert response.json()["source"] == "cb"
    assert cached_home(me)["alpha"] == 1.0


def test_no_svd_model_uses_alpha_one(library):
    novels, _ = library
    me = UserFactory()
    rate((me, b, 5) for b in novels[:6])
    train_tfidf()
    assert home(me).json()["source"] == "cb"
    assert cached_home(me)["alpha"] == 1.0


def test_customer_without_interactions_uses_preference_or_popularity(library):
    novels, _ = library
    train_tfidf()
    train_svd()
    me = UserFactory()
    assert home(me).json()["source"] == "popularity"
    UserPreferredCategoryFactory(user=me, category=novels[0].categories.first())
    assert home(me).json()["source"] == "preference"
    # Không lưu đệm cho khách 0 tương tác
    assert cached_home(me) is None


def test_hybrid_differs_from_cb_and_is_deterministic(library):
    novels, sciences = library
    me = UserFactory()
    rate((me, b, 5) for b in novels[:5])
    rate((me, b, 4) for b in sciences[:3])
    train_tfidf()
    train_svd()
    first = result_ids(home(me))
    cache.clear()
    assert result_ids(home(me)) == first
    ranking = hybrid.rank_home(me, hybrid.Models.current(), hybrid.interacted_book_ids(me))
    assert (
        ranking.ids
        == hybrid.rank_home(me, hybrid.Models.current(), hybrid.interacted_book_ids(me)).ids
    )


# ===== /home: lọc =====


def test_excludes_purchased_wishlisted_and_cart_books(library):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:2])
    interact(me, [novels[2]], T.PURCHASE)
    interact(me, [novels[3]], T.WISHLIST)
    interact(me, [novels[4]], T.CART)
    train_tfidf()
    ids = result_ids(home(me))
    assert not set(ids) & {b.id for b in novels[:5]}
    assert len(ids) == 12


def test_at_most_three_books_per_author(library):
    novels, _ = library
    author = AuthorFactory(name="Tác giả chung")
    for book in novels[2:8]:
        set_book_authors(book, [author.id])
    me = UserFactory()
    interact(me, novels[:2])
    train_tfidf()
    ids = result_ids(home(me))
    assert len(set(ids) & {b.id for b in novels[2:8]}) == 3


# ===== /home: chuỗi dự phòng =====


def test_no_models_falls_back_to_preference_then_popularity(library):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:3])
    assert home(me).json()["source"] == "popularity"
    UserPreferredCategoryFactory(user=me, category=novels[0].categories.first())
    response = home(me)
    assert response.json()["source"] == "preference"
    ids = result_ids(response)
    assert len(ids) == 12
    assert not set(ids) & {b.id for b in novels[:3]}


def test_empty_cb_profile_falls_back(library):
    novels, _ = library
    me = UserFactory()
    # Sách bị chê không vào hồ sơ CB (CB_PROFILE_MIN_RATING)
    rate((me, b, 1) for b in novels[:2])
    train_tfidf()
    response = home(me)
    assert response.json()["source"] == "popularity"
    assert len(result_ids(response)) == 12


def test_hybrid_fills_from_cb_beyond_candidates(library, settings):
    novels, _ = library
    me = UserFactory()
    rate((me, b, 5) for b in novels[:6])
    train_tfidf()
    train_svd()
    settings.RECOMMENDER = {**settings.RECOMMENDER, "CANDIDATES_PER_METHOD": 2}
    response = home(me)
    assert response.json()["source"] == "hybrid"
    assert len(result_ids(response)) == 12


def test_never_empty_when_every_book_interacted(library):
    novels, sciences = library
    me = UserFactory()
    interact(me, novels + sciences)
    train_tfidf()
    response = home(me)
    assert response.json()["source"] == "popularity"
    # Bổ sung lại theo BR15 (chưa mua, đang bán, còn hàng)
    assert len(result_ids(response)) == 12


# ===== Bộ nhớ đệm =====


def test_second_read_uses_cache(library, monkeypatch):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:3])
    train_tfidf()
    first = result_ids(home(me))
    assert cached_home(me)["ids"]

    def fail(*args, **kwargs):
        raise AssertionError("Không được tính lại khi còn bộ nhớ đệm")

    monkeypatch.setattr(hybrid, "rank_home", fail)
    assert result_ids(home(me)) == first


def test_cached_read_still_filters_hidden_out_of_stock_and_purchased(library):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:3])
    train_tfidf()
    first = result_ids(home(me))
    hidden, empty, bought = first[:3]
    Book.objects.filter(id=hidden).update(is_active=False)
    Book.objects.filter(id=empty).update(stock=0)
    # Ghi thẳng vào DB, không qua dịch vụ: bộ nhớ đệm chưa bị xóa
    UserInteraction.objects.create(user=me, book_id=bought, type=T.PURCHASE)
    assert cached_home(me) is not None

    ids = result_ids(home(me))
    assert not {hidden, empty, bought} & set(ids)
    assert len(ids) == 12


def test_cache_recomputed_when_model_changes(library):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:3])
    train_tfidf()
    home(me)
    old = cached_home(me)["models"]["tfidf"]
    run = train_tfidf()
    home(me)
    assert cached_home(me)["models"]["tfidf"] == run.artifact_path != old


def test_cache_timeout_from_settings(library, settings, monkeypatch):
    novels, _ = library
    settings.RECOMMENDER = {**settings.RECOMMENDER, "USER_HOME_CACHE_SECONDS": 123}
    me = UserFactory()
    interact(me, novels[:3])
    train_tfidf()
    calls = []
    original = cache.set

    def spy(key, value, timeout=None, **kwargs):
        calls.append((key, timeout))
        return original(key, value, timeout=timeout, **kwargs)

    monkeypatch.setattr(cache, "set", spy)
    home(me)
    assert (user_home_cache_key(me.id), 123) in calls


def test_cached_read_query_count(library, django_assert_max_num_queries):
    novels, _ = library
    me = UserFactory()
    interact(me, novels[:3])
    train_tfidf()
    client = auth_client(me)
    client.get(HOME)
    with django_assert_max_num_queries(12):
        client.get(HOME)


def test_new_behavior_changes_result(library, django_capture_on_commit_callbacks):
    novels, sciences = library
    me = UserFactory()
    interact(me, novels[:2])
    train_tfidf()
    before = result_ids(home(me))
    assert set(before[:8]) <= {b.id for b in novels}

    # Yêu thích nhiều sách khoa học: hồ sơ CB nghiêng về khoa học
    with django_capture_on_commit_callbacks(execute=True):
        for book in sciences[:6]:
            add_to_wishlist(me, book.id)
    after = result_ids(home(me))
    assert after != before
    assert not set(after) & {b.id for b in sciences[:6]}
    assert set(after[:4]) <= {b.id for b in sciences[6:]}


# ----- Xóa bộ nhớ đệm đúng lúc -----

SENTINEL = {"models": {}, "source": "cb", "ids": [], "alpha": 1.0}


@pytest.fixture
def me(db):
    user = UserFactory()
    cache.set(user_home_cache_key(user.id), SENTINEL)
    return user


def cache_cleared(user) -> bool:
    return cached_home(user) is None


def test_first_view_clears_cache(me, django_capture_on_commit_callbacks):
    book = BookFactory()
    with django_capture_on_commit_callbacks(execute=True):
        assert record_interaction(me, book, T.VIEW) is not None
    assert cache_cleared(me)


def test_repeat_view_keeps_cache(me, django_capture_on_commit_callbacks):
    book = BookFactory()
    old = UserInteraction.objects.create(user=me, book=book, type=T.VIEW)
    UserInteraction.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=1))
    cache.delete(view_dedup_cache_key(me.id, book.id))
    with django_capture_on_commit_callbacks(execute=True):
        assert record_interaction(me, book, T.VIEW) is not None
    assert not cache_cleared(me)


def test_deduplicated_view_keeps_cache(me, django_capture_on_commit_callbacks):
    book = BookFactory()
    with django_capture_on_commit_callbacks(execute=True):
        record_interaction(me, book, T.VIEW)
    cache.set(user_home_cache_key(me.id), SENTINEL)
    with django_capture_on_commit_callbacks(execute=True):
        assert record_interaction(me, book, T.VIEW) is None
    assert not cache_cleared(me)


def test_view_through_book_detail_api_clears_cache(me, django_capture_on_commit_callbacks):
    book = BookFactory()
    with django_capture_on_commit_callbacks(execute=True):
        assert auth_client(me).get(f"/api/books/{book.slug}").status_code == 200
    assert cache_cleared(me)


def test_new_cart_book_clears_cache_increment_does_not(me, django_capture_on_commit_callbacks):
    book = BookFactory(stock=10)
    with django_capture_on_commit_callbacks(execute=True):
        assert add_to_cart(me, book.id, 1) is True
    assert cache_cleared(me)

    cache.set(user_home_cache_key(me.id), SENTINEL)
    with django_capture_on_commit_callbacks(execute=True):
        assert add_to_cart(me, book.id, 1) is False
    assert not cache_cleared(me)


def test_merge_cart_clears_cache_only_with_new_books(me, django_capture_on_commit_callbacks):
    existing, new = BookFactory(stock=10), BookFactory(stock=10)
    CartItemFactory(user=me, book=existing, quantity=1)
    with django_capture_on_commit_callbacks(execute=True):
        merge_cart(me, [{"book_id": existing.id, "quantity": 3}])
    assert not cache_cleared(me)
    with django_capture_on_commit_callbacks(execute=True):
        merge_cart(me, [{"book_id": new.id, "quantity": 1}])
    assert cache_cleared(me)


def test_wishlist_and_preferences_clear_cache(me):
    add_to_wishlist(me, BookFactory().id)
    assert cache_cleared(me)
    cache.set(user_home_cache_key(me.id), SENTINEL)
    set_preferred_categories(me, [CategoryFactory().id])
    assert cache_cleared(me)


def test_rolled_back_view_keeps_cache(me, django_capture_on_commit_callbacks):
    book = BookFactory()
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError), transaction.atomic():
            record_interaction(me, book, T.VIEW)
            raise RuntimeError
    assert not cache_cleared(me)


# ===== /cart =====


def test_cart_guest_merges_similar_books_by_max_score(client, library):
    novels, sciences = library
    train_tfidf()
    response = client.get(CART, {"book_ids": f"{novels[0].id},{sciences[0].id}"})
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "cb"
    ids = result_ids(response)
    assert len(ids) == 6
    assert not {novels[0].id, sciences[0].id} & set(ids)

    model = get_tfidf_model()
    best = {}
    for cart_id in (novels[0].id, sciences[0].id):
        for other, score in content_based.similar_book_ids(cart_id, model):
            best[other] = max(best.get(other, 0.0), score)
    expected = [i for i, _ in sorted(best.items(), key=lambda x: (-x[1], x[0]))]
    expected = [i for i in expected if i not in {novels[0].id, sciences[0].id}]
    assert ids == expected[:6]


def test_cart_guest_empty_or_no_model_is_popularity(client, library):
    novels, _ = library
    empty = client.get(CART)
    assert empty.json()["source"] == "popularity"
    assert len(result_ids(empty)) == 6
    assert client.get(CART, {"book_ids": ""}).json()["source"] == "popularity"
    # Chưa có mô hình TF-IDF
    assert client.get(CART, {"book_ids": novels[0].id}).json()["source"] == "popularity"


def test_cart_unknown_book_ids_ignored(client, library):
    novels, _ = library
    train_tfidf()
    response = client.get(CART, {"book_ids": f"99999,{novels[0].id}"})
    assert response.status_code == 200
    assert response.json()["source"] == "cb"
    assert client.get(CART, {"book_ids": "99998"}).json()["source"] == "popularity"


@pytest.mark.parametrize("value", ["abc", "1,-2", "0", ",,"])
def test_cart_invalid_book_ids(client, db, value):
    response = client.get(CART, {"book_ids": value})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "book_ids" in error["details"]


def test_cart_customer_uses_server_cart_and_ignores_param(library):
    novels, sciences = library
    train_tfidf()
    me = UserFactory()
    CartItemFactory(user=me, book=novels[0], quantity=1)
    interact(me, [novels[0]], T.CART)
    interact(me, [novels[1]], T.PURCHASE)
    response = auth_client(me).get(CART, {"book_ids": sciences[0].id})
    body = response.json()
    assert body["source"] == "cb"
    ids = result_ids(response)
    assert len(ids) == 6
    assert not {novels[0].id, novels[1].id} & set(ids)
    assert set(ids) <= {b.id for b in novels}


def test_cart_customer_in_svd_is_reranked_by_hybrid(library):
    novels, sciences = library
    me = UserFactory()
    rate((me, b, 5) for b in sciences[:6])
    train_tfidf()
    train_svd()
    CartItemFactory(user=me, book=novels[0], quantity=1)
    response = auth_client(me).get(CART)
    assert response.json()["source"] == "hybrid"
    ids = result_ids(response)
    assert len(ids) == 6
    assert novels[0].id not in ids


def test_cart_admin_treated_as_guest(library):
    novels, _ = library
    train_tfidf()
    response = auth_client(AdminFactory()).get(CART, {"book_ids": novels[0].id})
    assert response.json()["source"] == "cb"


def test_cart_does_not_record_interactions(library):
    novels, _ = library
    train_tfidf()
    me = UserFactory()
    auth_client(me).get(CART, {"book_ids": novels[0].id})
    assert not UserInteraction.objects.filter(user=me).exists()


def test_merged_similar_ids_ties_by_id(library):
    novels, _ = library
    train_tfidf()
    merged = lists.merged_similar_ids([novels[0].id, novels[0].id], get_tfidf_model())
    assert merged == [i for i, _ in content_based.similar_book_ids(novels[0].id, get_tfidf_model())]
