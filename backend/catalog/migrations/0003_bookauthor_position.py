"""Thêm thứ tự tác giả (book_authors.position) mà không mất liên kết hiện có.

Dữ liệu cũ được đánh thứ tự theo author_id tăng dần. Sách có trong data/books.csv được
sắp lại đúng thứ tự CSV bằng lệnh `manage.py sync_author_order data/books.csv`
(migration không đọc file dữ liệu ngoài).
"""

from django.db import migrations, models


def fill_positions(apps, schema_editor):
    BookAuthor = apps.get_model("catalog", "BookAuthor")
    links = list(BookAuthor.objects.order_by("book_id", "author_id"))
    current_book, index = None, 0
    for link in links:
        if link.book_id != current_book:
            current_book, index = link.book_id, 0
        link.position = index
        index += 1
    BookAuthor.objects.bulk_update(links, ["position"], batch_size=1000)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="bookauthor",
            name="position",
            field=models.PositiveSmallIntegerField(null=True),
        ),
        migrations.RunPython(fill_positions, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="bookauthor",
            name="position",
            field=models.PositiveSmallIntegerField(),
        ),
        migrations.AlterModelOptions(
            name="bookauthor",
            options={"ordering": ["position"]},
        ),
        migrations.AddConstraint(
            model_name="bookauthor",
            constraint=models.UniqueConstraint(
                fields=("book", "position"), name="uniq_book_author_position"
            ),
        ),
    ]
