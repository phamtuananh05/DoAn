"""Ghi kết quả đánh giá thuật toán (B21) ra `reports/`: JSON, CSV và biểu đồ PNG cho Chương 3.

Biểu đồ dùng font DejaVu Sans (đi kèm matplotlib, đủ dấu tiếng Việt), dpi 200, ghi giá trị trên
đầu mỗi cột. Ghi file bằng `newline="\\n"` (không sinh CRLF trên Windows).
"""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from recommendations import evaluation as ev  # noqa: E402

JSON_FILE = "evaluation.json"
METRICS_CSV = "evaluation_metrics.csv"
RMSE_CSV = "evaluation_rmse.csv"
PR_CHART = "evaluation_precision_recall.png"
PR_CF_CHART = "evaluation_precision_recall_cf_users.png"
RMSE_CHART = "evaluation_rmse.png"
OUTPUT_FILES = (JSON_FILE, METRICS_CSV, RMSE_CSV, PR_CHART, PR_CF_CHART, RMSE_CHART)

DPI = 200
FONT = "DejaVu Sans"
# Bảng màu phân loại (thứ tự cố định): P@10 xanh, R@10 cam; chữ, trục màu xám
SERIES_COLORS = ("#257de0", "#f47230")
TEXT_COLOR = "#191919"
MUTED_COLOR = "#666666"
GRID_COLOR = "#e5e5e5"

CONFIG_LABELS = {ev.DEFAULT: "mặc định", ev.TUNED: "đã chỉnh"}
RELEVANCE_LABELS = {
    ev.REL_ALL: "mọi tương tác",
    ev.REL_MIN_SCORE: "điểm quan tâm ≥ {min_score}",
}
GROUP_LABELS = {
    ev.GROUP_ALL: "mọi người dùng được đánh giá",
    ev.GROUP_CF: "người dùng có trong mô hình CF",
}
RMSE_LABELS = {
    "global_mean": "Trung bình toàn cục",
    "bias_only": "Chỉ có độ lệch",
    "svd": "SVD (Surprise)",
}


def method_label(method: str, config: str) -> str:
    label = ev.METHOD_LABELS[method]
    if config in CONFIG_LABELS:
        label += f" ({CONFIG_LABELS[config]})"
    return label


def rmse_label(model: str, config: str) -> str:
    label = RMSE_LABELS[model]
    if config in CONFIG_LABELS:
        label += f" ({CONFIG_LABELS[config]})"
    return label


# ===== JSON, CSV =====


def write_json(result: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        f.write("\n")


def write_metrics_csv(result: dict, path: Path) -> None:
    fields = [
        "method",
        "method_label",
        "config",
        "relevance",
        "group",
        "users",
        f"precision_at_{result['k']}",
        f"recall_at_{result['k']}",
        "coverage",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields)
        for row in result["metrics"]:
            writer.writerow(
                [
                    row["method"],
                    method_label(row["method"], row["config"]),
                    row["config"],
                    row["relevance"],
                    row["group"],
                    row["users"],
                    row["precision_at_k"],
                    row["recall_at_k"],
                    row["coverage"],
                ]
            )


def write_rmse_csv(result: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["model", "model_label", "config", "rmse_test", "rmse_train", "pairs"])
        for row in result["rmse"]:
            writer.writerow(
                [
                    row["model"],
                    rmse_label(row["model"], row["config"]),
                    row["config"],
                    row["rmse"],
                    row["rmse_train"],
                    row["pairs"],
                ]
            )


# ===== Biểu đồ =====


def vn_number(value: float, digits: int = 3) -> str:
    """Số thập phân kiểu Việt Nam (dấu phẩy): 0.169 → "0,169"."""
    return f"{value:.{digits}f}".replace(".", ",")


def _style_axes(ax) -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED_COLOR)
    ax.tick_params(colors=MUTED_COLOR, labelcolor=TEXT_COLOR, length=0)
    ax.yaxis.grid(True, color=GRID_COLOR, linewidth=0.8)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: vn_number(v, 2)))
    ax.set_axisbelow(True)


def _new_figure(width: float, height: float):
    plt.rcParams["font.family"] = FONT
    fig, ax = plt.subplots(figsize=(width, height))
    _style_axes(ax)
    return fig, ax


def _save(fig, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


def precision_recall_chart(result: dict, group: str, path: Path) -> None:
    """Cột nhóm P@k, R@k của các phương pháp (định nghĩa liên quan chính, một nhóm người dùng)."""
    k = result["k"]
    rows = [r for r in result["metrics"] if r["group"] == group and r["relevance"] == ev.REL_ALL]
    labels = [method_label(r["method"], r["config"]).replace(" (", "\n(") for r in rows]
    users = rows[0]["users"] if rows else 0
    fig, ax = _new_figure(max(6.5, 1.25 * len(rows) + 1.5), 4.6)
    width = 0.38
    positions = range(len(rows))
    series = (
        (f"Precision@{k}", [r["precision_at_k"] for r in rows]),
        (f"Recall@{k}", [r["recall_at_k"] for r in rows]),
    )
    peak = 0.0
    for offset, ((name, values), color) in enumerate(zip(series, SERIES_COLORS, strict=True)):
        shift = (offset - 0.5) * (width + 0.02)
        bars = ax.bar([p + shift for p in positions], values, width, color=color, label=name)
        ax.bar_label(
            bars, labels=[vn_number(v) for v in values], padding=2, fontsize=8, color=TEXT_COLOR
        )
        peak = max([peak, *values])
    ax.set_xticks(list(positions), labels, fontsize=8.5)
    ax.set_ylim(0, peak * 1.25 if peak else 1)
    ax.set_ylabel("Giá trị trung bình theo người dùng", color=TEXT_COLOR)
    ax.set_title(
        f"Precision@{k} và Recall@{k} — {GROUP_LABELS[group]} ({users} người)\n"
        f"Sách liên quan: {RELEVANCE_LABELS[ev.REL_ALL]} mới trong tập kiểm tra",
        color=TEXT_COLOR,
        fontsize=10.5,
    )
    # Góc trái: cột Popularity thấp nên chú thích không đè lên nhãn giá trị
    ax.legend(frameon=False, labelcolor=TEXT_COLOR, loc="upper left", ncol=2)
    _save(fig, path)


def rmse_chart(result: dict, path: Path) -> None:
    """RMSE trên tập kiểm tra của SVD và hai mốc so sánh (một chuỗi, một trục)."""
    rows = result["rmse"]
    fig, ax = _new_figure(max(6.5, 1.3 * len(rows) + 1.5), 4.4)
    if rows and all(r["rmse"] is not None for r in rows):
        labels = [rmse_label(r["model"], r["config"]).replace(" (", "\n(") for r in rows]
        values = [r["rmse"] for r in rows]
        bars = ax.bar(range(len(rows)), values, 0.55, color=SERIES_COLORS[0])
        ax.bar_label(
            bars, labels=[vn_number(v) for v in values], padding=2, fontsize=8.5, color=TEXT_COLOR
        )
        ax.set_xticks(range(len(rows)), labels, fontsize=8.5)
        ax.set_ylim(0, max(values) * 1.15)
        pairs = rows[0]["pairs"]
        title = f"RMSE trên tập kiểm tra ({pairs} cặp người dùng – sách mới, thang 1–5)"
    else:
        ax.set_xticks([])
        title = "RMSE: không có mô hình SVD trên tập huấn luyện"
    ax.set_ylabel("RMSE (càng thấp càng tốt)", color=TEXT_COLOR)
    ax.set_title(title, color=TEXT_COLOR, fontsize=10.5)
    _save(fig, path)


def write_reports(result: dict, output_dir: Path) -> list[Path]:
    """Ghi toàn bộ file kết quả; trả danh sách đường dẫn đã ghi."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {name: output_dir / name for name in OUTPUT_FILES}
    write_json(result, paths[JSON_FILE])
    write_metrics_csv(result, paths[METRICS_CSV])
    write_rmse_csv(result, paths[RMSE_CSV])
    precision_recall_chart(result, ev.GROUP_ALL, paths[PR_CHART])
    precision_recall_chart(result, ev.GROUP_CF, paths[PR_CF_CHART])
    rmse_chart(result, paths[RMSE_CHART])
    return list(paths.values())
