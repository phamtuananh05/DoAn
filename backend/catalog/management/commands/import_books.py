"""Nhập sách từ file CSV: python manage.py import_books data/books.csv"""

from django.core.management.base import BaseCommand, CommandError

from catalog.services import ImportFormatError, import_books_from_csv


class Command(BaseCommand):
    help = "Nhập sách từ file CSV (tự tạo tác giả, thể loại, nhà xuất bản; chạy lại không trùng)."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", help="Đường dẫn file CSV, ví dụ data/books.csv")
        parser.add_argument(
            "--covers-dir",
            default=None,
            help="Thư mục ảnh bìa (mặc định: thư mục covers/ cạnh file CSV)",
        )

    def handle(self, *args, csv_path, covers_dir, **options):
        try:
            result = import_books_from_csv(csv_path, covers_dir)
        except ImportFormatError as exc:
            raise CommandError(str(exc)) from exc

        for warning in result.warnings:
            self.stdout.write(self.style.WARNING(f"Cảnh báo - {warning}"))
        for error in result.errors:
            self.stdout.write(self.style.ERROR(f"Lỗi - {error}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Hoàn tất: {result.created} sách mới, {result.updated} sách cập nhật, "
                f"{len(result.errors)} dòng lỗi bị bỏ qua, {len(result.warnings)} cảnh báo."
            )
        )
