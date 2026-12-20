"""Lệnh import_covers: ghép ảnh theo slug, chỉ gán sách chưa có ảnh, --force, --dry-run, lỗi."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from PIL import Image

from catalog.factories import BookFactory
from catalog.services import COVER_MAX_BYTES

pytestmark = pytest.mark.django_db


def write_image(path, fmt="JPEG", size=(20, 30)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (200, 30, 30)).save(path, format=fmt)
    return path


@pytest.fixture
def covers_dir(tmp_path):
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


def run(covers_dir, *args) -> str:
    out = StringIO()
    call_command("import_covers", "--dir", str(covers_dir), *args, stdout=out)
    return out.getvalue()


def stored_covers(media_root):
    folder = media_root / "covers"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_assigns_cover_to_book_without_cover(media_root, covers_dir):
    book = BookFactory(slug="dac-nhan-tam")
    write_image(covers_dir / "dac-nhan-tam.jpg")

    out = run(covers_dir)

    book.refresh_from_db()
    # Lưu qua set_book_cover: tên covers/<id>-<uuid>.<đuôi theo định dạng thật>
    assert book.cover_image.name.startswith(f"covers/{book.id}-")
    assert book.cover_image.name.endswith(".jpg")
    assert (media_root / book.cover_image.name).is_file()
    assert "1 gán, 0 bỏ qua" in out


@pytest.mark.parametrize(
    "fmt, name, extension", [("PNG", "a.png", "png"), ("WEBP", "a.webp", "webp")]
)
def test_accepts_png_and_webp(media_root, covers_dir, fmt, name, extension):
    book = BookFactory(slug="a")
    write_image(covers_dir / name, fmt=fmt)

    run(covers_dir)

    book.refresh_from_db()
    assert book.cover_image.name.endswith(f".{extension}")


def test_dry_run_writes_nothing(media_root, covers_dir):
    book = BookFactory(slug="a")
    write_image(covers_dir / "a.jpg")
    (covers_dir / "b.jpg").write_bytes(b"khong phai anh")
    BookFactory(slug="b")

    out = run(covers_dir, "--dry-run")

    book.refresh_from_db()
    assert not book.cover_image
    assert stored_covers(media_root) == []
    # Vẫn kiểm tra ảnh để báo lỗi trước
    assert "chạy thử" in out
    assert "1 sẽ gán" in out
    assert "1 lỗi" in out


def test_skips_book_that_already_has_cover(media_root, covers_dir):
    book = BookFactory(slug="a", cover_image="covers/anh-cu.jpg")
    write_image(covers_dir / "a.jpg")

    out = run(covers_dir)

    book.refresh_from_db()
    assert book.cover_image.name == "covers/anh-cu.jpg"
    assert "0 gán, 1 bỏ qua" in out


def test_force_replaces_and_deletes_old_cover(
    media_root, covers_dir, django_capture_on_commit_callbacks
):
    book = BookFactory(slug="a")
    write_image(covers_dir / "a.jpg")
    with django_capture_on_commit_callbacks(execute=True):
        run(covers_dir)
    book.refresh_from_db()
    old_name = book.cover_image.name

    with django_capture_on_commit_callbacks(execute=True):
        out = run(covers_dir, "--force")

    book.refresh_from_db()
    assert book.cover_image.name != old_name
    assert stored_covers(media_root) == [book.cover_image.name.removeprefix("covers/")]
    assert "1 gán" in out


def test_hidden_book_also_gets_cover(media_root, covers_dir):
    book = BookFactory(slug="a", is_active=False)
    write_image(covers_dir / "a.jpg")

    run(covers_dir)

    book.refresh_from_db()
    assert book.cover_image


def test_unknown_slug_is_reported(media_root, covers_dir):
    write_image(covers_dir / "khong-co-sach.jpg")

    out = run(covers_dir)

    assert "Không tìm thấy sách có slug - khong-co-sach.jpg" in out
    assert "1 không tìm thấy sách" in out
    assert stored_covers(media_root) == []


@pytest.mark.parametrize(
    "content, message",
    [
        (b"khong phai anh", "Tệp không phải ảnh hợp lệ."),
        (b"\0" * (COVER_MAX_BYTES + 1), "Ảnh bìa tối đa 2 MB."),
    ],
)
def test_invalid_file_is_error(media_root, covers_dir, content, message):
    book = BookFactory(slug="a")
    (covers_dir / "a.jpg").write_bytes(content)

    out = run(covers_dir)

    book.refresh_from_db()
    assert not book.cover_image
    assert f"Lỗi - a.jpg: {message}" in out
    assert "1 lỗi" in out
    assert stored_covers(media_root) == []


def test_unsupported_format_is_error(media_root, covers_dir):
    # Đuôi .jpg nhưng nội dung là GIF: kiểm tra theo nội dung thật như API quản trị
    BookFactory(slug="a")
    write_image(covers_dir / "a.jpg", fmt="GIF")

    out = run(covers_dir)

    assert "JPG, PNG hoặc WebP" in out


def test_duplicate_files_for_one_slug_are_errors(media_root, covers_dir):
    book = BookFactory(slug="a")
    write_image(covers_dir / "a.jpg")
    write_image(covers_dir / "a.png", fmt="PNG")

    out = run(covers_dir)

    book.refresh_from_db()
    assert not book.cover_image
    assert "nhiều file cùng slug 'a'" in out


def test_ignores_non_image_files(media_root, covers_dir):
    (covers_dir / ".gitkeep").write_text("")
    (covers_dir / "ghi-chu.txt").write_text("x")

    out = run(covers_dir)

    assert "0 gán, 0 bỏ qua (sách đã có ảnh), 0 không tìm thấy sách, 0 lỗi" in out


def test_missing_directory_fails(media_root, tmp_path):
    with pytest.raises(CommandError, match="Không tìm thấy thư mục ảnh bìa"):
        run(tmp_path / "khong-co")
