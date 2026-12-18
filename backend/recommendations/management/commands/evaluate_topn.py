"""Thử nghiệm cải thiện CF/Hybrid cho top-N, có tập kiểm định riêng (04-goi-y.md mục 11.6; B21c).

Chỉ đọc DB: không đổi mô hình đang dùng, không đổi settings. Ghi JSON, CSV, PNG vào
`--output-dir` (mặc định `settings.REPORTS_DIR`).
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from recommendations import evaluation as ev
from recommendations import evaluation_topn as topn
from recommendations.evaluation_topn_report import write_reports


def _vn(value: float, digits: int = 4) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


class Command(BaseCommand):
    help = (
        "Thử nghiệm biến thể CF (SVD, PureSVD, theo q_i) và lưới α của Hybrid: chọn trên tập "
        "kiểm định, đánh giá cấu hình đã chọn trên tập kiểm tra một lần."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default=str(settings.REPORTS_DIR),
            help="Thư mục ghi kết quả (mặc định reports/).",
        )
        parser.add_argument("--seed", type=int, default=None, help="Seed (mặc định EVAL_SEED).")

    def handle(self, *args, **options):
        try:
            result = topn.run(seed=options["seed"], progress=self.stdout.write)
        except ev.EvaluationError as exc:
            raise CommandError(str(exc)) from exc
        paths = write_reports(result, options["output_dir"])
        self._print_summary(result)
        self.stdout.write(self.style.SUCCESS("Đã ghi kết quả:"))
        for path in paths:
            self.stdout.write(f"  {path}")

    def _print_summary(self, result: dict) -> None:
        out = self.stdout.write
        k = result["k"]
        validation, test, chosen = result["validation"], result["test"], result["chosen"]
        out("")
        out(
            f"Validation: mốc T_val {validation['split']['cutoff']} | người được đánh giá "
            f"{validation['users']['evaluated']} | ma trận train' {validation['matrix']['users']}"
            f" × {validation['matrix']['books']}, {validation['matrix']['pairs']} cặp"
        )
        for note in validation["notes"] + test["notes"]:
            out(self.style.WARNING(note))

        out("")
        out("Biến thể CF trên validation (mọi tương tác):")
        out(f"  {'Biến thể':<34}{'P@' + str(k):>9}{'R@' + str(k):>9}{'Độ phủ':>9}")
        for row in validation["cf_variants"]:
            m = row["metrics"][ev.REL_ALL]
            mark = "  ★" if row["key"] == chosen["cf"] else ""
            out(
                f"  {row['label']:<34}{_vn(m['precision_at_k']):>9}{_vn(m['recall_at_k']):>9}"
                f"{_vn(m['coverage']):>9}{mark}"
            )

        hybrid = validation["hybrid"]
        if hybrid:
            out("")
            out(f"Lưới α của Hybrid trên validation (CF: {chosen['cf_label']}; mọi tương tác):")
            out(
                f"  {'Hạng':>4}  {'α 5–19':>7}{'α ≥ 20':>8}{'P@' + str(k):>9}{'R@' + str(k):>9}"
                f"{'Chênh P':>10}{'Chênh R':>10}"
            )
            for row in hybrid["top"]:
                tags = []
                if row["is_chosen"]:
                    tags.append("chọn")
                if row["is_current"]:
                    tags.append("mốc B21")
                out(
                    f"  {row['rank']:>4}  {_vn(row['alpha_mid'], 1):>7}"
                    f"{_vn(row['alpha_high'], 1):>8}"
                    f"{_vn(row['precision_at_k']):>9}{_vn(row['recall_at_k']):>9}"
                    f"{_vn(row['precision_gap']):>10}{_vn(row['recall_gap']):>10}"
                    f"  {', '.join(tags)}"
                )

        out("")
        if chosen["cf_is_baseline"] and chosen["alpha_is_current"]:
            out(self.style.WARNING("Không biến thể nào hơn cấu hình mốc B21 trên validation."))
        out(
            f"Cấu hình chọn trên validation: CF = {chosen['cf_label']}; α 5–19 = "
            f"{_vn(chosen['alpha_mid'], 1)}, α ≥ 20 = {_vn(chosen['alpha_high'], 1)}"
        )

        out("")
        out(
            f"Tập kiểm tra (đánh giá một lần): mốc T {test['split']['cutoff']} | "
            f"{test['users']['evaluated']} người"
        )
        out(
            f"  {'Phương pháp':<60}{'P@' + str(k):>9}{'R@' + str(k):>9}"
            f"{'P (≥3)':>9}{'R (≥3)':>9}{'Độ phủ':>9}"
        )
        for row in test["methods"]:
            main, secondary = row["metrics"][ev.REL_ALL], row["metrics"][ev.REL_MIN_SCORE]
            out(
                f"  {row['label']:<60}{_vn(main['precision_at_k']):>9}"
                f"{_vn(main['recall_at_k']):>9}{_vn(secondary['precision_at_k']):>9}"
                f"{_vn(secondary['recall_at_k']):>9}{_vn(main['coverage']):>9}"
            )
        out(f"\nThời gian chạy: {result['elapsed_seconds']} giây")
