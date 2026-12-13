"""API quản trị thể loại, tác giả, nhà xuất bản (03-api.md mục 10.1; UC19–UC21)."""

import pytest

from accounts.factories import UserFactory
from accounts.models import UserPreferredCategory
from catalog.factories import AuthorFactory, BookFactory, CategoryFactory, PublisherFactory
from catalog.models import Author, Category, Publisher

pytestmark = pytest.mark.django_db


KINDS = {
    "categories": (Category, CategoryFactory),
    "authors": (Author, AuthorFactory),
    "publishers": (Publisher, PublisherFactory),
}


def attach(kind, obj, **book_kwargs):
    """Tạo sách liên kết với mục `obj` của loại `kind`."""
    if kind == "categories":
        return BookFactory(categories=[obj], **book_kwargs)
    if kind == "authors":
        return BookFactory(authors=[obj], **book_kwargs)
    return BookFactory(publisher=obj, **book_kwargs)


def list_url(kind):
    return f"/api/admin/{kind}"


def detail_url(kind, pk):
    return f"/api/admin/{kind}/{pk}"


def error_of(response):
    return response.json()["error"]


@pytest.fixture(params=list(KINDS))
def kind(request):
    return request.param


# ===== Danh sách =====


def test_list_sorted_without_accents_with_book_count(admin_client, kind):
    _, factory = KINDS[kind]
    tam = factory(name="Tâm lý")
    tuoi = factory(name="Tuổi trẻ")
    an = factory(name="Ấn tượng")
    attach(kind, tam)
    attach(kind, tam, is_active=False)  # sách bị ẩn vẫn được đếm

    data = admin_client.get(list_url(kind)).json()

    assert data["count"] == 3
    assert [row["id"] for row in data["results"]] == [an.id, tam.id, tuoi.id]
    counts = {row["id"]: row["book_count"] for row in data["results"]}
    assert counts == {an.id: 0, tam.id: 2, tuoi.id: 0}


def test_list_search_without_accents(admin_client, kind):
    _, factory = KINDS[kind]
    target = factory(name="Nguyễn Nhật Ánh")
    factory(name="Tô Hoài")
    rows = admin_client.get(list_url(kind), {"search": " nguyen  NHAT "}).json()["results"]
    assert [row["id"] for row in rows] == [target.id]


def test_list_is_paginated(admin_client, kind):
    _, factory = KINDS[kind]
    for _ in range(3):
        factory()
    data = admin_client.get(list_url(kind), {"page_size": 2}).json()
    assert data["count"] == 3
    assert len(data["results"]) == 2


def test_list_fields(admin_client):
    category = CategoryFactory(name="Văn học", slug="van-hoc", description="Mô tả")
    author = AuthorFactory(name="Tô Hoài", bio="Nhà văn")
    publisher = PublisherFactory(name="NXB Kim Đồng")
    assert admin_client.get(list_url("categories")).json()["results"] == [
        {
            "id": category.id,
            "name": "Văn học",
            "slug": "van-hoc",
            "description": "Mô tả",
            "book_count": 0,
        }
    ]
    assert admin_client.get(list_url("authors")).json()["results"] == [
        {"id": author.id, "name": "Tô Hoài", "bio": "Nhà văn", "book_count": 0}
    ]
    assert admin_client.get(list_url("publishers")).json()["results"] == [
        {"id": publisher.id, "name": "NXB Kim Đồng", "book_count": 0}
    ]


# ===== Thêm =====


def test_create(admin_client, kind):
    model, _ = KINDS[kind]
    response = admin_client.post(list_url(kind), {"name": "  Đời   sống "}, format="json")
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Đời sống"
    assert data["book_count"] == 0
    assert model.objects.get(pk=data["id"]).name == "Đời sống"


def test_create_category_slug(admin_client):
    first = admin_client.post(list_url("categories"), {"name": "Đời sống"}, format="json").json()
    # Tên khác nhưng slug trùng → thêm hậu tố
    second = admin_client.post(list_url("categories"), {"name": "Doi song"}, format="json").json()
    assert (first["slug"], second["slug"]) == ("doi-song", "doi-song-2")


def test_create_category_ignores_slug_from_client(admin_client):
    data = admin_client.post(
        list_url("categories"), {"name": "Lịch sử", "slug": "tu-dat"}, format="json"
    ).json()
    assert data["slug"] == "lich-su"


def test_create_author_and_category_optional_text(admin_client):
    author = admin_client.post(
        list_url("authors"), {"name": "Tô Hoài", "bio": "Nhà văn"}, format="json"
    ).json()
    category = admin_client.post(
        list_url("categories"), {"name": "Thiếu nhi", "description": "Sách cho trẻ"}, format="json"
    ).json()
    assert author["bio"] == "Nhà văn"
    assert category["description"] == "Sách cho trẻ"


@pytest.mark.parametrize("kind_name", ["categories", "publishers"])
def test_create_duplicate_name_case_insensitive(admin_client, kind_name):
    _, factory = KINDS[kind_name]
    factory(name="Văn học")
    response = admin_client.post(list_url(kind_name), {"name": "VĂN HỌC"}, format="json")
    assert response.status_code == 400
    assert error_of(response)["code"] == "VALIDATION_ERROR"
    assert error_of(response)["details"] == {"name": ["Tên này đã tồn tại."]}


def test_authors_may_share_names(admin_client):
    AuthorFactory(name="Nguyễn Văn A")
    response = admin_client.post(list_url("authors"), {"name": "Nguyễn Văn A"}, format="json")
    assert response.status_code == 201


@pytest.mark.parametrize(
    "kind_name, body",
    [
        ("categories", {}),
        ("categories", {"name": "  "}),
        ("categories", {"name": "a" * 101}),
        ("authors", {"name": "a" * 151}),
        ("authors", {"name": None}),
        ("publishers", {"name": "a" * 151}),
    ],
)
def test_create_invalid_name(admin_client, kind_name, body):
    response = admin_client.post(list_url(kind_name), body, format="json")
    assert response.status_code == 400
    assert "name" in error_of(response)["details"]


# ===== Sửa =====


def test_rename_notifies_active_books_only(
    admin_client, kind, content_changes, django_capture_on_commit_callbacks
):
    _, factory = KINDS[kind]
    obj, other = factory(name="Tên cũ"), factory()
    shown = attach(kind, obj)
    attach(kind, obj, is_active=False)
    attach(kind, other)

    with django_capture_on_commit_callbacks(execute=True):
        response = admin_client.patch(detail_url(kind, obj.id), {"name": "Tên mới"}, format="json")

    assert response.status_code == 200
    assert response.json()["name"] == "Tên mới"
    assert response.json()["book_count"] == 2
    assert content_changes == [shown.id]


def test_rename_to_same_name_does_not_notify(
    admin_client, kind, content_changes, django_capture_on_commit_callbacks
):
    _, factory = KINDS[kind]
    obj = factory(name="Giữ nguyên")
    attach(kind, obj)
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.patch(detail_url(kind, obj.id), {"name": " Giữ  nguyên "}, format="json")
    assert content_changes == []


def test_rename_category_keeps_slug(admin_client):
    category = CategoryFactory(name="Văn học", slug="van-hoc")
    data = admin_client.patch(
        detail_url("categories", category.id), {"name": "Văn học Việt Nam"}, format="json"
    ).json()
    assert data["slug"] == "van-hoc"


def test_change_description_or_bio_does_not_notify(
    admin_client, content_changes, django_capture_on_commit_callbacks
):
    category, author = CategoryFactory(), AuthorFactory()
    attach("categories", category)
    attach("authors", author)
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.patch(
            detail_url("categories", category.id), {"description": "Mới"}, format="json"
        )
        admin_client.patch(detail_url("authors", author.id), {"bio": "Mới"}, format="json")
    assert content_changes == []
    assert Category.objects.get(pk=category.pk).description == "Mới"


@pytest.mark.parametrize("kind_name", ["categories", "publishers"])
def test_rename_to_existing_name(admin_client, kind_name):
    _, factory = KINDS[kind_name]
    factory(name="Đã có")
    obj = factory(name="Khác")
    response = admin_client.patch(detail_url(kind_name, obj.id), {"name": "đã có"}, format="json")
    assert error_of(response)["details"] == {"name": ["Tên này đã tồn tại."]}


def test_rename_changing_only_case_is_allowed(admin_client):
    publisher = PublisherFactory(name="nxb trẻ")
    response = admin_client.patch(
        detail_url("publishers", publisher.id), {"name": "NXB Trẻ"}, format="json"
    )
    assert response.json()["name"] == "NXB Trẻ"


def test_patch_empty_body(admin_client, kind):
    _, factory = KINDS[kind]
    response = admin_client.patch(detail_url(kind, factory().id), {}, format="json")
    assert response.status_code == 400


def test_patch_unknown_404(admin_client, kind):
    response = admin_client.patch(detail_url(kind, 999999), {"name": "X"}, format="json")
    assert response.status_code == 404
    assert error_of(response)["code"] == "NOT_FOUND"


# ===== Xóa =====


def test_delete_unused(admin_client, kind):
    model, factory = KINDS[kind]
    obj = factory()
    response = admin_client.delete(detail_url(kind, obj.id))
    assert response.status_code == 204
    assert not model.objects.filter(pk=obj.pk).exists()


@pytest.mark.parametrize("is_active", [True, False])
def test_delete_in_use(admin_client, kind, is_active):
    model, factory = KINDS[kind]
    obj = factory()
    attach(kind, obj, is_active=is_active)
    attach(kind, obj, is_active=is_active)

    response = admin_client.delete(detail_url(kind, obj.id))

    assert response.status_code == 400
    assert error_of(response)["code"] == "IN_USE"
    assert error_of(response)["details"] == {"book_count": 2}
    assert model.objects.filter(pk=obj.pk).exists()


def test_delete_category_removes_preferences(admin_client):
    category = CategoryFactory()
    UserPreferredCategory.objects.create(user=UserFactory(), category=category)
    assert admin_client.delete(detail_url("categories", category.id)).status_code == 204
    assert not UserPreferredCategory.objects.exists()


def test_delete_unknown_404(admin_client, kind):
    assert admin_client.delete(detail_url(kind, 999999)).status_code == 404


def test_detail_get_not_allowed(admin_client, kind):
    _, factory = KINDS[kind]
    assert admin_client.get(detail_url(kind, factory().id)).status_code == 405
