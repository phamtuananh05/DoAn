"""GET /api/search: trạng thái 3, 4 và ghi search_logs (04-goi-y.md mục 8, 03-api.md mục 4)."""

import unicodedata

import pytest

from accounts.factories import AdminFactory, UserFactory, UserPreferredCategoryFactory
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory
from catalog.models import Book
from catalog.tests.conftest import auth_client
from search.models import SearchLog

pytestmark = pytest.mark.django_db

URL = "/api/search"


def titles(response):
    return [item["title"] for item in response.json()["results"]]


def titles_of(body):
    return [item["title"] for item in body["results"]]


def ids(items):
    return [item["id"] for item in items]


# ===== Không dấu khớp có dấu =====


def test_accentless_keyword_finds_accented_title(client, shelf):
    body = client.get(URL, {"q": "dac nhan tam"}).json()
    assert body["results"][0]["title"] == "Đắc Nhân Tâm"
    assert body["did_you_mean"] is None
    assert body["fallback"] is None


def test_accentless_author_name(client, shelf):
    found = titles(client.get(URL, {"q": "nguyen nhat anh"}))
    assert set(found[:2]) == {"Mắt Biếc", "Cho Tôi Xin Một Vé Đi Tuổi Thơ"}


def test_uppercase_and_nfd_keyword(client, shelf):
    assert titles(client.get(URL, {"q": "ĐẮC NHÂN"}))[0] == "Đắc Nhân Tâm"
    nfd = unicodedata.normalize("NFD", "đắc nhân tâm")
    assert titles(client.get(URL, {"q": nfd}))[0] == "Đắc Nhân Tâm"


def test_extra_whitespace_ignored(client, shelf):
    assert titles(client.get(URL, {"q": "  nha   gia kim "}))[0] == "Nhà Giả Kim"


# ===== Ngưỡng liên quan và điểm cộng =====


def test_no_noise_after_exact_title(client, shelf):
    """Ví dụ đã đo trên dữ liệu thật: chỉ còn đúng sách cần tìm."""
    assert titles(client.get(URL, {"q": "dac nhan tam"})) == ["Đắc Nhân Tâm"]
    assert titles(client.get(URL, {"q": "nha gia kim"})) == ["Nhà Giả Kim"]


def test_content_related_books_kept(client, shelf):
    """Ngưỡng tính trên Cosine gốc: sách thể loại Tâm lý học không có cụm "tâm lý" trong tên
    vẫn có mặt, dù sách khớp tên được cộng điểm."""
    found = titles(client.get(URL, {"q": "tâm lý"}))
    assert found[0] == "Tâm Lý Học Đám Đông"
    assert "Phi Lý Trí" in found


def test_book_added_after_training_found_by_name(client, shelf):
    book = BookFactory(title="Sách Mới Toanh")
    assert ids(client.get(URL, {"q": "sach moi toanh"}).json()["results"])[0] == book.id


@pytest.mark.parametrize(
    "keyword", ["dac nhan tam", "nguyen nhat anh", "tam", "harry", "%", "kim", "phu thuy"]
)
def test_search_contains_simple_book_search(client, shelf, keyword):
    """Mọi kết quả của /api/books?q= đều có trong /api/search: hai cách tìm không mâu thuẫn."""
    simple = set(ids(client.get("/api/books", {"q": keyword, "page_size": 100}).json()["results"]))
    full = set(ids(client.get(URL, {"q": keyword, "page_size": 100}).json()["results"]))
    assert simple <= full


def test_category_filter(client, shelf):
    found = titles(client.get(URL, {"q": "nguyen nhat anh", "category": "tieu-thuyet"}))
    assert "Mắt Biếc" not in found
    body = client.get(URL, {"q": "mat biec", "category": "khong-ton-tai"}).json()
    assert body["results"] == []


# ===== Gõ sai chính tả: did_you_mean =====


def test_typo_with_results_has_did_you_mean(client, shelf):
    body = client.get(URL, {"q": "dac nhan tamm"}).json()
    assert titles_of(body) == ["Đắc Nhân Tâm"]
    assert body["did_you_mean"] == "Đắc Nhân Tâm"


def test_typo_without_results_has_did_you_mean(client, shelf):
    body = client.get(URL, {"q": "harri poter"}).json()
    assert body["results"] == []
    assert body["did_you_mean"] == "Harry Potter"


def test_phrase_match_has_no_did_you_mean(client, shelf):
    assert client.get(URL, {"q": "harry potter"}).json()["did_you_mean"] is None


def test_category_name_keyword_has_no_did_you_mean(client, shelf):
    """ "kỹ năng sống" là tên thể loại: không coi là gõ sai."""
    assert client.get(URL, {"q": "ky nang song"}).json()["did_you_mean"] is None


def test_short_or_unrelated_keyword_has_no_did_you_mean(client, shelf):
    assert client.get(URL, {"q": "xyzqw"}).json()["did_you_mean"] is None
    assert client.get(URL, {"q": "abc"}).json()["did_you_mean"] is None


# ===== Trạng thái 4: không có kết quả =====


def test_no_results_falls_back_to_popularity(client, shelf):
    body = client.get(URL, {"q": "xyzqw"}).json()
    assert body["count"] == 0
    assert body["results"] == []
    assert body["recommendations"] == []
    assert body["recommendations_source"] is None
    assert body["fallback"]["source"] == "popularity"
    # Sách bán chạy nhất đứng đầu
    assert body["fallback"]["results"][0]["title"] == "Đắc Nhân Tâm"


def test_no_results_falls_back_to_close_content(client, shelf, settings):
    # Nâng ngưỡng chính để từ khóa chỉ còn khớp ở ngưỡng dự phòng
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SEARCH_MIN_RELEVANCE": 0.99}
    body = client.get(URL, {"q": "giao tiếp ứng xử"}).json()
    assert body["results"] == []
    assert body["fallback"]["source"] == "cb"
    assert body["fallback"]["results"][0]["title"] == "Đắc Nhân Tâm"


def test_fallback_excludes_out_of_stock(client, shelf, settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SEARCH_MIN_RELEVANCE": 0.99}
    Book.objects.filter(id=shelf.books["dac_nhan_tam"].id).update(stock=0)
    body = client.get(URL, {"q": "giao tiếp ứng xử"}).json()
    assert shelf.books["dac_nhan_tam"].id not in ids(body["fallback"]["results"])


# ===== Trạng thái 3: "Có thể bạn cũng thích" =====


def test_recommendations_exclude_results(client, shelf):
    body = client.get(URL, {"q": "nguyen nhat anh"}).json()
    assert body["recommendations_source"] in {"cb", "popularity"}
    assert 0 < len(body["recommendations"]) <= 6
    assert not set(ids(body["recommendations"])) & set(ids(body["results"]))


# ===== Cá nhân hóa =====


@pytest.fixture
def twins(shelf):
    """Hai sách giống hệt nhau trừ tên riêng và thể loại: cùng độ liên quan với "bí mật"."""
    from recommendations.content_based import train_tfidf

    adventure = CategoryFactory(name="Phiêu lưu")
    detective = CategoryFactory(name="Trinh thám")
    first = BookFactory(
        title="Bí Mật Rừng Sâu",
        description="Chuyến đi đầy bất ngờ.",
        authors=[AuthorFactory(name="Hồ Văn Quý")],
        categories=[adventure],
    )
    second = BookFactory(
        title="Bí Mật Biển Sâu",
        description="Chuyến đi đầy bất ngờ.",
        authors=[AuthorFactory(name="Lã Thị Uyên")],
        categories=[detective],
    )
    train_tfidf()
    return first, second, detective


def test_guest_order_ties_by_id(client, twins):
    first, second, _ = twins
    assert ids(client.get(URL, {"q": "bi mat"}).json()["results"])[:2] == [first.id, second.id]


def test_customer_preference_reorders_close_results(twins):
    first, second, detective = twins
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=detective)
    response = auth_client(customer).get(URL, {"q": "bi mat"})
    assert ids(response.json()["results"])[:2] == [second.id, first.id]


def test_preference_does_not_beat_title_match(shelf):
    customer = UserFactory()
    UserPreferredCategoryFactory(user=customer, category=shelf.categories["psychology"])
    response = auth_client(customer).get(URL, {"q": "dac nhan tam"})
    assert titles(response)[0] == "Đắc Nhân Tâm"


# ===== Sách ẩn =====


def test_hidden_book_never_appears(client, shelf):
    hidden = shelf.books["dac_nhan_tam"]
    Book.objects.filter(id=hidden.id).update(is_active=False)
    for keyword in ("dac nhan tam", "dac nhan tamm", "giao tiếp", "xyzqw"):
        body = client.get(URL, {"q": keyword}).json()
        everything = body["results"] + body["recommendations"]
        if body["fallback"]:
            everything += body["fallback"]["results"]
        assert hidden.id not in ids(everything)
        assert body["did_you_mean"] != "Đắc Nhân Tâm"


# ===== Tham số không hợp lệ, ký tự đặc biệt =====


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "   "}])
def test_blank_keyword_rejected(client, shelf, params):
    response = client.get(URL, params)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "q" in error["details"]
    assert SearchLog.objects.count() == 0


def test_too_long_keyword_rejected(client, shelf):
    assert client.get(URL, {"q": "a" * 100}).status_code == 200
    response = client.get(URL, {"q": "a" * 101})
    assert response.status_code == 400
    assert response.json()["error"]["details"]["q"] == ["Từ khóa tìm kiếm tối đa 100 ký tự."]


@pytest.mark.parametrize("keyword", ["%", "_", "'; DROP TABLE books; --", "📚 sách", "<script>"])
def test_special_characters(client, shelf, keyword):
    response = client.get(URL, {"q": keyword})
    assert response.status_code == 200
    body = response.json()
    # Danh sách hiển thị không bao giờ trống: không có kết quả thì có dự phòng
    assert body["results"] or body["fallback"]["results"]


# ===== Tất định =====


@pytest.mark.parametrize("keyword", ["nguyen nhat anh", "dac nhan tamm", "xyzqw", "tâm lý"])
def test_deterministic(client, shelf, keyword):
    assert client.get(URL, {"q": keyword}).json() == client.get(URL, {"q": keyword}).json()


# ===== Chưa có mô hình TF-IDF =====


def test_without_model_uses_name_match(client, db):
    book = BookFactory(title="Đắc Nhân Tâm")
    body = client.get(URL, {"q": "dac nhan tam"}).json()
    assert ids(body["results"]) == [book.id]
    assert client.get(URL, {"q": "xyzqw"}).json()["fallback"]["source"] == "popularity"


# ===== search_logs =====


def test_guest_search_logged_without_user(client, shelf):
    client.get(URL, {"q": "  Đắc   Nhân Tâm "})
    log = SearchLog.objects.get()
    assert log.user is None
    assert log.keyword == "đắc nhân tâm"
    assert log.result_count == 1
    assert log.category is None


def test_customer_search_logged_with_category(shelf):
    customer = UserFactory()
    auth_client(customer).get(URL, {"q": "nguyen nhat anh", "category": "van-hoc-viet-nam"})
    log = SearchLog.objects.get()
    assert log.user == customer
    assert log.category == shelf.categories["vn"]
    assert log.result_count == 2


def test_no_result_search_logged_with_zero(client, shelf):
    client.get(URL, {"q": "xyzqw"})
    assert SearchLog.objects.get().result_count == 0


def test_only_first_page_logged(client, shelf):
    first = client.get(URL, {"q": "nguyen nhat anh", "page_size": 1})
    assert first.json()["count"] >= 2
    client.get(URL, {"q": "nguyen nhat anh", "page_size": 1, "page": 2})
    assert SearchLog.objects.count() == 1


def test_admin_search_not_logged(shelf):
    response = auth_client(AdminFactory()).get(URL, {"q": "nguyen nhat anh"})
    assert response.status_code == 200
    assert SearchLog.objects.count() == 0


def test_suggestions_not_logged(client, shelf):
    client.get("/api/search/suggestions", {"q": "dac"})
    client.get("/api/search/suggestions")
    assert SearchLog.objects.count() == 0


def test_search_does_not_record_interactions(shelf):
    from interactions.models import UserInteraction

    auth_client(UserFactory()).get(URL, {"q": "dac nhan tam"})
    assert UserInteraction.objects.count() == 0
