"""Script scripts/prepare_covers.py: cắt giữa 2:3, rộng 600px, báo file sai tên, slug thiếu ảnh."""

import importlib.util

import pytest
from django.conf import settings
from PIL import Image

SCRIPT = settings.BASE_DIR / "scripts" / "prepare_covers.py"


@pytest.fixture(scope="module")
def prepare_covers():
    spec = importlib.util.spec_from_file_location("prepare_covers", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_striped(size, center_color=(0, 0, 255)):
    """Ảnh đỏ, ở giữa là một dải màu khác để kiểm tra cắt giữa."""
    width, height = size
    image = Image.new("RGB", size, (255, 0, 0))
    box = (width // 2 - 5, height // 2 - 5, width // 2 + 5, height // 2 + 5)
    image.paste(center_color, box)
    return image


@pytest.mark.parametrize("size", [(1800, 1200), (600, 1500), (900, 1350)])
def test_crop_resize_gives_2_3_at_600px(prepare_covers, size):
    result = prepare_covers.crop_resize(make_striped(size))

    assert result.size == (600, 900)
    assert result.mode == "RGB"


def test_crop_is_centered(prepare_covers):
    # Ảnh ngang 1200x600: phần giữ lại là 400x600 ở giữa; tâm vẫn là dải xanh
    image = make_striped((1200, 600))
    image.paste((0, 255, 0), (0, 0, 300, 600))  # mép trái bị cắt bỏ

    result = prepare_covers.crop_resize(image, width=400)

    assert result.size == (400, 600)
    assert result.getpixel((200, 300)) == (0, 0, 255)
    assert result.getpixel((5, 300)) == (255, 0, 0)


def test_small_image_is_not_upscaled(prepare_covers):
    result = prepare_covers.crop_resize(Image.new("RGB", (300, 300)))
    assert result.size == (200, 300)


def test_transparent_png_gets_white_background(prepare_covers):
    image = Image.new("RGBA", (200, 300), (0, 0, 0, 0))

    result = prepare_covers.crop_resize(image)

    assert result.mode == "RGB"
    assert result.getpixel((10, 10)) == (255, 255, 255)


def test_load_slugs_reads_table_column(prepare_covers, tmp_path):
    table = tmp_path / "slugs.md"
    table.write_text(
        "# Tiêu đề\n\n| STT | slug | Tên sách | Tác giả |\n|---|---|---|---|\n"
        "| 1 | `dac-nhan-tam` | Đắc Nhân Tâm | Dale Carnegie |\n"
        "| 2 | `nha-gia-kim` | Nhà Giả Kim | Paulo Coelho |\n",
        encoding="utf-8",
    )
    assert prepare_covers.load_slugs(table) == ["dac-nhan-tam", "nha-gia-kim"]


def test_prepare_writes_jpg_and_reports(prepare_covers, tmp_path):
    src = tmp_path / "goc"
    src.mkdir()
    make_striped((1000, 1000)).save(src / "a.png")
    Image.new("RGB", (800, 1200)).save(src / "b.webp", format="WEBP")
    Image.new("RGB", (100, 150)).save(src / "nho.jpg")
    Image.new("RGB", (800, 1200)).save(src / "sai-ten.jpg")
    Image.new("RGB", (800, 1200)).save(src / "trung.jpg")
    Image.new("RGB", (800, 1200)).save(src / "trung.png")
    (src / "hong.jpg").write_bytes(b"khong phai anh")
    (src / "ghi-chu.txt").write_text("x")
    out = tmp_path / "covers"

    report = prepare_covers.prepare(
        src, out, ["a", "b", "nho", "trung", "hong", "thieu"], quality=82
    )

    assert sorted(report.processed) == ["a", "b", "nho"]
    assert sorted(p.name for p in out.iterdir()) == ["a.jpg", "b.jpg", "nho.jpg"]
    with Image.open(out / "a.jpg") as image:
        assert image.format == "JPEG"
        assert image.size == (600, 900)
    with Image.open(out / "nho.jpg") as image:
        assert image.size == (100, 150)
    assert report.unknown_files == ["sai-ten.jpg"]
    assert sorted(report.duplicate_files) == ["trung.jpg", "trung.png"]
    assert report.broken_files == ["hong.jpg"]
    assert report.upscale_warnings == ["nho.jpg (100x150)"]
    assert report.missing_slugs == ["trung", "hong", "thieu"]
