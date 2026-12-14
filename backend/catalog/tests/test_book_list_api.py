"""GET /api/books: lọc, sắp xếp, ids, q, định dạng, số câu truy vấn."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.tests.helpers import error_code
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import BookAuthor

pytestmark = pytest.mark.django_db

URL = "/api/books"


def ids_of(response):
    assert response.status_code == 200, response.content
    return [b["id"] for b in response.json()["results"]]


# ===== Sách bị ẩn =====


def test_hidden_books_not_listed(client):
    visible = BookFactory()
    BookFactory(is_active=False)

    assert ids_of(client.get(URL)) == [visible.id]
    assert client.get(URL).json()["count"] == 1


def test_ids_never_returns_hidden_book(client):
    visible = BookFactory()
    hidden = BookFactory(is_active=False)

    result = ids_of(client.get(URL, {"ids": f"{visible.id},{hidden.id}"}))

    assert result == [visible.id]


def test_hidden_book_not_found_by_q_or_filters(client):
    category = CategoryFactory(slug="van-hoc")
    author = AuthorFactory(name="Dale Carnegie")
    BookFactory(title="Đắc Nhân Tâm", is_active=False, categories=[category], authors=[author])

    assert ids_of(client.get(URL, {"q": "dac nhan tam"})) == []
    assert ids_of(client.get(URL, {"category": "van-hoc"})) == []
    assert ids_of(client.get(URL, {"author": author.id})) == []


# ===== Bộ lọc =====


def test_filter_category_by_slug(client):
    van_hoc = CategoryFactory(slug="van-hoc")
    kinh_te = CategoryFactory(slug="kinh-te")
    b1 = BookFactory(categories=[van_hoc])
    BookFactory(categories=[kinh_te])

    assert ids_of(client.get(URL, {"category": "van-hoc"})) == [b1.id]
    assert ids_of(client.get(URL, {"category": "khong-co"})) == []


def test_filter_category_no_duplicates_with_many_categories(client):
    c1, c2 = CategoryFactory(), CategoryFactory()
    book = BookFactory(categories=[c1, c2])

    assert ids_of(client.get(URL, {"category": c1.slug})) == [book.id]


def test_filter_author(client):
    a1, a2 = AuthorFactory(), AuthorFactory()
    b1 = BookFactory(authors=[a1, a2])
    b2 = BookFactory(authors=[a2])

    assert ids_of(client.get(URL, {"author": a1.id})) == [b1.id]
    # Sách hai tác giả không bị lặp
    assert sorted(ids_of(client.get(URL, {"author": a2.id}))) == sorted([b1.id, b2.id])


def test_filter_publisher(client):
    p1, p2 = PublisherFactory(), PublisherFactory()
    b1 = BookFactory(publisher=p1)
    BookFactory(publisher=p2)

    assert ids_of(client.get(URL, {"publisher": p1.id})) == [b1.id]


def test_filter_price_range(client):
    cheap = BookFactory(price=40000)
    mid = BookFactory(price=100000)
    expensive = BookFactory(price=250000)

    assert set(ids_of(client.get(URL, {"min_price": 50000}))) == {mid.id, expensive.id}
    assert set(ids_of(client.get(URL, {"max_price": 100000}))) == {cheap.id, mid.id}
    assert ids_of(client.get(URL, {"min_price": 50000, "max_price": 200000})) == [mid.id]
    # Biên được tính (>=, <=)
    assert ids_of(client.get(URL, {"min_price": 100000, "max_price": 100000})) == [mid.id]


def test_filter_in_stock(client):
    available = BookFactory(stock=3)
    sold_out = BookFactory(stock=0)

    assert ids_of(client.get(URL, {"in_stock": "true"})) == [available.id]
    assert set(ids_of(client.get(URL, {"in_stock": "false"}))) == {available.id, sold_out.id}


def test_filter_ids(client):
    b1, b2, _b3 = BookFactory(), BookFactory(), BookFactory()

    result = ids_of(client.get(URL, {"ids": f"{b1.id}, {b2.id},{b2.id},999999"}))

    assert set(result) == {b1.id, b2.id}


def test_filters_combined(client):
    category = CategoryFactory()
    match = BookFactory(categories=[category], price=90000, stock=5)
    BookFactory(categories=[category], price=90000, stock=0)
    BookFactory(categories=[category], price=300000, stock=5)

    params = {"category": category.slug, "max_price": 100000, "in_stock": "true"}
    assert ids_of(client.get(URL, params)) == [match.id]


# ===== Tìm đơn giản q =====


def test_q_without_accents_finds_vietnamese_title(client):
    book = BookFactory(title="Đắc Nhân Tâm")
    BookFactory(title="Nhà Giả Kim")

    assert ids_of(client.get(URL, {"q": "dac nhan tam"})) == [book.id]


def test_q_case_and_accents_insensitive(client):
    book = BookFactory(title="Đắc Nhân Tâm")

    assert ids_of(client.get(URL, {"q": "ĐẮC NHÂN"})) == [book.id]
    assert ids_of(client.get(URL, {"q": "  nhan    tam "})) == [book.id]


def test_q_matches_author_name(client):
    nna = AuthorFactory(name="Nguyễn Nhật Ánh")
    book = BookFactory(title="Mắt Biếc", authors=[nna])
    BookFactory(title="Sách khác")

    assert ids_of(client.get(URL, {"q": "nguyen nhat anh"})) == [book.id]


def test_q_matches_title_or_author_without_duplicates(client):
    author = AuthorFactory(name="Tâm An")
    book = BookFactory(title="Đắc Nhân Tâm", authors=[author, AuthorFactory(name="Tâm Bình")])

    assert ids_of(client.get(URL, {"q": "tam"})) == [book.id]


def test_q_special_characters_are_literal(client):
    BookFactory(title="Sách thường")
    percent = BookFactory(title="Giảm 50% giá")

    assert ids_of(client.get(URL, {"q": "%"})) == [percent.id]
    assert ids_of(client.get(URL, {"q": "_"})) == []


def test_q_blank_ignored(client):
    BookFactory.create_batch(2)
    assert len(ids_of(client.get(URL, {"q": "   "}))) == 2


# ===== Sắp xếp =====


@pytest.fixture
def ordering_books():
    now = timezone.now()
    a = BookFactory(price=100000, sold_count=5, avg_rating=Decimal("4.0"))
    b = BookFactory(price=50000, sold_count=50, avg_rating=Decimal("3.5"))
    c = BookFactory(price=200000, sold_count=1, avg_rating=Decimal("4.8"))
    for book, days in ((a, 3), (b, 1), (c, 2)):
        book.created_at = now - timedelta(days=days)
        book.save()
    return a, b, c


@pytest.mark.parametrize(
    ("ordering", "expected"),
    [
        (None, "bca"),  # mặc định -created_at
        ("-created_at", "bca"),
        ("price", "bac"),
        ("-price", "cab"),
        ("-sold_count", "bac"),
        ("-avg_rating", "cab"),
    ],
)
def test_ordering(client, ordering_books, ordering, expected):
    by_name = dict(zip("abc", (b.id for b in ordering_books), strict=True))
    params = {"ordering": ordering} if ordering else {}

    assert ids_of(client.get(URL, params)) == [by_name[x] for x in expected]


def test_ordering_ties_broken_by_id_desc(client):
    b1 = BookFactory(price=50000)
    b2 = BookFactory(price=50000)

    assert ids_of(client.get(URL, {"ordering": "price"})) == [b2.id, b1.id]


# ===== Tham số sai =====


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"min_price": "abc"}, "min_price"),
        ({"max_price": "-1"}, "max_price"),
        ({"min_price": "1.5"}, "min_price"),
        ({"author": "x"}, "author"),
        ({"author": "0"}, "author"),
        ({"publisher": "abc"}, "publisher"),
        ({"ordering": "title"}, "ordering"),
        ({"ordering": "-stock"}, "ordering"),
        ({"ids": "1,a"}, "ids"),
        ({"ids": ","}, "ids"),
        ({"ids": "-3"}, "ids"),
        ({"in_stock": "yes"}, "in_stock"),
    ],
)
def test_invalid_params_return_validation_error(client, params, field):
    response = client.get(URL, params)

    assert response.status_code == 400
    assert error_code(response) == "VALIDATION_ERROR"
    assert field in response.json()["error"]["details"]


def test_ids_limit_100(client):
    ok = client.get(URL, {"ids": ",".join(str(i) for i in range(1, 101))})
    too_many = client.get(URL, {"ids": ",".join(str(i) for i in range(1, 102))})

    assert ok.status_code == 200
    assert too_many.status_code == 400
    assert "ids" in too_many.json()["error"]["details"]


# ===== Định dạng =====


def test_book_item_format(client):
    a1 = AuthorFactory(name="Tác giả đầu")
    a2 = AuthorFactory(name="Tác giả sau")
    book = BookFactory(
        title="Đắc Nhân Tâm",
        slug="dac-nhan-tam",
        price=86000,
        stock=24,
        avg_rating=Decimal("4.7"),
        rating_count=35,
        sold_count=120,
        cover_image="covers/dac-nhan-tam.jpg",
    )
    # Thứ tự tác giả theo position (như file CSV), không theo tên hay thứ tự dòng bảng nối
    BookAuthor.objects.create(book=book, author=a1, position=1)
    BookAuthor.objects.create(book=book, author=a2, position=0)

    item = client.get(URL).json()["results"][0]

    assert item == {
        "id": book.id,
        "slug": "dac-nhan-tam",
        "title": "Đắc Nhân Tâm",
        "authors": [{"id": a2.id, "name": "Tác giả sau"}, {"id": a1.id, "name": "Tác giả đầu"}],
        "cover_image": "/media/covers/dac-nhan-tam.jpg",
        "price": 86000,
        "stock": 24,
        "avg_rating": 4.7,
        "rating_count": 35,
        "sold_count": 120,
    }
    assert isinstance(item["price"], int)
    assert isinstance(item["avg_rating"], float)


def test_cover_image_null_and_zero_rating(client):
    BookFactory()

    item = client.get(URL).json()["results"][0]

    assert item["cover_image"] is None
    assert item["avg_rating"] == 0
    assert isinstance(item["avg_rating"], float)


def test_pagination(client):
    BookFactory.create_batch(25)

    page1 = client.get(URL).json()
    page2 = client.get(URL, {"page": 2, "page_size": 10}).json()

    assert page1["count"] == 25
    assert len(page1["results"]) == 20
    assert len(page2["results"]) == 10


# ===== Số câu truy vấn (tránh N+1) =====


def _make_books(n):
    publisher = PublisherFactory()
    category = CategoryFactory()
    for _ in range(n):
        BookFactory(
            publisher=publisher,
            authors=[AuthorFactory(), AuthorFactory()],
            categories=[category],
        )


def test_book_list_query_count_fixed(client, django_assert_num_queries):
    _make_books(5)
    # 1: COUNT (phân trang), 2: danh sách sách, 3: prefetch tác giả
    with django_assert_num_queries(3):
        response = client.get(URL)
    assert len(response.json()["results"]) == 5


def test_book_list_query_count_independent_of_size(client):
    _make_books(2)
    with CaptureQueriesContext(connection) as few:
        client.get(URL)

    _make_books(10)
    with CaptureQueriesContext(connection) as many:
        response = client.get(URL)

    assert len(response.json()["results"]) == 12
    assert len(many) == len(few)


def test_book_list_query_count_with_filters(client, django_assert_num_queries):
    _make_books(4)
    with django_assert_num_queries(3):
        client.get(URL, {"q": "sach", "in_stock": "true", "ordering": "-price"})
