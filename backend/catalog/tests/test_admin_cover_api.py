"""Tải ảnh bìa (03-api.md mục 10.1): kiểm tra định dạng thật, 2 MB, tên file, xóa ảnh cũ."""

import io
import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from PIL import Image

from catalog import services
from catalog.factories import BookFactory
from catalog.models import Book

pytestmark = pytest.mark.django_db


def cover_url(book_id):
    return f"/api/admin/books/{book_id}/cover"


def image_bytes(fmt="JPEG", size=(20, 30), mode="RGB"):
    buffer = io.BytesIO()
    Image.new(mode, size, color=1 if mode == "1" else (200, 30, 30)).save(buffer, format=fmt)
    return buffer.getvalue()


def upload(client, book, content, name="cover.jpg", content_type="image/jpeg"):
    file = SimpleUploadedFile(name, content, content_type=content_type)
    return client.post(cover_url(book.id), {"file": file}, format="multipart")


def covers_in(media_root):
    folder = media_root / "covers"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def error_of(response):
    return response.json()["error"]


@pytest.mark.parametrize("fmt, extension", [("JPEG", "jpg"), ("PNG", "png"), ("WEBP", "webp")])
def test_upload_valid_formats(admin_client, media_root, fmt, extension):
    book = BookFactory()

    response = upload(admin_client, book, image_bytes(fmt))

    assert response.status_code == 200
    cover = response.json()["cover_image"]
    assert re.fullmatch(rf"/media/covers/{book.id}-[0-9a-f]{{32}}\.{extension}", cover)
    assert (media_root / cover.removeprefix("/media/")).is_file()
    book.refresh_from_db()
    assert book.cover_image.name == cover.removeprefix("/media/")


def test_extension_follows_real_format_not_file_name(admin_client, media_root):
    book = BookFactory()
    response = upload(admin_client, book, image_bytes("PNG"), name="anh.jpg")
    assert response.json()["cover_image"].endswith(".png")


def test_customer_sees_new_cover(admin_client, client, media_root):
    book = BookFactory()
    cover = upload(admin_client, book, image_bytes()).json()["cover_image"]
    assert client.get(f"/api/books/{book.slug}").json()["cover_image"] == cover


def test_each_upload_gets_unique_name(admin_client, media_root):
    first, second = BookFactory(), BookFactory()
    names = {
        upload(admin_client, first, image_bytes()).json()["cover_image"],
        upload(admin_client, second, image_bytes()).json()["cover_image"],
        upload(admin_client, second, image_bytes()).json()["cover_image"],
    }
    assert len(names) == 3


@pytest.mark.parametrize(
    "content, name, content_type",
    [
        (b"day khong phai anh", "cover.jpg", "image/jpeg"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "cover.png", "image/png"),
        (b"%PDF-1.4 gia mao", "cover.webp", "image/webp"),
    ],
)
def test_fake_image_rejected(admin_client, media_root, content, name, content_type):
    book = BookFactory()

    response = upload(admin_client, book, content, name=name, content_type=content_type)

    assert response.status_code == 400
    assert error_of(response)["code"] == "INVALID_FILE"
    assert error_of(response)["details"]["file"] == ["Tệp không phải ảnh hợp lệ."]
    assert covers_in(media_root) == []
    book.refresh_from_db()
    assert not book.cover_image


@pytest.mark.parametrize("fmt", ["GIF", "BMP"])
def test_other_real_formats_rejected(admin_client, media_root, fmt):
    response = upload(admin_client, BookFactory(), image_bytes(fmt), name="cover.jpg")
    assert error_of(response)["code"] == "INVALID_FILE"
    assert error_of(response)["details"]["file"] == [
        "Ảnh bìa phải có định dạng JPG, PNG hoặc WebP."
    ]
    assert covers_in(media_root) == []


def test_truncated_image_rejected(admin_client, media_root):
    content = image_bytes("JPEG", size=(300, 300))
    response = upload(admin_client, BookFactory(), content[: len(content) // 2])
    assert error_of(response)["code"] == "INVALID_FILE"
    assert covers_in(media_root) == []


def test_file_over_2mb_rejected(admin_client, media_root):
    content = image_bytes("PNG")
    # Ảnh thật nhưng thêm dữ liệu thừa cho vượt 2 MB
    content += b"\0" * (services.COVER_MAX_BYTES + 1 - len(content))
    response = upload(admin_client, BookFactory(), content, name="cover.png")
    assert error_of(response)["code"] == "INVALID_FILE"
    assert error_of(response)["details"]["file"] == ["Ảnh bìa tối đa 2 MB."]
    assert covers_in(media_root) == []


def test_file_of_exactly_2mb_is_allowed(admin_client, media_root):
    content = image_bytes("PNG")
    content += b"\0" * (services.COVER_MAX_BYTES - len(content))
    response = upload(admin_client, BookFactory(), content, name="cover.png")
    assert response.status_code == 200


def test_too_many_pixels_rejected(admin_client, media_root):
    # Ảnh 1 bit, nén rất nhỏ nhưng giải nén ra 30 triệu điểm ảnh
    content = image_bytes("PNG", size=(6000, 5000), mode="1")
    assert len(content) < services.COVER_MAX_BYTES
    response = upload(admin_client, BookFactory(), content, name="cover.png")
    assert error_of(response)["details"]["file"] == ["Kích thước ảnh bìa quá lớn."]


def test_old_cover_is_deleted(admin_client, media_root, django_capture_on_commit_callbacks):
    book = BookFactory()
    with django_capture_on_commit_callbacks(execute=True):
        first = upload(admin_client, book, image_bytes()).json()["cover_image"]
    with django_capture_on_commit_callbacks(execute=True):
        second = upload(admin_client, book, image_bytes("PNG")).json()["cover_image"]

    assert covers_in(media_root) == [second.rsplit("/", 1)[1]]
    assert not (media_root / first.removeprefix("/media/")).exists()


def test_old_cover_shared_with_other_book_is_kept(
    admin_client, media_root, django_capture_on_commit_callbacks
):
    shared = "covers/dung-chung.jpg"
    (media_root / "covers").mkdir()
    (media_root / shared).write_bytes(image_bytes())
    book, other = BookFactory(cover_image=shared), BookFactory(cover_image=shared)

    with django_capture_on_commit_callbacks(execute=True):
        upload(admin_client, book, image_bytes())

    assert (media_root / shared).exists()
    other.refresh_from_db()
    assert other.cover_image.name == shared


def test_old_cover_outside_covers_folder_is_not_deleted(
    admin_client, media_root, django_capture_on_commit_callbacks
):
    (media_root / "khac.jpg").write_bytes(image_bytes())
    book = BookFactory(cover_image="khac.jpg")

    with django_capture_on_commit_callbacks(execute=True):
        upload(admin_client, book, image_bytes())

    assert (media_root / "khac.jpg").exists()


def test_cover_is_not_content_change(
    admin_client, media_root, content_changes, django_capture_on_commit_callbacks
):
    book = BookFactory()
    before = Book.objects.values_list("updated_at", flat=True).get(pk=book.pk)

    with django_capture_on_commit_callbacks(execute=True):
        upload(admin_client, book, image_bytes())

    assert content_changes == []
    assert Book.objects.values_list("updated_at", flat=True).get(pk=book.pk) == before


def test_new_file_removed_when_db_write_fails(admin_client, media_root, monkeypatch):
    book = BookFactory()

    def fail(*args, **kwargs):
        raise DatabaseError("lỗi giả lập")

    monkeypatch.setattr(Book.objects, "select_for_update", fail)
    with pytest.raises(DatabaseError):
        services.set_book_cover(book.id, SimpleUploadedFile("a.jpg", image_bytes()))

    assert covers_in(media_root) == []


def test_missing_file(admin_client, media_root):
    response = admin_client.post(cover_url(BookFactory().id), {}, format="multipart")
    assert response.status_code == 400
    assert error_of(response)["code"] == "VALIDATION_ERROR"
    assert "file" in error_of(response)["details"]


def test_json_body_is_unsupported(admin_client, media_root):
    response = admin_client.post(cover_url(BookFactory().id), {"file": "x"}, format="json")
    assert response.status_code == 415
    assert error_of(response)["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_unknown_book_404_and_no_file_saved(admin_client, media_root):
    file = SimpleUploadedFile("a.jpg", image_bytes(), content_type="image/jpeg")
    response = admin_client.post(cover_url(999999), {"file": file}, format="multipart")
    assert response.status_code == 404
    assert covers_in(media_root) == []


def test_hidden_book_can_get_cover(admin_client, media_root):
    book = BookFactory(is_active=False)
    assert upload(admin_client, book, image_bytes()).status_code == 200
