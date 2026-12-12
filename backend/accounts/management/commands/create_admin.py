"""Tạo tài khoản quản trị từ biến môi trường ADMIN_EMAIL, ADMIN_PASSWORD, ADMIN_FULL_NAME."""

import os

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User, normalize_email

ENV_VARS = ("ADMIN_EMAIL", "ADMIN_PASSWORD", "ADMIN_FULL_NAME")


class Command(BaseCommand):
    help = "Tạo tài khoản quản trị từ biến môi trường (chạy lại không tạo trùng)."

    def handle(self, *args, **options):
        values = {name: (os.environ.get(name) or "").strip() for name in ENV_VARS}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise CommandError("Thiếu biến môi trường: " + ", ".join(missing))

        email = normalize_email(values["ADMIN_EMAIL"])
        if User.objects.filter(email=email).exists():
            self.stdout.write(f"Tài khoản {email} đã tồn tại, không thay đổi.")
            return

        User.objects.create_user(
            email=email,
            password=values["ADMIN_PASSWORD"],
            full_name=values["ADMIN_FULL_NAME"],
            role=User.Role.ADMIN,
        )
        self.stdout.write(self.style.SUCCESS(f"Đã tạo tài khoản quản trị {email}."))
