import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
# Đọc cấu hình Celery từ settings, các khóa có tiền tố CELERY_
app.config_from_object("django.conf:settings", namespace="CELERY")
# Tự tìm tasks.py trong các app đã cài
app.autodiscover_tasks()
