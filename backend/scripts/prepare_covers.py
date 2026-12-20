"""Chuẩn bị ảnh bìa từ ảnh gốc: cắt giữa về tỉ lệ 2:3, thu nhỏ, lưu JPG theo slug.

Chạy trên máy host (trong container, data/ được gắn chỉ đọc):

    python backend/scripts/prepare_covers.py <thư mục ảnh gốc> [--out data/covers]
        [--slugs docs/nhat-ky/danh-sach-slug.md] [--width 600] [--quality 82]

Tên file ảnh gốc (bỏ đuôi) phải là slug của sách. Danh sách slug hợp lệ lấy từ cột slug của bảng
trong danh-sach-slug.md. Chỉ cần Pillow, không cần Django. Sau đó chạy lệnh import_covers.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "data" / "covers"
DEFAULT_SLUGS = REPO_ROOT / "docs" / "nhat-ky" / "danh-sach-slug.md"
DEFAULT_WIDTH = 600
DEFAULT_QUALITY = 82
SOURCE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
# Tỉ lệ rộng : cao của ảnh bìa
RATIO_W, RATIO_H = 2, 3

# Dòng bảng: | STT | `slug` | Tên sách | Tác giả |
SLUG_ROW = re.compile(r"^\|\s*\d+\s*\|\s*`?([a-z0-9-]+)`?\s*\|")


@dataclass
class Report:
    processed: list[str] = field(default_factory=list)
    unknown_files: list[str] = field(default_factory=list)
    duplicate_files: list[str] = field(default_factory=list)
    broken_files: list[str] = field(default_factory=list)
    upscale_warnings: list[str] = field(default_factory=list)
    missing_slugs: list[str] = field(default_factory=list)


def load_slugs(path: Path) -> list[str]:
    """Đọc cột slug từ bảng markdown, giữ thứ tự."""
    slugs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = SLUG_ROW.match(line.strip())
        if match:
            slugs.append(match.group(1))
    return slugs


def _to_rgb(image: Image.Image) -> Image.Image:
    """Đổi sang RGB; ảnh có kênh trong suốt thì đặt lên nền trắng."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def crop_resize(image: Image.Image, width: int = DEFAULT_WIDTH) -> Image.Image:
    """Xoay theo EXIF, cắt giữa về 2:3, thu về rộng `width` (không phóng to ảnh nhỏ hơn)."""
    image = _to_rgb(ImageOps.exif_transpose(image))
    src_w, src_h = image.size
    if src_w * RATIO_H > src_h * RATIO_W:
        # Ảnh quá rộng: cắt bớt hai bên
        crop_w, crop_h = src_h * RATIO_W // RATIO_H, src_h
    else:
        # Ảnh quá cao: cắt bớt trên dưới
        crop_w, crop_h = src_w, src_w * RATIO_H // RATIO_W
    left = (src_w - crop_w) // 2
    top = (src_h - crop_h) // 2
    image = image.crop((left, top, left + crop_w, top + crop_h))
    if crop_w > width:
        image = image.resize((width, width * RATIO_H // RATIO_W), Image.Resampling.LANCZOS)
    return image


def prepare(
    src_dir: Path,
    out_dir: Path,
    slugs: list[str],
    width: int = DEFAULT_WIDTH,
    quality: int = DEFAULT_QUALITY,
) -> Report:
    report = Report()
    known = set(slugs)
    by_slug: dict[str, list[Path]] = {}
    for path in sorted(src_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SOURCE_EXTENSIONS:
            continue
        if path.stem not in known:
            report.unknown_files.append(path.name)
            continue
        by_slug.setdefault(path.stem, []).append(path)

    out_dir.mkdir(parents=True, exist_ok=True)
    for slug, paths in by_slug.items():
        if len(paths) > 1:
            report.duplicate_files.extend(p.name for p in paths)
            continue
        source = paths[0]
        try:
            with Image.open(source) as image:
                cover = crop_resize(image, width)
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            report.broken_files.append(source.name)
            continue
        if cover.width < width:
            report.upscale_warnings.append(f"{source.name} ({cover.width}x{cover.height})")
        cover.save(out_dir / f"{slug}.jpg", "JPEG", quality=quality, optimize=True)
        report.processed.append(slug)

    done = set(report.processed)
    report.missing_slugs = [slug for slug in slugs if slug not in done]
    return report


def _print_list(title: str, items: list[str]) -> None:
    if items:
        print(f"{title} ({len(items)}):")
        for item in items:
            print(f"  - {item}")


def main(argv: list[str] | None = None) -> int:
    # Console Windows mặc định cp1252, không in được tiếng Việt
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chuẩn bị ảnh bìa 2:3 đặt tên theo slug.")
    parser.add_argument("src", type=Path, help="Thư mục ảnh gốc (tên file = slug)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Thư mục ghi ảnh")
    parser.add_argument("--slugs", type=Path, default=DEFAULT_SLUGS, help="Bảng slug (markdown)")
    parser.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="Chiều rộng ảnh (px)")
    parser.add_argument("--quality", type=int, default=DEFAULT_QUALITY, help="Chất lượng JPG")
    args = parser.parse_args(argv)

    if not args.src.is_dir():
        print(f"Không tìm thấy thư mục ảnh gốc: {args.src}", file=sys.stderr)
        return 1
    if not args.slugs.is_file():
        print(f"Không tìm thấy bảng slug: {args.slugs}", file=sys.stderr)
        return 1
    slugs = load_slugs(args.slugs)
    if not slugs:
        print(f"Bảng slug không có dòng nào: {args.slugs}", file=sys.stderr)
        return 1

    report = prepare(args.src, args.out, slugs, args.width, args.quality)
    _print_list("File không khớp slug nào (bỏ qua)", report.unknown_files)
    _print_list("Nhiều file cùng một slug (bỏ qua)", report.duplicate_files)
    _print_list("File lỗi, không mở được", report.broken_files)
    _print_list(
        "Ảnh nhỏ hơn chiều rộng chuẩn (giữ nguyên, không phóng to)", report.upscale_warnings
    )
    _print_list("Slug chưa có ảnh", report.missing_slugs)
    print(
        f"Hoàn tất: {len(report.processed)} ảnh đã ghi vào {args.out}, "
        f"{len(report.missing_slugs)}/{len(slugs)} sách chưa có ảnh."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
