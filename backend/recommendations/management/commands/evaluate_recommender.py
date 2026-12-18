"""Đánh giá offline thuật toán gợi ý (04-goi-y.md mục 11; B21).

Chỉ đọc DB: không huấn luyện mô hình đang dùng, không tạo `model_training_runs`. Ghi JSON, CSV,
PNG vào `--output-dir` (mặc định `settings.REPORTS_DIR`).
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recommendations import evaluation as ev
from recommendations.evaluation_report import (
    RELEVANCE_LABELS,
    method_label,
    rmse_label,
    write_reports,
)


class Command(BaseCommand):
    help = "Đánh giá thuật toán gợi ý: RMSE, Precision@10, Recall@10 (chia 80/20 theo thời gian)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default=str(settings.REPORTS_DIR),
            help="Thư mục ghi kết quả (mặc định reports/).",
        )
        parser.add_argument(
            "--no-tune",
            action="store_true",
            help="Bỏ bước tinh chỉnh SVD bằng GridSearchCV cho bảng RMSE (chạy nhanh).",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=None,
            help="Seed của KFold khi tinh chỉnh (mặc định EVAL_SEED).",
        )

    def handle(self, *args, **options):
        try:
            result = ev.evaluate(
                tune=not options["no_tune"], seed=options["seed"], progress=self.stdout.write
            )
        except ev.EvaluationError as exc:
            raise CommandError(str(exc)) from exc
        paths = write_reports(result, options["output_dir"])
        self._print_summary(result)
        self.stdout.write(self.style.SUCCESS("Đã ghi kết quả:"))
        for path in paths:
            self.stdout.write(f"  {path}")

    def _print_summary(self, result: dict) -> None:
        out = self.stdout.write
        split, users, k = result["split"], result["users"], result["k"]
        out("")
        out(
            f"Mốc chia: {split['cutoff']} | dòng huấn luyện {split['train_rows']}, "
            f"kiểm tra {split['test_rows']}"
        )
        out(
            f"Cặp huấn luyện {split['train_pairs']}, cặp kiểm tra mới {split['test_new_pairs']}, "
            f"cặp tiếp diễn bị loại {split['continued_pairs_excluded']}"
        )
        out(
            f"Người dùng được đánh giá {users['evaluated']} "
            f"(có trong mô hình CF: {users['in_svd_model']})"
        )
        for note in result["notes"]:
            out(self.style.WARNING(note))
        tuning = result["tuning"]
        if tuning:
            out(
                f"GridSearchCV cho RMSE ({tuning['combinations']} tổ hợp, {tuning['folds']} lượt): "
                f"tốt nhất {tuning['best_params']} RMSE CV {tuning['best_cv_rmse']}; "
                f"mặc định RMSE CV {tuning['default_cv_rmse']}"
            )
        if result["puresvd_params"]:
            out(
                f"Bảng P/R theo cấu hình hệ thống: CF = PureSVD {result['puresvd_params']}; "
                f"α = {result['hybrid_alpha']}"
            )
        min_score = result["relevant_min_score"]
        for group, group_label in (
            (ev.GROUP_ALL, "(a) mọi người dùng"),
            (ev.GROUP_CF, "(b) người dùng có trong mô hình CF"),
        ):
            for relevance in (ev.REL_ALL, ev.REL_MIN_SCORE):
                rows = [
                    r
                    for r in result["metrics"]
                    if r["group"] == group and r["relevance"] == relevance
                ]
                if not rows:
                    continue
                rel_label = RELEVANCE_LABELS[relevance].format(min_score=min_score)
                out("")
                out(f"{group_label} | liên quan: {rel_label} | {rows[0]['users']} người")
                out(f"  {'Phương pháp':<34}{'P@' + str(k):>9}{'R@' + str(k):>9}{'Độ phủ':>9}")
                for r in rows:
                    out(
                        f"  {method_label(r['method'], r['config']):<34}"
                        f"{r['precision_at_k']:>9.4f}{r['recall_at_k']:>9.4f}{r['coverage']:>9.4f}"
                    )
        if result["rmse"]:
            out("")
            out(f"RMSE ({result['rmse_pairs']} cặp kiểm tra mới):")
            for r in result["rmse"]:
                value = "—" if r["rmse"] is None else f"{r['rmse']:.4f}"
                out(
                    f"  {rmse_label(r['model'], r['config']):<34}kiểm tra {value:>8}"
                    f"   huấn luyện {r['rmse_train']:.4f}"
                )
        out(f"\nThời gian chạy: {result['elapsed_seconds']} giây")
