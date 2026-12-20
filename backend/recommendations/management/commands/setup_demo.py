"""Chuẩn bị dữ liệu demo trong một lệnh (B23): python manage.py setup_demo [--refresh-simulated]

Các bước: migrate → nhập sách (chỉ sách mới) → nhập ảnh bìa (data/covers, chỉ sách chưa có ảnh) →
tài khoản quản trị → tài khoản khách demo → dữ liệu mô phỏng → huấn luyện TF-IDF và SVD.
Chạy lại nhiều lần không lỗi, không tạo trùng.
Không in mật khẩu.

`--refresh-simulated` xóa rồi tạo lại dữ liệu mô phỏng với mốc thời gian tính theo lúc chạy:
dùng vài ngày trước buổi bảo vệ để các thống kê theo khoảng thời gian có dữ liệu gần ngày hiện tại.
"""

import os
import time
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.services import DemoCustomerError, ensure_demo_customer
from catalog.services import list_cover_files
from recommendations import training
from recommendations.models import ModelTrainingRun
from recommendations.simulation import (
    DEFAULT_SEED,
    DEFAULT_USER_COUNT,
    SimulationError,
    clear_simulated_data,
    generate_simulated_data,
)
from recommendations.training import TrainingRunningError

REQUIRED_ENV = (
    "ADMIN_EMAIL",
    "ADMIN_PASSWORD",
    "ADMIN_FULL_NAME",
    "DEMO_CUSTOMER_EMAIL",
    "DEMO_CUSTOMER_PASSWORD",
    "SIMULATED_USER_PASSWORD",
)
DEFAULT_DEMO_FULL_NAME = "Khách Thử"
DEFAULT_CSV = "data/books.csv"
# Thư mục ảnh bìa nằm cạnh file CSV (data/covers), cùng quy ước với import_books
COVERS_SUBDIR = "covers"
STEP_COUNT = 7


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


class Command(BaseCommand):
    help = (
        "Chuẩn bị dữ liệu demo: migrate, nhập sách, tạo quản trị viên, khách demo, "
        "dữ liệu mô phỏng, huấn luyện mô hình gợi ý (chạy lại được nhiều lần)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--csv", default=DEFAULT_CSV, help="File CSV sách.")
        parser.add_argument(
            "--refresh-simulated",
            action="store_true",
            help="Xóa và tạo lại dữ liệu mô phỏng (mốc thời gian tính lại theo hiện tại).",
        )
        parser.add_argument(
            "--users", type=int, default=DEFAULT_USER_COUNT, help="Số khách hàng giả."
        )
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Seed mô phỏng.")

    def handle(self, *args, **options):
        missing = [name for name in REQUIRED_ENV if not _env(name)]
        if missing:
            raise CommandError("Thiếu biến môi trường: " + ", ".join(missing))
        started = time.monotonic()

        self._step(1, "Cập nhật cấu trúc cơ sở dữ liệu (migrate)")
        call_command("migrate", interactive=False, verbosity=0)

        self._step(2, f"Nhập sách từ {options['csv']} (chỉ thêm sách mới)")
        call_command("import_books", options["csv"], stdout=self.stdout)

        self._step(3, "Nhập ảnh bìa (chỉ sách chưa có ảnh)")
        self._covers(Path(options["csv"]).parent / COVERS_SUBDIR)

        self._step(4, "Tài khoản quản trị")
        call_command("create_admin", stdout=self.stdout)

        self._step(5, "Tài khoản khách demo")
        self._demo_customer()

        self._step(6, "Dữ liệu mô phỏng")
        self._simulated_data(options)

        self._step(7, "Huấn luyện mô hình gợi ý (TF-IDF, SVD)")
        done, errors = training.train_now(training.MODEL_TYPES, ModelTrainingRun.Trigger.MANUAL)
        for run in done:
            self.stdout.write(f"  Đã huấn luyện {run.model_type} (run {run.id}).")
        if errors:
            raise CommandError("Huấn luyện lỗi: " + " ".join(errors))

        elapsed = time.monotonic() - started
        self.stdout.write(self.style.SUCCESS(f"Hoàn tất setup_demo trong {elapsed:.0f} giây."))

    def _step(self, number: int, title: str) -> None:
        self.stdout.write(self.style.MIGRATE_HEADING(f"[{number}/{STEP_COUNT}] {title}"))

    def _covers(self, covers_dir: Path) -> None:
        # Ảnh bìa không kèm repo: thư mục trống thì bỏ qua, sách hiện bìa thay thế.
        # Không dùng --force để giữ ảnh quản trị viên đã đặt.
        if not list_cover_files(covers_dir):
            self.stdout.write(f"  Không có ảnh trong {covers_dir}, bỏ qua.")
            return
        call_command("import_covers", "--dir", str(covers_dir), stdout=self.stdout)

    def _demo_customer(self) -> None:
        full_name = _env("DEMO_CUSTOMER_FULL_NAME") or DEFAULT_DEMO_FULL_NAME
        try:
            user, created = ensure_demo_customer(
                email=_env("DEMO_CUSTOMER_EMAIL"),
                password=_env("DEMO_CUSTOMER_PASSWORD"),
                full_name=full_name,
            )
        except DemoCustomerError as exc:
            raise CommandError(f"Tài khoản khách demo không hợp lệ: {exc}") from exc
        if created:
            self.stdout.write(f"  Đã tạo tài khoản khách demo {user.email}.")
        else:
            self.stdout.write(f"  Tài khoản {user.email} đã tồn tại, giữ nguyên.")

    def _simulated_data(self, options) -> None:
        exists = User.objects.filter(is_simulated=True).exists()
        if exists and not options["refresh_simulated"]:
            self.stdout.write(
                "  Đã có dữ liệu mô phỏng, bỏ qua (dùng --refresh-simulated để tạo lại theo "
                "ngày hiện tại)."
            )
            return
        try:
            if exists:
                clear_simulated_data()
                self.stdout.write("  Đã xóa dữ liệu mô phỏng cũ.")
            result = generate_simulated_data(
                password=_env("SIMULATED_USER_PASSWORD"),
                user_count=options["users"],
                seed=options["seed"],
            )
        except (SimulationError, TrainingRunningError) as exc:
            raise CommandError(str(exc)) from exc
        counts = ", ".join(f"{table} {count}" for table, count in result.counts.items())
        self.stdout.write(f"  Đã tạo dữ liệu mô phỏng (seed {options['seed']}): {counts}.")
