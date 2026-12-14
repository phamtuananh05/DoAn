"""Huấn luyện mô hình gợi ý ngay (04-goi-y.md mục 9.1). B14: TF-IDF; B16/B19 mở rộng svd, all."""

from django.core.management.base import BaseCommand, CommandError

from recommendations.content_based import train_tfidf
from recommendations.models import ModelTrainingRun


class Command(BaseCommand):
    help = "Huấn luyện mô hình gợi ý và ghi model_training_runs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--model",
            choices=[ModelTrainingRun.ModelType.TFIDF],
            default=ModelTrainingRun.ModelType.TFIDF,
            help="Loại mô hình cần huấn luyện.",
        )

    def handle(self, *args, **options):
        try:
            run = train_tfidf(trigger=ModelTrainingRun.Trigger.MANUAL)
        except Exception as exc:
            raise CommandError(f"Huấn luyện {options['model']} thất bại: {exc}") from exc

        metrics = run.metrics or {}
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã huấn luyện {run.model_type} (run {run.id}) trong "
                f"{metrics.get('build_seconds', 0):.2f} giây."
            )
        )
        self.stdout.write(f"  Số sách: {run.num_books}")
        self.stdout.write(f"  Từ vựng CB: {metrics.get('vocab_size')}")
        self.stdout.write(f"  Từ vựng tìm kiếm: {metrics.get('search_vocab_size')}")
        self.stdout.write(f"  File: {run.artifact_path}")
