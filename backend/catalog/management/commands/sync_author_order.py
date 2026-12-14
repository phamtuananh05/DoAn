"""Sắp lại thứ tự tác giả theo file CSV: python manage.py sync_author_order data/books.csv

Chỉ đổi thứ tự dòng book_authors của sách đã có; không ghi giá, tồn kho, ảnh như import_books.
"""

from django.core.management.base import BaseCommand, CommandError

from catalog.services import ImportFormatError, sync_author_order_from_csv


class Command(BaseCommand):
    help = "Sắp lại thứ tự tác giả của sách đã có theo file CSV (không đổi dữ liệu khác)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", help="Đường dẫn file CSV, ví dụ data/books.csv")
        parser.add_argument(
            "--dry-run", action="store_true", help="Chỉ báo sách cần sắp lại, không ghi DB"
        )

    def handle(self, *args, csv_path, dry_run, **options):
        try:
            result = sync_author_order_from_csv(csv_path, dry_run=dry_run)
        except ImportFormatError as exc:
            raise CommandError(str(exc)) from exc

        for message in result.skipped:
            self.stdout.write(self.style.WARNING(f"Bỏ qua - {message}"))
        verb = "cần sắp lại" if dry_run else "đã sắp lại"
        ids = ", ".join(str(i) for i in result.changed_ids) or "không có"
        self.stdout.write(
            self.style.SUCCESS(
                f"{result.rows} dòng CSV, {result.matched} sách khớp, "
                f"{result.unchanged} đã đúng thứ tự, {len(result.changed_ids)} sách {verb} "
                f"(id: {ids}), {len(result.skipped)} dòng bỏ qua."
            )
        )
