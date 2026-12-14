"""Lệnh sync_author_order: sắp lại thứ tự tác giả theo CSV, không đổi dữ liệu khác."""

import csv

import pytest
from django.core.management import CommandError, call_command

from catalog.factories import AuthorFactory, BookFactory
from catalog.models import Book, BookAuthor
from catalog.services import sync_author_order_from_csv
from catalog.tests.test_import_books import HEADER, make_row

pytestmark = pytest.mark.django_db


def author_names(book):
    return [link.author.name for link in BookAuthor.objects.filter(book=book).order_by("position")]


@pytest.fixture
def write_csv(tmp_path):
    def _write(rows):
        path = tmp_path / "books.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=HEADER)
            writer.writeheader()
            writer.writerows(rows)
        return path

    return _write


@pytest.fixture
def authors():
    return AuthorFactory(name="Tác giả A"), AuthorFactory(name="Tác giả B")


@pytest.fixture
def content_changes(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "catalog.services.notify_books_content_changed_on_commit", lambda ids: calls.append(ids)
    )
    return calls


def test_reorders_book_to_match_csv(write_csv, authors, content_changes):
    a, b = authors
    book = BookFactory(title="Sách chung", authors=[a, b], price=12345, stock=3)
    other = BookFactory(title="Sách khác", authors=[b, a])  # không có trong CSV
    before = Book.objects.values_list("updated_at", flat=True).get(pk=book.pk)
    path = write_csv([make_row(title="Sách chung", authors="Tác giả B;Tác giả A")])

    result = sync_author_order_from_csv(path)

    assert result.changed_ids == [book.id]
    assert author_names(book) == ["Tác giả B", "Tác giả A"]
    assert BookAuthor.objects.filter(book=book).count() == 2
    # Không ghi đè giá, tồn kho như import_books; đổi thứ tự là đổi nội dung
    book.refresh_from_db()
    assert (book.price, book.stock) == (12345, 3)
    assert book.updated_at > before
    assert content_changes == [[book.id]]
    # Sách không có trong CSV giữ nguyên
    assert author_names(other) == ["Tác giả B", "Tác giả A"]


def test_dry_run_writes_nothing(write_csv, authors, content_changes):
    a, b = authors
    book = BookFactory(title="Sách chung", authors=[a, b])
    path = write_csv([make_row(title="Sách chung", authors="Tác giả B;Tác giả A")])

    result = sync_author_order_from_csv(path, dry_run=True)

    assert result.changed_ids == [book.id]
    assert author_names(book) == ["Tác giả A", "Tác giả B"]
    assert content_changes == []


def test_second_run_changes_nothing(write_csv, authors, content_changes):
    a, b = authors
    BookFactory(title="Sách chung", authors=[a, b])
    path = write_csv([make_row(title="Sách chung", authors="Tác giả B;Tác giả A")])
    sync_author_order_from_csv(path)

    result = sync_author_order_from_csv(path)

    assert (result.matched, result.unchanged, result.changed_ids) == (1, 1, [])


def test_skips_book_with_different_author_set_or_missing(write_csv, authors, content_changes):
    a, b = authors
    book = BookFactory(title="Sách chung", authors=[a])  # quản trị viên đã bỏ tác giả B
    path = write_csv(
        [
            make_row(title="Sách chung", authors="Tác giả B;Tác giả A"),
            make_row(title="Sách chưa nhập", authors="Tác giả A"),
        ]
    )

    result = sync_author_order_from_csv(path)

    assert (result.rows, result.matched, result.changed_ids) == (2, 0, [])
    assert len(result.skipped) == 2
    assert author_names(book) == ["Tác giả A"]


def test_command_output(write_csv, authors, capsys, content_changes):
    a, b = authors
    book = BookFactory(title="Sách chung", authors=[a, b])
    path = write_csv([make_row(title="Sách chung", authors="Tác giả B;Tác giả A")])

    call_command("sync_author_order", str(path), "--dry-run")

    out = capsys.readouterr().out
    assert f"1 sách cần sắp lại (id: {book.id})" in out


def test_command_missing_file():
    with pytest.raises(CommandError):
        call_command("sync_author_order", "khong-ton-tai.csv")
