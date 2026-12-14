"""Tạo dữ liệu mô phỏng: khách hàng giả và hành vi theo phễu (04-goi-y.md mục 10)."""

import os
import time

from django.core.management.base import BaseCommand, CommandError

from recommendations.simulation import (
    DEFAULT_SEED,
    DEFAULT_USER_COUNT,
    SimulationError,
    generate_simulated_data,
    simulation_stats,
)


class Command(BaseCommand):
    help = "Tạo khách hàng giả và hành vi mô phỏng (mật khẩu từ SIMULATED_USER_PASSWORD)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--users", type=int, default=DEFAULT_USER_COUNT, help="Số khách hàng giả."
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=DEFAULT_SEED,
            help="Seed cố định: cùng bộ sách và cùng seed thì tạo lại đúng bộ dữ liệu.",
        )

    def handle(self, *args, **options):
        password = (os.environ.get("SIMULATED_USER_PASSWORD") or "").strip()
        started = time.monotonic()
        try:
            result = generate_simulated_data(
                password=password, user_count=options["users"], seed=options["seed"]
            )
        except SimulationError as exc:
            raise CommandError(str(exc)) from exc
        elapsed = time.monotonic() - started

        self.stdout.write(
            self.style.SUCCESS(
                f"Đã tạo dữ liệu mô phỏng (seed {options['seed']}) trong {elapsed:.1f} giây."
            )
        )
        for table, count in result.counts.items():
            self.stdout.write(f"  {table}: {count}")
        write_stats(self.stdout, simulation_stats(result))


def write_stats(out, stats: dict) -> None:
    """In thống kê sau khi sinh (dùng cho báo cáo)."""
    out.write("\nThống kê:")
    out.write(f"  Người dùng giả: {stats['simulated_users']}")
    by_type = stats["interactions_by_type"]
    out.write("  Tương tác theo loại: " + ", ".join(f"{k} {n}" for k, n in by_type.items()))
    out.write(
        f"  Đơn hàng: {stats['orders']} ({stats['order_items']} dòng); "
        f"đánh giá: {stats['reviews']}; yêu thích: {stats['wishlists']}; "
        f"trong giỏ: {stats['cart_items']}"
    )
    sim = stats["simulated_matrix"]
    out.write(
        f"  Ma trận người dùng giả × sách đang bán: {sim['users']} × {stats['active_books']}, "
        f"{sim['pairs']} cặp, trung bình {sim['books_per_user']:.1f} sách/người, "
        f"mật độ {sim['density']:.2%}"
    )
    full = stats["all_customers_matrix"]
    out.write(
        f"  Ma trận toàn bộ khách hàng × sách đang bán: {full['users']} × "
        f"{stats['active_books']}, {full['pairs']} cặp, mật độ {full['density']:.2%}"
    )
    out.write("  Sách nhiều người tương tác nhất:")
    for title, users in stats["top_books"]:
        out.write(f"    {users:4d}  {title}")
    out.write("  Sách ít người tương tác nhất:")
    for title, users in stats["bottom_books"]:
        out.write(f"    {users:4d}  {title}")
    out.write(f"  Số sách không có tương tác: {stats['books_without_interactions']}")
    if "taste_groups" in stats:
        out.write("  Nhóm sở thích (không lưu DB):")
        for group in stats["taste_groups"]:
            out.write(f"    Nhóm {group['group']}: {group['users']} người, {group['books']} sách")
