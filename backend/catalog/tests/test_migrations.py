"""Migration 0003: thêm book_authors.position mà không mất liên kết hiện có."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [("catalog", "0002_initial")]
AFTER = [("catalog", "0003_bookauthor_position")]


def migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


@pytest.mark.django_db(transaction=True)
def test_position_added_without_losing_links():
    old_apps = migrate(BEFORE)
    try:
        Publisher = old_apps.get_model("catalog", "Publisher")
        Author = old_apps.get_model("catalog", "Author")
        Book = old_apps.get_model("catalog", "Book")
        BookAuthor = old_apps.get_model("catalog", "BookAuthor")

        publisher = Publisher.objects.create(name="NXB")
        a1, a2, a3 = (Author.objects.create(name=f"Tác giả {i}") for i in range(3))
        fields = {"description": "Mô tả", "price": 1000, "stock": 1, "publisher": publisher}
        book = Book.objects.create(title="Sách 1", slug="sach-1", **fields)
        single = Book.objects.create(title="Sách 2", slug="sach-2", **fields)
        # Dòng bảng nối chèn lộn thứ tự id tác giả (như authors.set() khi nhập trước đây)
        for author in (a3, a1, a2):
            BookAuthor.objects.create(book=book, author=author)
        BookAuthor.objects.create(book=single, author=a2)
        links_before = set(BookAuthor.objects.values_list("book_id", "author_id"))

        new_apps = migrate(AFTER)
        NewBookAuthor = new_apps.get_model("catalog", "BookAuthor")

        # Số liên kết và cặp (sách, tác giả) không đổi
        assert set(NewBookAuthor.objects.values_list("book_id", "author_id")) == links_before
        # Thứ tự ban đầu theo id tác giả tăng dần, liên tục từ 0
        assert list(
            NewBookAuthor.objects.filter(book_id=book.id)
            .order_by("position")
            .values_list("author_id", "position")
        ) == [(a1.id, 0), (a2.id, 1), (a3.id, 2)]
        assert NewBookAuthor.objects.get(book_id=single.id).position == 0
    finally:
        # Đưa DB test về migration mới nhất cho các test sau
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
