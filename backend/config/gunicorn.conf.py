"""Cấu hình Gunicorn cho môi trường chạy thật (docker-compose.prod.yml, B23)."""

import os

bind = "0.0.0.0:8000"
# Mỗi worker là một tiến trình riêng, tự nạp mô hình TF-IDF/SVD vào RAM khi cần; 3 worker đủ cho
# demo trên máy cá nhân. Đổi bằng biến môi trường GUNICORN_WORKERS.
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
timeout = 60
# Ghi log truy cập và lỗi ra console (docker compose logs)
accesslog = "-"
errorlog = "-"
