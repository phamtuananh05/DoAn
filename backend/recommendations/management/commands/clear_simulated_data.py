"""Xóa dữ liệu mô phỏng, không ảnh hưởng dữ liệu thật (04-goi-y.md mục 10)."""

from django.core.management.base import BaseCommand, CommandError

from recommendations.simulation import clear_simulated_data
from recommendations.training import TrainingRunningError


class Command(BaseCommand):
    help = "Xóa toàn bộ dữ liệu của người dùng giả (users.is_simulated = TRUE)."

    def handle(self, *args, **options):
        try:
            deleted = clear_simulated_data()
        except TrainingRunningError as exc:
            raise CommandError(str(exc)) from exc
        if not deleted:
            self.stdout.write("Không có dữ liệu mô phỏng.")
            return
        restocked = deleted.pop("restocked_books")
        disabled_svd = deleted.pop("disabled_svd_models")
        self.stdout.write(self.style.SUCCESS("Đã xóa dữ liệu mô phỏng:"))
        for table, count in deleted.items():
            self.stdout.write(f"  {table}: {count}")
        if restocked:
            self.stdout.write(f"  Đã hoàn tồn kho cho {restocked} sách (đơn chưa hoàn thành).")
        self.stdout.write("Đã tính lại sold_count, avg_rating, rating_count của mọi sách.")
        if disabled_svd:
            self.stdout.write(
                "Đã ngừng dùng mô hình SVD (chứa người dùng mô phỏng); gợi ý dùng Content-based "
                "đến khi huấn luyện SVD lại thành công."
            )
