"""API quản trị sách (03-api.md mục 10.1; BR12, UC18)."""

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from catalog import services
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Book, BookAuthor

pytestmark = pytest.mark.django_db

LIST_URL = "/api/admin/books"


def detail_url(book_id):
    return f"/api/admin/books/{book_id}"


@pytest.fixture
def refs():
    """Dữ liệu liên kết dùng chung: NXB, hai tác giả, hai thể loại."""
    return {
        "publisher": PublisherFactory(name="NXB Tổng hợp"),
        "authors": [AuthorFactory(name="Dale Carnegie"), AuthorFactory(name="Nguyễn Nhật Ánh")],
        "categories": [CategoryFactory(name="Kỹ năng sống"), CategoryFactory(name="Tâm lý")],
    }


def book_body(refs, **overrides):
    body = {
        "title": "Đắc Nhân Tâm",
        "description": "Cuốn sách về nghệ thuật giao tiếp và ứng xử.",
        "price": 86000,
        "stock": 24,
        "publisher_id": refs["publisher"].id,
        "author_ids": [a.id for a in refs["authors"]],
        "category_ids": [c.id for c in refs["categories"]],
        "publish_year": 2020,
        "pages": 320,
    }
    body.update(overrides)
    return body


def make_book(refs, **kwargs):
    kwargs.setdefault("publisher", refs["publisher"])
    kwargs.setdefault("authors", refs["authors"][:1])
    kwargs.setdefault("categories", refs["categories"][:1])
    return BookFactory(**kwargs)


def code_of(response):
    return response.json()["error"]["code"]


def author_ids_of(book):
    return list(
        BookAuthor.objects.filter(book=book)
        .order_by("position")
        .values_list("author_id", flat=True)
    )


# ===== Danh sách =====


def test_list_includes_hidden_books_newest_first(admin_client, refs):
    old = make_book(refs, title="Cũ", created_at=timezone.now() - timezone.timedelta(days=1))
    hidden = make_book(refs, title="Ẩn", is_active=False)

    data = admin_client.get(LIST_URL).json()

    assert data["count"] == 2
    assert [row["id"] for row in data["results"]] == [hidden.id, old.id]
    row = data["results"][0]
    assert row["is_active"] is False
    assert row["publisher"] == {"id": refs["publisher"].id, "name": "NXB Tổng hợp"}
    assert row["authors"] == [{"id": refs["authors"][0].id, "name": "Dale Carnegie"}]
    assert row["categories"][0]["name"] == "Kỹ năng sống"
    assert row["price"] == 86000
    assert "created_at" in row and "updated_at" in row


def test_list_filter_is_active(admin_client, refs):
    shown = make_book(refs)
    hidden = make_book(refs, is_active=False)

    active = admin_client.get(LIST_URL, {"is_active": "true"}).json()["results"]
    inactive = admin_client.get(LIST_URL, {"is_active": "false"}).json()["results"]

    assert [row["id"] for row in active] == [shown.id]
    assert [row["id"] for row in inactive] == [hidden.id]


def test_list_filter_low_stock_uses_setting(admin_client, refs, settings):
    settings.LOW_STOCK_THRESHOLD = 3
    low = make_book(refs, stock=3)
    empty = make_book(refs, stock=0)
    make_book(refs, stock=4)

    rows = admin_client.get(LIST_URL, {"low_stock": "true"}).json()["results"]
    everything = admin_client.get(LIST_URL, {"low_stock": "false"}).json()

    assert {row["id"] for row in rows} == {low.id, empty.id}
    assert everything["count"] == 3


def test_list_search_without_accents_on_title_and_author(admin_client, refs):
    by_title = make_book(refs, title="Đắc Nhân Tâm")
    by_author = make_book(refs, title="Mắt biếc", authors=[refs["authors"][1]])
    make_book(refs, title="Sách khác")

    title_rows = admin_client.get(LIST_URL, {"search": "  DAC   nhan "}).json()["results"]
    author_rows = admin_client.get(LIST_URL, {"search": "nguyen nhat"}).json()["results"]

    assert [row["id"] for row in title_rows] == [by_title.id]
    assert [row["id"] for row in author_rows] == [by_author.id]


def test_list_search_finds_hidden_books(admin_client, refs):
    hidden = make_book(refs, title="Sách đã ẩn", is_active=False)
    rows = admin_client.get(LIST_URL, {"search": "sach da an"}).json()["results"]
    assert [row["id"] for row in rows] == [hidden.id]


@pytest.mark.parametrize(
    "params, field",
    [
        ({"is_active": "abc"}, "is_active"),
        ({"is_active": "1"}, "is_active"),
        ({"low_stock": "yes"}, "low_stock"),
    ],
)
def test_list_invalid_params(admin_client, params, field):
    response = admin_client.get(LIST_URL, params)
    assert response.status_code == 400
    assert code_of(response) == "VALIDATION_ERROR"
    assert field in response.json()["error"]["details"]


def test_list_query_count_does_not_grow(admin_client, refs):
    def count_queries():
        with CaptureQueriesContext(connection) as ctx:
            assert admin_client.get(LIST_URL).status_code == 200
        return len(ctx)

    for _ in range(2):
        make_book(refs, authors=refs["authors"], categories=refs["categories"])
    few = count_queries()
    for _ in range(10):
        make_book(refs, authors=refs["authors"], categories=refs["categories"])
    many = count_queries()

    assert few == many


# ===== Chi tiết =====


def test_detail_has_all_fields_even_when_hidden(admin_client, refs):
    book = make_book(refs, is_active=False, publish_year=2019, pages=200, description="Mô tả")

    data = admin_client.get(detail_url(book.id)).json()

    assert data["id"] == book.id
    assert data["is_active"] is False
    assert data["description"] == "Mô tả"
    assert data["publish_year"] == 2019
    assert data["pages"] == 200
    assert data["slug"] == book.slug


def test_detail_unknown_book_404(admin_client):
    response = admin_client.get(detail_url(999999))
    assert response.status_code == 404
    assert code_of(response) == "NOT_FOUND"


# ===== Thêm sách =====


def test_create_book(admin_client, refs, content_changes, django_capture_on_commit_callbacks):
    second, first = refs["authors"][1], refs["authors"][0]
    body = book_body(refs, author_ids=[second.id, first.id], title="  Đắc   Nhân Tâm ")

    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.post(LIST_URL, body, format="json")

    assert response.status_code == 201
    data = response.json()
    book = Book.objects.get(pk=data["id"])
    assert data["title"] == book.title == "Đắc Nhân Tâm"
    assert data["slug"] == "dac-nhan-tam"
    # Tác giả giữ đúng thứ tự gửi lên
    assert [a["id"] for a in data["authors"]] == [second.id, first.id]
    assert author_ids_of(book) == [second.id, first.id]
    assert {c["id"] for c in data["categories"]} == {c.id for c in refs["categories"]}
    assert data["publisher"]["id"] == refs["publisher"].id
    assert (data["price"], data["stock"], data["publish_year"], data["pages"]) == (
        86000,
        24,
        2020,
        320,
    )
    assert data["is_active"] is True
    assert (data["sold_count"], data["rating_count"], data["avg_rating"]) == (0, 0, 0.0)
    assert data["cover_image"] is None
    assert content_changes == [book.id]


def test_created_book_is_visible_to_customers(admin_client, client, refs):
    response = admin_client.post(LIST_URL, book_body(refs), format="json")
    assert client.get("/api/books/dac-nhan-tam").status_code == 200
    assert client.get("/api/books").json()["results"][0]["id"] == response.json()["id"]


def test_create_same_title_gets_new_slug(admin_client, refs):
    first = admin_client.post(LIST_URL, book_body(refs), format="json").json()
    second = admin_client.post(LIST_URL, book_body(refs), format="json").json()
    assert (first["slug"], second["slug"]) == ("dac-nhan-tam", "dac-nhan-tam-2")


def test_create_hidden_book(admin_client, client, refs):
    response = admin_client.post(LIST_URL, book_body(refs, is_active=False), format="json")
    assert response.json()["is_active"] is False
    assert client.get("/api/books").json()["count"] == 0


def test_create_optional_fields_can_be_omitted(admin_client, refs):
    body = book_body(refs)
    del body["publish_year"], body["pages"]
    data = admin_client.post(LIST_URL, body, format="json").json()
    assert (data["publish_year"], data["pages"]) == (None, None)


def test_create_ignores_read_only_fields(admin_client, refs):
    body = book_body(refs, slug="slug-tu-dat", sold_count=99, avg_rating=5, cover_image="x.jpg")
    data = admin_client.post(LIST_URL, body, format="json").json()
    assert data["slug"] == "dac-nhan-tam"
    assert (data["sold_count"], data["avg_rating"], data["cover_image"]) == (0, 0.0, None)


REQUIRED_FIELDS = [
    "title",
    "description",
    "price",
    "stock",
    "publisher_id",
    "author_ids",
    "category_ids",
]


@pytest.mark.parametrize("field", REQUIRED_FIELDS)
def test_create_missing_required_field(admin_client, refs, field, content_changes):
    body = book_body(refs)
    del body[field]
    response = admin_client.post(LIST_URL, body, format="json")
    assert response.status_code == 400
    assert field in response.json()["error"]["details"]
    assert Book.objects.count() == 0
    assert content_changes == []


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"title": "   "}, "title"),
        ({"title": "a" * 256}, "title"),
        ({"description": ""}, "description"),
        ({"price": -1}, "price"),
        ({"price": 1.5}, "price"),
        ({"price": "abc"}, "price"),
        ({"stock": -1}, "stock"),
        ({"stock": 1.5}, "stock"),
        ({"stock": True}, "stock"),
        ({"publisher_id": 999999}, "publisher_id"),
        ({"publisher_id": "abc"}, "publisher_id"),
        ({"author_ids": []}, "author_ids"),
        ({"author_ids": "1"}, "author_ids"),
        ({"category_ids": []}, "category_ids"),
        ({"publish_year": 0}, "publish_year"),
        ({"publish_year": 10000}, "publish_year"),
        ({"pages": 0}, "pages"),
    ],
)
def test_create_invalid_data(admin_client, refs, overrides, field):
    response = admin_client.post(LIST_URL, book_body(refs, **overrides), format="json")
    assert response.status_code == 400
    assert code_of(response) == "VALIDATION_ERROR"
    assert field in response.json()["error"]["details"]
    assert Book.objects.count() == 0


def test_create_unknown_author_and_category_ids_are_listed(admin_client, refs):
    body = book_body(refs, author_ids=[refs["authors"][0].id, 999998, 999999], category_ids=[777])
    details = admin_client.post(LIST_URL, body, format="json").json()["error"]["details"]
    assert details["author_ids"] == ["Tác giả không tồn tại: 999998, 999999."]
    assert details["category_ids"] == ["Thể loại không tồn tại: 777."]


def test_create_duplicate_ids_are_merged(admin_client, refs):
    a = refs["authors"][0]
    data = admin_client.post(LIST_URL, book_body(refs, author_ids=[a.id, a.id]), format="json")
    assert [x["id"] for x in data.json()["authors"]] == [a.id]


# ===== Sửa sách =====


def patch(admin_client, book, body, capture):
    with capture(execute=True):
        return admin_client.patch(detail_url(book.id), body, format="json")


def updated_at_of(book):
    return Book.objects.values_list("updated_at", flat=True).get(pk=book.pk)


def test_patch_price_and_stock_is_not_content_change(
    admin_client, refs, content_changes, django_capture_on_commit_callbacks
):
    book = make_book(refs, price=50000, stock=3, publish_year=2000, pages=100)
    before = updated_at_of(book)

    response = patch(
        admin_client,
        book,
        {"price": 60000, "stock": 7, "publish_year": 2001, "pages": 120},
        django_capture_on_commit_callbacks,
    )

    assert response.status_code == 200
    data = response.json()
    assert (data["price"], data["stock"], data["publish_year"], data["pages"]) == (
        60000,
        7,
        2001,
        120,
    )
    assert content_changes == []
    assert updated_at_of(book) == before


@pytest.mark.parametrize("field", ["title", "description", "publisher_id"])
def test_patch_content_field_notifies(
    admin_client, refs, content_changes, django_capture_on_commit_callbacks, field
):
    book = make_book(refs)
    before = updated_at_of(book)
    values = {
        "title": "Tên mới",
        "description": "Mô tả mới",
        "publisher_id": PublisherFactory().id,
    }

    response = patch(admin_client, book, {field: values[field]}, django_capture_on_commit_callbacks)

    assert response.status_code == 200
    assert content_changes == [book.id]
    assert updated_at_of(book) > before


def test_patch_title_keeps_slug(admin_client, refs, django_capture_on_commit_callbacks):
    book = make_book(refs, title="Tên cũ", slug="ten-cu")
    data = patch(admin_client, book, {"title": "Tên mới"}, django_capture_on_commit_callbacks)
    assert data.json()["title"] == "Tên mới"
    assert data.json()["slug"] == "ten-cu"


def test_patch_author_order_is_content_change(
    admin_client, refs, content_changes, django_capture_on_commit_callbacks
):
    first, second = refs["authors"]
    book = make_book(refs, authors=[])
    BookAuthor.objects.create(book=book, author=first, position=0)
    BookAuthor.objects.create(book=book, author=second, position=1)

    body = {"author_ids": [second.id, first.id]}
    response = patch(admin_client, book, body, django_capture_on_commit_callbacks)

    assert [a["id"] for a in response.json()["authors"]] == [second.id, first.id]
    assert author_ids_of(book) == [second.id, first.id]
    assert content_changes == [book.id]


def positions_of(book):
    return list(
        BookAuthor.objects.filter(book=book).order_by("position").values_list("position", flat=True)
    )


def test_create_three_authors_keeps_order_not_name_or_id(
    admin_client, refs, django_capture_on_commit_callbacks
):
    a, b = refs["authors"]
    c = AuthorFactory(name="Ân Tác Giả")
    body = book_body(refs, author_ids=[c.id, a.id, b.id])
    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.post(LIST_URL, body, format="json")

    book = Book.objects.get(pk=response.json()["id"])
    assert [x["id"] for x in response.json()["authors"]] == [c.id, a.id, b.id]
    assert author_ids_of(book) == [c.id, a.id, b.id]
    assert positions_of(book) == [0, 1, 2]
    # Trang khách hàng cũng theo thứ tự đó
    detail = admin_client.get(f"/api/books/{book.slug}").json()
    assert [x["id"] for x in detail["authors"]] == [c.id, a.id, b.id]


def test_patch_other_field_keeps_author_order(
    admin_client, refs, content_changes, django_capture_on_commit_callbacks
):
    first, second = refs["authors"]
    book = make_book(refs, authors=[second, first])
    links_before = list(BookAuthor.objects.filter(book=book).values_list("id", flat=True))

    response = patch(admin_client, book, {"price": 99000}, django_capture_on_commit_callbacks)

    assert [a["id"] for a in response.json()["authors"]] == [second.id, first.id]
    # Không ghi lại bảng nối khi không gửi author_ids
    assert list(BookAuthor.objects.filter(book=book).values_list("id", flat=True)) == links_before
    assert content_changes == []


def test_patch_rotate_three_authors(admin_client, refs, django_capture_on_commit_callbacks):
    a, b = refs["authors"]
    c = AuthorFactory(name="Ân Tác Giả")
    book = make_book(refs, authors=[a, b, c])

    response = patch(
        admin_client, book, {"author_ids": [c.id, a.id, b.id]}, django_capture_on_commit_callbacks
    )

    assert response.status_code == 200
    assert [x["id"] for x in response.json()["authors"]] == [c.id, a.id, b.id]
    assert author_ids_of(book) == [c.id, a.id, b.id]
    assert positions_of(book) == [0, 1, 2]


def test_patch_categories(admin_client, refs, content_changes, django_capture_on_commit_callbacks):
    first, second = refs["categories"]
    book = make_book(refs, categories=[first])

    response = patch(
        admin_client, book, {"category_ids": [second.id]}, django_capture_on_commit_callbacks
    )

    assert [c["id"] for c in response.json()["categories"]] == [second.id]
    assert content_changes == [book.id]


def test_patch_same_values_changes_nothing(
    admin_client, refs, content_changes, django_capture_on_commit_callbacks
):
    book = make_book(refs, authors=refs["authors"], categories=refs["categories"])
    before = updated_at_of(book)
    body = {
        "title": book.title,
        "description": book.description,
        "publisher_id": refs["publisher"].id,
        "author_ids": [a.id for a in refs["authors"]],
        # Thể loại không có thứ tự: gửi khác thứ tự vẫn coi như không đổi
        "category_ids": [c.id for c in reversed(refs["categories"])],
        "is_active": True,
        "price": int(book.price),
    }

    response = patch(admin_client, book, body, django_capture_on_commit_callbacks)

    assert response.status_code == 200
    assert content_changes == []
    assert updated_at_of(book) == before


def test_hide_and_show_book(
    admin_client, client, refs, content_changes, django_capture_on_commit_callbacks
):
    book = make_book(refs)

    hidden = patch(admin_client, book, {"is_active": False}, django_capture_on_commit_callbacks)
    assert hidden.json()["is_active"] is False
    assert client.get(f"/api/books/{book.slug}").status_code == 404
    assert client.get("/api/books").json()["count"] == 0

    shown = patch(admin_client, book, {"is_active": True}, django_capture_on_commit_callbacks)
    assert shown.json()["is_active"] is True
    assert client.get(f"/api/books/{book.slug}").status_code == 200
    assert content_changes == [book.id, book.id]


def test_patch_without_stock_keeps_current_stock(admin_client, refs):
    book = make_book(refs, stock=10)
    # Tồn kho đổi sau khi quản trị viên mở form (ví dụ có đơn mới): không gửi stock thì giữ
    Book.objects.filter(pk=book.pk).update(stock=8)

    admin_client.patch(detail_url(book.id), {"title": "Tên mới"}, format="json")

    assert Book.objects.get(pk=book.pk).stock == 8


def test_patch_does_not_touch_computed_fields(admin_client, refs):
    book = make_book(refs)
    Book.objects.filter(pk=book.pk).update(sold_count=5, avg_rating=4.5, rating_count=2)

    admin_client.patch(
        detail_url(book.id), {"title": "Mới", "sold_count": 0, "avg_rating": 1}, format="json"
    )

    book.refresh_from_db()
    assert (book.sold_count, float(book.avg_rating), book.rating_count) == (5, 4.5, 2)


def test_patch_empty_body(admin_client, refs):
    book = make_book(refs)
    response = admin_client.patch(detail_url(book.id), {}, format="json")
    assert response.status_code == 400
    assert "non_field_errors" in response.json()["error"]["details"]


def test_patch_invalid_data_changes_nothing(admin_client, refs, content_changes):
    book = make_book(refs, title="Tên cũ")
    response = admin_client.patch(
        detail_url(book.id), {"title": "Tên mới", "stock": -1}, format="json"
    )
    assert response.status_code == 400
    assert Book.objects.get(pk=book.pk).title == "Tên cũ"
    assert content_changes == []


def test_patch_unknown_book_404(admin_client):
    response = admin_client.patch(detail_url(999999), {"title": "X"}, format="json")
    assert response.status_code == 404


def test_content_change_not_notified_on_rollback(
    refs, content_changes, django_capture_on_commit_callbacks
):
    book = make_book(refs)
    with django_capture_on_commit_callbacks(execute=True):
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                services.update_book(book.id, {"title": "Mới"})
                raise RuntimeError
    assert content_changes == []
    assert Book.objects.get(pk=book.pk).title != "Mới"


# ===== Không có API xóa sách (BR12) =====


@pytest.mark.parametrize("method", ["delete", "put"])
def test_no_delete_or_put(admin_client, refs, method):
    book = make_book(refs)
    response = getattr(admin_client, method)(detail_url(book.id))
    assert response.status_code == 405
    assert code_of(response) == "METHOD_NOT_ALLOWED"
    assert Book.objects.filter(pk=book.pk).exists()


def test_no_delete_on_list(admin_client):
    assert admin_client.delete(LIST_URL).status_code == 405
