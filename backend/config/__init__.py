# Nạp ứng dụng Celery khi Django khởi động để @shared_task dùng đúng app
from .celery import app as celery_app

__all__ = ("celery_app",)
