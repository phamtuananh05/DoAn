"""Lệnh setup_demo (B23): chạy lại nhiều lần không lỗi, không trùng, không in mật khẩu.

Phần sinh dữ liệu mô phỏng và huấn luyện đã có test riêng (test_simulation, test_training); ở đây
thay bằng hàm giả để kiểm tra thứ tự điều phối, còn nhập sách và tài khoản chạy thật.
"""

import csv
from io import StringIO
from types import SimpleNamespace

import pytest
from django.core.management import CommandError, call_command

from accounts.factories import UserFactory
from accounts.models import User
from catalog.models import Book
from catalog.tests.test_import_books import HEADER, make_row
from catalog.tests.test_import_covers import write_image

pytestmark = pytest.mark.django_db

COMMAND_MODULE = "recommendations.management.commands.setup_demo"
PASSWORDS = {
    "ADMIN_PASSWORD": "MatKhauQuanTri@1",
    "DEMO_CUSTOMER_PASSWORD": "MatKhauKhach@1",
    "SIMULATED_USER_PASSWORD": "MatKhauGia@1",
}
ENV = {
    "ADMIN_EMAIL": "quantri@example.com",
    "ADMIN_FULL_NAME": "Quản trị viên",
    "DEMO_CUSTOMER_EMAIL": "KhachThu@Example.com",
    "DEMO_CUSTOMER_FULL_NAME": "Khách Thử",
    **PASSWORDS,
}


@pytest.fixture
def demo_env(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def books_csv(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"
    path = tmp_path / "books.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows([make_row(title=f"Sách {i}", authors=f"Tác giả {i}") for i in range(3)])
    return path


@pytest.fixture
def calls(monkeypatch):
    """Thay sinh/xóa dữ liệu mô phỏng và huấn luyện bằng hàm giả, ghi lại thứ tự gọi."""
    log = []

    def fake_generate(*, password, user_count, seed):
        log.append(("generate", user_count, seed))
        assert password == PASSWORDS["SIMULATED_USER_PASSWORD"]
        UserFactory(email="sim001@sim.local", is_simulated=True)
        return SimpleNamespace(counts={"users": 1})

    def fake_clear():
        log.append(("clear",))
        User.objects.filter(is_simulated=True).delete()
        return {}

    def fake_train_now(model_types, trigger):
        log.append(("train", tuple(model_types)))
        return [SimpleNamespace(model_type=t, id=i) for i, t in enumerate(model_types, 1)], []

    monkeypatch.setattr(f"{COMMAND_MODULE}.generate_simulated_data", fake_generate)
    monkeypatch.setattr(f"{COMMAND_MODULE}.clear_simulated_data", fake_clear)
    monkeypatch.setattr(f"{COMMAND_MODULE}.training.train_now", fake_train_now)
    return log


def run(books_csv, *args) -> str:
    out = StringIO()
    call_command("setup_demo", "--csv", str(books_csv), *args, stdout=out)
    return out.getvalue()


def test_missing_env_fails_before_any_change(monkeypatch, books_csv, calls):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("DEMO_CUSTOMER_PASSWORD")
    with pytest.raises(CommandError, match="DEMO_CUSTOMER_PASSWORD"):
        run(books_csv)
    assert not Book.objects.exists()
    assert not User.objects.exists()
    assert calls == []


def test_first_run_sets_up_everything(demo_env, books_csv, calls):
    out = run(books_csv)

    assert Book.objects.count() == 3
    admin = User.objects.get(email="quantri@example.com")
    assert admin.role == User.Role.ADMIN
    customer = User.objects.get(email="khachthu@example.com")
    assert customer.role == User.Role.CUSTOMER
    assert customer.check_password(PASSWORDS["DEMO_CUSTOMER_PASSWORD"])
    assert calls == [("generate", 300, 42), ("train", ("tfidf", "svd"))]
    assert "Hoàn tất setup_demo" in out
    for password in PASSWORDS.values():
        assert password not in out


def test_rerun_is_idempotent(demo_env, books_csv, calls):
    run(books_csv)
    calls.clear()
    out = run(books_csv)

    assert Book.objects.count() == 3
    assert User.objects.filter(email="khachthu@example.com").count() == 1
    assert User.objects.filter(email="quantri@example.com").count() == 1
    # Đã có dữ liệu mô phỏng: không sinh lại, vẫn huấn luyện
    assert calls == [("train", ("tfidf", "svd"))]
    assert "bỏ qua" in out


def test_existing_demo_customer_is_kept(demo_env, books_csv, calls):
    # Đã tự đăng ký ở kịch bản kiểm thử KB-UC07-01, có thể với mật khẩu khác
    UserFactory(email="khachthu@example.com", full_name="Tên tự đặt", password="KhacMatKhau@9")

    out = run(books_csv)

    customer = User.objects.get(email="khachthu@example.com")
    assert customer.check_password("KhacMatKhau@9")
    assert customer.full_name == "Tên tự đặt"
    assert "đã tồn tại, giữ nguyên" in out


def test_refresh_simulated_clears_then_generates(demo_env, books_csv, calls):
    run(books_csv)
    calls.clear()
    run(books_csv, "--refresh-simulated", "--users", "120", "--seed", "7")
    assert calls == [("clear",), ("generate", 120, 7), ("train", ("tfidf", "svd"))]


def test_training_error_fails_command(demo_env, books_csv, calls, monkeypatch):
    monkeypatch.setattr(
        f"{COMMAND_MODULE}.training.train_now", lambda types, trigger: ([], ["svd: thiếu dữ liệu"])
    )
    with pytest.raises(CommandError, match="thiếu dữ liệu"):
        run(books_csv)


def test_invalid_demo_customer_password_fails(demo_env, books_csv, calls, monkeypatch):
    monkeypatch.setenv("DEMO_CUSTOMER_PASSWORD", "1234")
    with pytest.raises(CommandError, match="khách demo"):
        run(books_csv)
    assert not User.objects.filter(email="khachthu@example.com").exists()


def test_imports_covers_after_books(demo_env, books_csv, calls):
    # Ảnh đặt tên theo slug, nằm ở covers/ cạnh file CSV (như data/covers)
    write_image(books_csv.parent / "covers" / "sach-0.jpg")

    out = run(books_csv)

    assert "[3/7] Nhập ảnh bìa" in out
    covered = Book.objects.exclude(cover_image="")
    assert list(covered.values_list("slug", flat=True)) == ["sach-0"]
    assert out.index("Nhập ảnh bìa") < out.index("Tài khoản quản trị")


def test_rerun_keeps_existing_covers(demo_env, books_csv, calls):
    write_image(books_csv.parent / "covers" / "sach-0.jpg")
    run(books_csv)
    first = Book.objects.get(slug="sach-0").cover_image.name

    out = run(books_csv)

    # Không dùng --force: sách đã có ảnh giữ nguyên
    assert Book.objects.get(slug="sach-0").cover_image.name == first
    assert "1 bỏ qua" in out


def test_skips_covers_when_directory_empty(demo_env, books_csv, calls):
    (books_csv.parent / "covers").mkdir()
    (books_csv.parent / "covers" / ".gitkeep").write_text("")

    out = run(books_csv)

    assert "Không có ảnh trong" in out
    assert not Book.objects.exclude(cover_image="").exists()
    assert "Hoàn tất setup_demo" in out
