"""Nhập ảnh bìa hàng loạt.

python manage.py import_covers [--dir data/covers] [--force] [--dry-run]
"""

from django.core.management.base import BaseCommand, CommandError

from catalog.services import import_covers_from_dir

DEFAULT_DIR = "data/covers"


class Command(BaseCommand):
    help = (
        "Gán ảnh bìa theo tên file = slug sách (jpg, png, webp). Chỉ gán cho sách chưa có ảnh, "
        "trừ khi dùng --force. Cùng kiểm tra định dạng, dung lượng như trang quản trị."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dir",
            dest="covers_dir",
            default=DEFAULT_DIR,
            help="Thư mục ảnh (mặc định data/covers)",
        )
        parser.add_argument(
            "--force", action="store_true", help="Ghi đè ảnh bìa của sách đã có ảnh."
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Chỉ kiểm tra và báo kết quả, không ghi gì."
        )

    def handle(self, *args, covers_dir, force, dry_run, **options):
        try:
            result = import_covers_from_dir(covers_dir, force=force, dry_run=dry_run)
        except FileNotFoundError as exc:
            raise CommandError(str(exc)) from exc

        for name in result.not_found:
            self.stdout.write(self.style.WARNING(f"Không tìm thấy sách có slug - {name}"))
        for error in result.errors:
            self.stdout.write(self.style.ERROR(f"Lỗi - {error}"))

        verb = "sẽ gán" if dry_run else "gán"
        suffix = " (chạy thử, chưa ghi gì)" if dry_run else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"Hoàn tất{suffix}: {len(result.assigned)} {verb}, "
                f"{len(result.skipped)} bỏ qua (sách đã có ảnh), "
                f"{len(result.not_found)} không tìm thấy sách, {len(result.errors)} lỗi."
            )
        )
