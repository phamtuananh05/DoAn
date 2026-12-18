"""Ghi kết quả thử nghiệm top-N (B21c) ra `reports/`: JSON, CSV và biểu đồ PNG.

Dùng lại kiểu biểu đồ của `evaluation_report` (DejaVu Sans, dpi 200, giá trị trên đầu cột, dấu
phẩy thập phân). Ghi file bằng `newline="\\n"`.
"""

import csv
from pathlib import Path

from recommendations import evaluation as ev
from recommendations.evaluation_report import (
    SERIES_COLORS,
    TEXT_COLOR,
    _new_figure,
    _save,
    vn_number,
    write_json,
)

JSON_FILE = "topn.json"
VALIDATION_CF_CSV = "topn_validation_cf.csv"
VALIDATION_HYBRID_CSV = "topn_validation_hybrid.csv"
TEST_CSV = "topn_test.csv"
VALIDATION_CF_CHART = "topn_validation_cf.png"
TEST_CHART = "topn_test.png"
OUTPUT_FILES = (
    JSON_FILE,
    VALIDATION_CF_CSV,
    VALIDATION_HYBRID_CSV,
    TEST_CSV,
    VALIDATION_CF_CHART,
    TEST_CHART,
)
RELEVANCES = (ev.REL_ALL, ev.REL_MIN_SCORE)


def _metric_cells(metrics: dict) -> list:
    m = metrics
    return [m["users"], m["precision_at_k"], m["recall_at_k"], m["coverage"]]


def write_validation_cf_csv(result: dict, path: Path) -> None:
    k = result["k"]
    chosen = result["validation"]["chosen_cf"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "key",
                "label",
                "family",
                "params",
                "chosen",
                "relevance",
                "users",
                f"precision_at_{k}",
                f"recall_at_{k}",
                "coverage",
            ]  # fmt: skip
        )
        for row in result["validation"]["cf_variants"]:
            for relevance in RELEVANCES:
                writer.writerow(
                    [
                        row["key"],
                        row["label"],
                        row["family"],
                        ";".join(f"{a}={b}" for a, b in sorted(row["params"].items())),
                        int(row["key"] == chosen),
                        relevance,
                        *_metric_cells(row["metrics"][relevance]),
                    ]
                )


def write_validation_hybrid_csv(result: dict, path: Path) -> None:
    k = result["k"]
    hybrid = result["validation"]["hybrid"]
    chosen = result["validation"]["chosen_alpha"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f, lineterminator="\n")
        header = ["alpha_mid", "alpha_high", "current", "chosen"]
        for prefix in ("all", "mid", "high"):
            header += [f"{prefix}_users", f"{prefix}_precision_at_{k}", f"{prefix}_recall_at_{k}"]
        header += [f"min_score_precision_at_{k}", f"min_score_recall_at_{k}", "coverage"]
        writer.writerow(header)
        if not hybrid:
            return
        for row in hybrid["combos"]:
            cells = [
                row["alpha_mid"],
                row["alpha_high"],
                int(row["is_current"]),
                int((row["alpha_mid"], row["alpha_high"]) == (chosen["mid"], chosen["high"])),
            ]
            for name in ("metrics", "metrics_mid", "metrics_high"):
                m = row[name][ev.REL_ALL]
                cells += [m["users"], m["precision_at_k"], m["recall_at_k"]]
            secondary = row["metrics"][ev.REL_MIN_SCORE]
            cells += [
                secondary["precision_at_k"],
                secondary["recall_at_k"],
                row["metrics"][ev.REL_ALL]["coverage"],
            ]
            writer.writerow(cells)


def write_test_csv(result: dict, path: Path) -> None:
    k = result["k"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "method",
                "label",
                "relevance",
                "users",
                f"precision_at_{k}",
                f"recall_at_{k}",
                "coverage",
            ]  # fmt: skip
        )
        for row in result["test"]["methods"]:
            for relevance in RELEVANCES:
                writer.writerow(
                    [
                        row["method"],
                        row["label"],
                        relevance,
                        *_metric_cells(row["metrics"][relevance]),
                    ]
                )


def _pr_chart(rows: list[tuple[str, dict]], k: int, title: str, path: Path) -> None:
    """Cột nhóm P@k, R@k (định nghĩa liên quan chính) cho các dòng (nhãn, metrics)."""
    fig, ax = _new_figure(max(6.5, 1.05 * len(rows) + 1.5), 4.8)
    if not rows:
        ax.set_xticks([])
        ax.set_title(title + "\n(không có dữ liệu)", color=TEXT_COLOR, fontsize=10.5)
        _save(fig, path)
        return
    width = 0.38
    positions = range(len(rows))
    series = (
        (f"Precision@{k}", [m[ev.REL_ALL]["precision_at_k"] for _, m in rows]),
        (f"Recall@{k}", [m[ev.REL_ALL]["recall_at_k"] for _, m in rows]),
    )
    peak = 0.0
    for offset, ((name, values), color) in enumerate(zip(series, SERIES_COLORS, strict=True)):
        shift = (offset - 0.5) * (width + 0.02)
        bars = ax.bar([p + shift for p in positions], values, width, color=color, label=name)
        ax.bar_label(
            bars, labels=[vn_number(v) for v in values], padding=2, fontsize=7, color=TEXT_COLOR
        )
        peak = max([peak, *values])
    ax.set_xticks(list(positions), [label for label, _ in rows], fontsize=7.5)
    ax.set_ylim(0, peak * 1.3 if peak else 1)
    ax.set_ylabel("Giá trị trung bình theo người dùng", color=TEXT_COLOR)
    ax.set_title(title, color=TEXT_COLOR, fontsize=10.5)
    ax.legend(frameon=False, labelcolor=TEXT_COLOR, loc="upper left", ncol=2)
    _save(fig, path)


def _wrap(label: str) -> str:
    """Xuống dòng nhãn dài ở dấu ngoặc và dấu phẩy để vừa dưới cột."""
    return label.replace(" (", "\n(").replace(", ", ",\n").replace(" theo ", "\ntheo ")


def validation_cf_chart(result: dict, path: Path) -> None:
    validation = result["validation"]
    chosen = validation["chosen_cf"]
    rows = [
        (_wrap(r["label"]) + ("\n★ chọn" if r["key"] == chosen else ""), r["metrics"])
        for r in validation["cf_variants"]
    ]
    users = validation["users"]["evaluated"]
    _pr_chart(
        rows,
        result["k"],
        f"Biến thể CF trên tập kiểm định ({users} người; sách liên quan: mọi tương tác mới)",
        path,
    )


def final_chart(result: dict, path: Path) -> None:
    test = result["test"]
    rows = [(_wrap(r["label"]), r["metrics"]) for r in test["methods"]]
    users = test["users"]["evaluated"]
    _pr_chart(
        rows,
        result["k"],
        f"Tập kiểm tra, đánh giá một lần ({users} người; sách liên quan: mọi tương tác mới)",
        path,
    )


def write_reports(result: dict, output_dir: Path) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {name: output_dir / name for name in OUTPUT_FILES}
    write_json(result, paths[JSON_FILE])
    write_validation_cf_csv(result, paths[VALIDATION_CF_CSV])
    write_validation_hybrid_csv(result, paths[VALIDATION_HYBRID_CSV])
    write_test_csv(result, paths[TEST_CSV])
    validation_cf_chart(result, paths[VALIDATION_CF_CHART])
    final_chart(result, paths[TEST_CHART])
    return list(paths.values())
