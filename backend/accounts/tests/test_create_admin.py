import pytest
from django.core.management import CommandError, call_command

from accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_env(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "Admin@Bookstore.local")
    monkeypatch.setenv("ADMIN_PASSWORD", "MatKhau@QuanTri1")
    monkeypatch.setenv("ADMIN_FULL_NAME", "Quản trị viên")


def test_create_admin(admin_env):
    call_command("create_admin")
    admin = User.objects.get()
    assert admin.email == "admin@bookstore.local"
    assert admin.role == User.Role.ADMIN
    assert admin.full_name == "Quản trị viên"
    assert admin.check_password("MatKhau@QuanTri1")


def test_create_admin_twice_does_not_duplicate(admin_env, capsys):
    call_command("create_admin")
    call_command("create_admin")
    assert User.objects.count() == 1
    assert "đã tồn tại" in capsys.readouterr().out


def test_create_admin_missing_env(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "admin@bookstore.local")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.setenv("ADMIN_FULL_NAME", "")
    with pytest.raises(CommandError, match="ADMIN_PASSWORD, ADMIN_FULL_NAME"):
        call_command("create_admin")
    assert User.objects.count() == 0
