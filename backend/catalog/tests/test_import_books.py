"""Test lệnh import_books bằng file CSV tạm, không phụ thuộc data/books.csv."""

import csv

import pytest
from django.core.management import CommandError, call_command

from catalog.models import Author, Book, BookAuthor, Category, Publisher
from catalog.services import import_books_from_csv

pytestmark = pytest.mark.django_db

HEADER = [
    "title",
    "authors",
    "categories",
    "publisher",
    "publish_year",
    "pages",
    "price",
    "stock",
    "description",
    "cover_image",
]
LONG_DESCRIPTION = " ".join(["Mô tả sách đủ dài cho TF-IDF."] * 10)


def make_row(**overrides):
    row = {
        "title": "Đắc Nhân Tâm",
        "authors": "Dale Carnegie",
        "categories": "Kỹ năng sống;Tâm lý học",
        "publisher": "NXB Tổng hợp TP.HCM",
        "publish_year": "2021",
        "pages": "320",
        "price": "86000",
        "stock": "50",
        "description": LONG_DESCRIPTION,
        "cover_image": "",
    }
    row.update(overrides)
    return row


@pytest.fixture
def media_root(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def write_csv(tmp_path):
    def _write(rows, header=HEADER, encoding="utf-8"):
        path = tmp_path / "books.csv"
        with path.open("w", encoding=encoding, newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return path

    return _write


def test_import_creates_books_and_related(write_csv, media_root):
    path = write_csv(
        [
            make_row(),
            make_row(
                title="Tuổi Trẻ Đáng Giá Bao Nhiêu",
                authors="Rosie Nguyễn",
                categories="Kỹ năng sống",
                publisher="NXB Hội Nhà Văn",
                publish_year="",
                pages="",
            ),
        ]
    )
    result = import_books_from_csv(path)

    assert (result.created, result.updated, result.errors) == (2, 0, [])
    book = Book.objects.get(title="Đắc Nhân Tâm")
    assert book.slug == "dac-nhan-tam"
    assert book.price == 86000
    assert book.stock == 50
    assert book.publish_year == 2021
    assert book.pages == 320
    assert book.publisher.name == "NXB Tổng hợp TP.HCM"
    assert [a.name for a in book.authors.all()] == ["Dale Carnegie"]
    assert {c.name for c in book.categories.all()} == {"Kỹ năng sống", "Tâm lý học"}
    assert not book.cover_image

    other = Book.objects.get(slug="tuoi-tre-dang-gia-bao-nhieu")
    assert other.publish_year is None
    assert other.pages is None
    # Thể loại dùng chung không bị tạo trùng
    assert Category.objects.count() == 2
    assert Category.objects.get(name="Kỹ năng sống").slug == "ky-nang-song"


def test_import_multiple_authors(write_csv, media_root):
    path = write_csv([make_row(title="Sách chung", authors="Tác giả A; Tác giả B ;")])
    import_books_from_csv(path)
    book = Book.objects.get()
    assert author_names(book) == ["Tác giả A", "Tác giả B"]


def author_names(book):
    return [link.author.name for link in BookAuthor.objects.filter(book=book).order_by("position")]


def test_import_keeps_csv_author_order(write_csv, media_root):
    # Tác giả đã có sẵn với id ngược thứ tự CSV; thứ tự lưu theo CSV, không theo tên hay id
    Author.objects.create(name="Bùi Văn A")
    Author.objects.create(name="Trần Thị Z")
    path = write_csv([make_row(title="Sách chung", authors="Trần Thị Z;Bùi Văn A")])
    import_books_from_csv(path)

    book = Book.objects.get()
    assert author_names(book) == ["Trần Thị Z", "Bùi Văn A"]
    assert list(
        BookAuthor.objects.filter(book=book).order_by("position").values_list("position", flat=True)
    ) == [0, 1]


def test_reimport_with_update_changes_author_order(write_csv, media_root):
    import_books_from_csv(write_csv([make_row(title="Sách chung", authors="Tác giả A;Tác giả B")]))
    result = import_books_from_csv(
        write_csv([make_row(title="Sách chung", authors="Tác giả A;Tác giả B;Tác giả C")]),
        update=True,
    )
    assert (result.created, result.updated) == (0, 1)
    assert author_names(Book.objects.get()) == ["Tác giả A", "Tác giả B", "Tác giả C"]


def admin_edit(book, **fields):
    """Mô phỏng quản trị viên sửa sách sau khi nhập."""
    for name, value in fields.items():
        setattr(book, name, value)
    book.save()
    book.refresh_from_db()
    return book


def test_reimport_keeps_existing_books_unchanged(write_csv, media_root):
    import_books_from_csv(write_csv([make_row()]))
    book = admin_edit(
        Book.objects.get(), price=120000, stock=3, cover_image="covers/admin.jpg", is_active=False
    )
    updated_at = book.updated_at

    path = write_csv(
        [
            make_row(price="99000", stock="7", categories="Tâm lý học", description="Mô tả mới."),
            make_row(title="Sách mới", authors="Tác giả mới"),
        ]
    )
    result = import_books_from_csv(path)

    assert (result.created, result.updated, result.skipped) == (1, 0, 1)
    book.refresh_from_db()
    assert (book.price, book.stock, book.cover_image.name) == (120000, 3, "covers/admin.jpg")
    assert book.is_active is False
    assert book.description == LONG_DESCRIPTION
    assert {c.name for c in book.categories.all()} == {"Kỹ năng sống", "Tâm lý học"}
    assert book.updated_at == updated_at
    assert Book.objects.filter(title="Sách mới").exists()


def test_reimport_with_update_changes_content_only(write_csv, media_root, tmp_path):
    import_books_from_csv(write_csv([make_row()]))
    book = admin_edit(
        Book.objects.get(), price=120000, stock=3, cover_image="covers/admin.jpg", is_active=False
    )
    slug = book.slug
    covers = tmp_path / "covers"
    covers.mkdir()
    (covers / "csv.jpg").write_bytes(b"anh")

    new_description = LONG_DESCRIPTION + " Bản cập nhật."
    path = write_csv(
        [
            make_row(
                price="99000",
                stock="7",
                categories="Tâm lý học",
                publisher="NXB Trẻ",
                pages="400",
                description=new_description,
                cover_image="csv.jpg",
            )
        ]
    )
    with pytest.MonkeyPatch.context() as mp:
        notified = []
        mp.setattr(
            "catalog.services.notify_books_content_changed_on_commit",
            lambda ids: notified.append(list(ids)),
        )
        result = import_books_from_csv(path, update=True)

    assert (result.created, result.updated, result.skipped) == (0, 1, 0)
    book.refresh_from_db()
    assert book.slug == slug
    assert book.description == new_description
    assert book.publisher.name == "NXB Trẻ"
    assert book.pages == 400
    assert [c.name for c in book.categories.all()] == ["Tâm lý học"]
    # Không bao giờ ghi đè giá, tồn kho, ảnh bìa, trạng thái bán
    assert (book.price, book.stock, book.cover_image.name) == (120000, 3, "covers/admin.jpg")
    assert book.is_active is False
    assert not (media_root / "covers" / "csv.jpg").exists()
    assert notified == [[book.id]]
    assert Author.objects.count() == 1


def test_reimport_with_update_unchanged_book_is_skipped(write_csv, media_root):
    path = write_csv([make_row()])
    import_books_from_csv(path)
    updated_at = Book.objects.get().updated_at

    result = import_books_from_csv(path, update=True)

    assert (result.created, result.updated, result.skipped) == (0, 0, 1)
    assert Book.objects.get().updated_at == updated_at
    assert Publisher.objects.count() == 1


def test_command_update_flag(write_csv, media_root, capsys):
    path = write_csv([make_row()])
    call_command("import_books", str(path))
    call_command("import_books", str(path), "--update")
    out = capsys.readouterr().out
    assert "1 sách đã có giữ nguyên" in out


def test_same_title_different_first_author_is_new_book(write_csv, media_root):
    path = write_csv([make_row(), make_row(authors="Tác giả khác")])
    result = import_books_from_csv(path)
    assert result.created == 2
    assert sorted(Book.objects.values_list("slug", flat=True)) == [
        "dac-nhan-tam",
        "dac-nhan-tam-2",
    ]


def test_invalid_rows_are_skipped_with_line_numbers(write_csv, media_root):
    path = write_csv(
        [
            make_row(title="Sách 1"),  # dòng 2: hợp lệ
            make_row(title="Sách 2", price="abc"),  # dòng 3
            make_row(title="Sách 3", stock="5.5"),  # dòng 4
            make_row(title=""),  # dòng 5
            make_row(title="Sách 5", authors=" ; "),  # dòng 6
            make_row(title="Sách 6", price="-1"),  # dòng 7
            make_row(title="Sách 7", publish_year="năm"),  # dòng 8
            make_row(title="Sách 8"),  # dòng 9: hợp lệ
        ]
    )
    result = import_books_from_csv(path)

    assert result.created == 2
    assert set(Book.objects.values_list("title", flat=True)) == {"Sách 1", "Sách 8"}
    assert [error.split(":")[0] for error in result.errors] == [
        "Dòng 3",
        "Dòng 4",
        "Dòng 5",
        "Dòng 6",
        "Dòng 7",
        "Dòng 8",
    ]
    assert "price" in result.errors[0]
    assert "stock" in result.errors[1]
    assert "title" in result.errors[2]


def test_line_numbers_with_multiline_description(write_csv, media_root):
    path = write_csv(
        [
            make_row(title="Sách 1", description="Dòng một\nDòng hai\nDòng ba"),  # dòng 2-4
            make_row(title="Sách 2", price="x"),  # dòng 5
        ]
    )
    result = import_books_from_csv(path)
    assert result.errors[0].startswith("Dòng 5:")
    assert Book.objects.get().description == "Dòng một\nDòng hai\nDòng ba"


def test_missing_required_header_column(write_csv, media_root):
    header = [column for column in HEADER if column != "price"]
    path = write_csv([make_row()], header=header)
    with pytest.raises(CommandError, match="price"):
        call_command("import_books", str(path))
    assert not Book.objects.exists()


def test_missing_file():
    with pytest.raises(CommandError):
        call_command("import_books", "/khong/ton/tai.csv")


def test_utf8_bom_is_accepted(write_csv, media_root):
    path = write_csv([make_row()], encoding="utf-8-sig")
    result = import_books_from_csv(path)
    assert result.created == 1


def test_cover_image_is_copied(write_csv, media_root, tmp_path):
    covers = tmp_path / "covers"
    covers.mkdir()
    (covers / "dac-nhan-tam.jpg").write_bytes(b"anh")
    path = write_csv([make_row(cover_image="dac-nhan-tam.jpg")])

    result = import_books_from_csv(path)

    assert result.warnings == []
    book = Book.objects.get()
    assert book.cover_image.name == "covers/dac-nhan-tam.jpg"
    assert (media_root / "covers" / "dac-nhan-tam.jpg").read_bytes() == b"anh"


def test_missing_cover_file_warns_and_imports(write_csv, media_root):
    path = write_csv([make_row(cover_image="khong-co.jpg")])
    result = import_books_from_csv(path)
    assert result.created == 1
    assert not Book.objects.get().cover_image
    assert any("Dòng 2" in w and "khong-co.jpg" in w for w in result.warnings)


def test_short_description_only_warns(write_csv, media_root):
    path = write_csv([make_row(description="Mô tả ngắn.")])
    result = import_books_from_csv(path)
    assert result.created == 1
    assert any("mô tả ngắn" in w for w in result.warnings)


def test_command_prints_summary(write_csv, media_root, capsys):
    path = write_csv([make_row(), make_row(title="Lỗi", stock="")])
    call_command("import_books", str(path))
    out = capsys.readouterr().out
    assert "1 sách mới" in out
    assert "1 dòng lỗi" in out
    assert "Dòng 3" in out
