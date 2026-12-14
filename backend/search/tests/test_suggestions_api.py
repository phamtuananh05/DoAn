"""GET /api/search/suggestions: trạng thái 1 (ô trống) và 2 (đang nhập)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.factories import AdminFactory, UserFactory, UserPreferredCategoryFactory
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory
from catalog.models import Book
from catalog.tests.conftest import auth_client
from search.factories import SearchLogFactory
from search.models import SearchLog

pytestmark = pytest.mark.django_db

URL = "/api/search/suggestions"


def titles(items):
    return [item["title"] for item in items]


# ===== Trạng thái 1: ô trống =====


def test_empty_box_guest(client, shelf):
    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert body["recent_keywords"] == []
    # Chưa có lịch sử tìm kiếm: bổ sung bằng tên sách bán chạy
    assert len(body["popular_keywords"]) == 8
    assert body["recommended_source"] == "popularity"
    assert len(body["recommended_books"]) == 4


def test_empty_box_guest_with_categories(client, shelf):
    category = shelf.categories["vn"]
    body = client.get(URL, {"category_ids": str(category.id)}).json()
    assert body["recommended_source"] == "preference"
    assert set(titles(body["recommended_books"][:2])) == {
        "Mắt Biếc",
        "Cho Tôi Xin Một Vé Đi Tuổi Thơ",
    }


def test_empty_box_invalid_category_ids(client, shelf):
    response = client.get(URL, {"category_ids": "abc"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_recent_keywords_of_customer(shelf):
    customer, other = UserFactory(), UserFactory()
    now = timezone.now()
    for minutes, keyword in enumerate(["a1", "a2", "a3", "a4", "a5", "a6", "a2"]):
        SearchLogFactory(
            user=customer, keyword=keyword, created_at=now + timedelta(minutes=minutes)
        )
    SearchLogFactory(user=other, keyword="khac", created_at=now + timedelta(hours=1))
    body = auth_client(customer).get(URL).json()
    # 5 từ khóa khác nhau, mới nhất trước; "a2" tìm lại nên lên đầu
    assert body["recent_keywords"] == ["a2", "a6", "a5", "a4", "a3"]


def test_admin_has_no_recent_keywords(shelf):
    admin = AdminFactory()
    SearchLogFactory(user=admin, keyword="thu")
    assert auth_client(admin).get(URL).json()["recent_keywords"] == []


# ===== Từ khóa phổ biến =====


def _log(keyword, user, days_ago=0, result_count=3):
    SearchLogFactory(
        user=user,
        keyword=keyword,
        result_count=result_count,
        created_at=timezone.now() - timedelta(days=days_ago),
    )


def test_popular_keywords_by_distinct_customers(client, shelf):
    users = UserFactory.create_batch(3)
    for user in users:
        _log("mắt biếc", user)
    for user in users[:2]:
        _log("harry potter", user)
    keywords = client.get(URL).json()["popular_keywords"]
    assert keywords[:2] == ["mắt biếc", "harry potter"]


def test_one_customer_repeating_is_not_popular(client, shelf):
    spammer = UserFactory()
    for _ in range(50):
        _log("quảng cáo", spammer)
    assert "quảng cáo" not in client.get(URL).json()["popular_keywords"]


def test_guest_logs_not_counted(client, shelf):
    for _ in range(20):
        _log("khach vang lai", None)
    assert "khach vang lai" not in client.get(URL).json()["popular_keywords"]


def test_popular_ignores_old_and_empty_searches(client, shelf):
    users = UserFactory.create_batch(2)
    for user in users:
        _log("cu qua", user, days_ago=8)
        _log("khong ket qua", user, result_count=0)
    keywords = client.get(URL).json()["popular_keywords"]
    assert "cu qua" not in keywords
    assert "khong ket qua" not in keywords


def test_popular_filled_with_bestseller_titles(client, shelf):
    """Chưa có lịch sử tìm kiếm: bổ sung tên sách bán chạy, không trống, không có sách ẩn."""
    Book.objects.filter(id=shelf.books["mat_biec"].id).update(is_active=False)
    users = UserFactory.create_batch(2)
    for user in users:
        _log("harry potter", user)
    keywords = client.get(URL).json()["popular_keywords"]
    assert keywords == [
        "harry potter",
        "đắc nhân tâm",
        "nhà giả kim",
        "cho tôi xin một vé đi tuổi thơ",
        "harry potter và hòn đá phù thủy",
        "tâm lý học đám đông",
        "phi lý trí",
        "việt nam sử lược",
    ]


def test_popular_keywords_cached(client, shelf):
    first = client.get(URL).json()["popular_keywords"]
    for user in UserFactory.create_batch(2):
        _log("moi tim", user)
    assert client.get(URL).json()["popular_keywords"] == first


# ===== Trạng thái 2: đang nhập =====


def test_typing_matches_without_accents(client, shelf):
    body = client.get(URL, {"q": "nguyen"}).json()
    assert body["authors"] == [{"id": shelf.authors["nna"].id, "name": "Nguyễn Nhật Ánh"}]
    body = client.get(URL, {"q": "tam ly"}).json()
    assert titles(body["books"]) == ["Tâm Lý Học Đám Đông"]
    assert body["categories"] == [{"slug": "tam-ly-hoc", "name": "Tâm lý học"}]


def test_typing_one_character_returns_empty(client, shelf):
    body = client.get(URL, {"q": " a "}).json()
    assert body == {"books": [], "authors": [], "categories": []}


def test_typing_limits(client, db):
    category = CategoryFactory(name="Truyện ngắn")
    for i in range(7):
        CategoryFactory(name=f"Truyện thể loại {i}")
        author = AuthorFactory(name=f"Truyền Tác Giả {i}")
        BookFactory(title=f"Truyện số {i}", authors=[author], categories=[category])
    body = client.get(URL, {"q": "truy"}).json()
    assert len(body["books"]) == 5
    assert len(body["authors"]) == 3
    # Thể loại không còn sách đang bán không được gợi ý
    assert body["categories"] == [{"slug": category.slug, "name": "Truyện ngắn"}]


def test_typing_prefix_first_then_sold_count(client, db):
    inside = BookFactory(title="Cuốn Sách Kim Cương", sold_count=999)
    low = BookFactory(title="Kim Đồng Tuyển Tập", sold_count=1)
    high = BookFactory(title="Kim Chỉ Nam", sold_count=50)
    body = client.get(URL, {"q": "kim"}).json()
    assert [b["id"] for b in body["books"]] == [high.id, low.id, inside.id]


def test_typing_customer_preferred_category_first(db):
    liked = CategoryFactory()
    plain = BookFactory(title="Kim Chỉ Nam", sold_count=50)
    preferred = BookFactory(title="Kim Tự Tháp", sold_count=1, categories=[liked])
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=liked)
    body = auth_client(customer).get(URL, {"q": "kim"}).json()
    assert [b["id"] for b in body["books"]] == [preferred.id, plain.id]


def test_typing_hides_hidden_books_and_their_only_authors(client, shelf):
    Book.objects.filter(id=shelf.books["dac_nhan_tam"].id).update(is_active=False)
    assert client.get(URL, {"q": "dac nhan"}).json()["books"] == []
    assert client.get(URL, {"q": "dale"}).json()["authors"] == []
    assert client.get(URL, {"q": "ky nang"}).json()["categories"] == []


def test_typing_special_characters(client, shelf):
    for keyword in ("%%", "__", "'; DROP TABLE books; --", "📚📚"):
        response = client.get(URL, {"q": keyword})
        assert response.status_code == 200


def test_typing_too_long_rejected(client, shelf):
    response = client.get(URL, {"q": "a" * 101})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert SearchLog.objects.count() == 0
