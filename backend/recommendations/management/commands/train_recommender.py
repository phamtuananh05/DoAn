"""Huấn luyện mô hình gợi ý ngay (04-goi-y.md mục 9.1): tfidf, svd hoặc all (cả hai).

`all` ghi hai dòng `model_training_runs`; một loại lỗi không chặn loại còn lại, lệnh báo lỗi
sau cùng nếu có loại thất bại. B19 bổ sung tác vụ Celery, chặn chạy trùng.
"""

from django.core.management.base import BaseCommand, CommandError

from recommendations.collaborative import train_svd
from recommendations.content_based import train_tfidf
from recommendations.models import ModelTrainingRun

MODEL_ALL = "all"
TFIDF = ModelTrainingRun.ModelType.TFIDF
SVD = ModelTrainingRun.ModelType.SVD
TRAINERS = {TFIDF: train_tfidf, SVD: train_svd}


class Command(BaseCommand):
    help = "Huấn luyện mô hình gợi ý và ghi model_training_runs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--model",
            choices=[TFIDF, SVD, MODEL_ALL],
            default=TFIDF,
            help="Loại mô hình cần huấn luyện (all: tfidf rồi svd).",
        )

    def handle(self, *args, **options):
        model_types = [TFIDF, SVD] if options["model"] == MODEL_ALL else [options["model"]]
        errors = []
        for model_type in model_types:
            try:
                run = TRAINERS[model_type](trigger=ModelTrainingRun.Trigger.MANUAL)
            except Exception as exc:
                errors.append(f"Huấn luyện {model_type} thất bại: {exc}")
                self.stderr.write(errors[-1])
                continue
            self._print_summary(run)
        if errors:
            raise CommandError(" ".join(errors))

    def _print_summary(self, run):
        metrics = run.metrics or {}
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã huấn luyện {run.model_type} (run {run.id}) trong "
                f"{metrics.get('build_seconds', 0):.2f} giây."
            )
        )
        if run.model_type == TFIDF:
            self.stdout.write(f"  Số sách: {run.num_books}")
            self.stdout.write(f"  Từ vựng CB: {metrics.get('vocab_size')}")
            self.stdout.write(f"  Từ vựng tìm kiếm: {metrics.get('search_vocab_size')}")
        else:
            self.stdout.write(
                f"  Trước lọc: {metrics.get('raw_users')} người dùng, "
                f"{metrics.get('raw_books')} sách, {metrics.get('raw_pairs')} cặp"
            )
            self.stdout.write(
                f"  Sau lọc ({metrics.get('filter_rounds')} vòng loại bỏ): {run.num_users} người "
                f"dùng, {run.num_books} sách, {run.num_interactions} cặp, "
                f"mật độ {metrics.get('density', 0):.2%}"
            )
            self.stdout.write(
                f"  RMSE trên tập huấn luyện (không phải đánh giá): {metrics.get('rmse_train')}"
            )
            self.stdout.write(f"  Thời gian fit: {metrics.get('fit_seconds')} giây")
        self.stdout.write(f"  File: {run.artifact_path}")
