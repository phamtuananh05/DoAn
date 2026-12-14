"""Phần gợi ý dùng cho tìm kiếm (B18): điểm Hybrid theo ứng viên, "Có thể bạn cũng thích"."""

import pytest

from accounts.factories import AdminFactory, UserFactory, UserPreferredCategoryFactory
from catalog.models import Book
from recommendations import hybrid, lists
from recommendations.content_based import train_tfidf

pytestmark = pytest.mark.django_db


@pytest.fixture
def trained(corpus):
    train_tfidf()
    return corpus


def test_candidate_scores_follow_preference(trained):
    user = UserFactory()
    UserPreferredCategoryFactory(user=user, category=trained.categories["science"])
    candidates = [b.id for b in trained.books["literature"] + trained.books["science"]]
    scores = hybrid.candidate_scores(user, hybrid.Models.current(), candidates, 0)
    # Min-Max trên tập ứng viên: 0–1, sách thể loại quan tâm điểm cao hơn
    assert set(scores) <= set(candidates)
    assert max(scores.values()) == pytest.approx(1.0)
    science = min(scores.get(b.id, 0.0) for b in trained.books["science"])
    literature = max(scores.get(b.id, 0.0) for b in trained.books["literature"])
    assert science > literature


def test_candidate_scores_empty_profile(trained):
    scores = hybrid.candidate_scores(UserFactory(), hybrid.Models.current(), [1, 2], 0)
    assert scores == {}
    assert hybrid.candidate_scores(UserFactory(), hybrid.Models.current(), [], 0) == {}


def test_search_related_books_similar_to_seeds(trained):
    seeds = [trained.books["economics"][0].id]
    results = [b.id for b in trained.books["economics"][:2]]
    source, books = lists.search_related_books(seeds, results, None)
    ids = [b.id for b in books]
    assert source == "cb"
    assert len(ids) == 6
    assert not set(ids) & set(results)
    # Sách cùng thể loại kinh tế (chưa có trong kết quả) đứng đầu
    assert set(ids[:2]) == {b.id for b in trained.books["economics"][2:]}


def test_search_related_books_excludes_hidden_and_out_of_stock(trained):
    seeds = [trained.books["economics"][0].id]
    hidden, empty = trained.books["economics"][2], trained.books["economics"][3]
    Book.objects.filter(id=hidden.id).update(is_active=False)
    Book.objects.filter(id=empty.id).update(stock=0)
    _, books = lists.search_related_books(seeds, seeds, None)
    assert not {hidden.id, empty.id} & {b.id for b in books}


def test_search_related_books_customer_reranked(trained):
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=trained.categories["economics"])
    source, books = lists.search_related_books([trained.books["economics"][0].id], [], customer)
    assert source in {"cb", "hybrid"}
    assert books


def test_search_related_books_without_seeds_is_popularity(trained):
    source, books = lists.search_related_books([], [], AdminFactory())
    assert source == "popularity"
    assert len(books) == 6
