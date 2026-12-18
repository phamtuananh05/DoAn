"""Đo thời gian phản hồi các API gợi ý khi đã có bộ nhớ đệm (B22, tiêu chí hiệu năng). Chỉ đọc DB.

Chạy từ thư mục gốc repo, khi môi trường phát triển đang chạy:
    docker compose exec -T backend python manage.py shell \\
        < backend/scripts/measure_recommendation_latency.py

Tùy chọn qua biến môi trường (đặt bằng `docker compose exec -e TEN=GIA_TRI ...`):
    LATENCY_REPEAT   số lần đo mỗi API sau lần làm nóng (mặc định 20)
    LATENCY_BASE_URL địa chỉ backend nhìn từ trong container (mặc định http://localhost:8000)

Cách đo:
- Gửi request HTTP thật tới `runserver` (qua urllib), đo thời gian tới khi nhận đủ body.
- Mỗi API gọi 1 lần làm nóng (tạo bộ nhớ đệm nếu chưa có), rồi gọi LATENCY_REPEAT lần, in trung
  vị, p95, lớn nhất (ms) và `source`.
- Khách hàng dùng access token tạo trong bộ nhớ (`AccessToken.for_user`), không gọi
  `/api/auth/login`, nên không ghi refresh token hay `last_login`. Các API được đo đều là GET và
  không ghi hành vi (04-goi-y.md mục 3.4, 7); không đo `/api/books/{slug}` vì API đó ghi lượt xem.
- Số đo gồm cả chi phí của `runserver` (một tiến trình, chế độ DEBUG), nên cao hơn khi chạy thật.
"""

import json
import os
import statistics
import time
import urllib.parse
import urllib.request

from django.db.models import Count
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import User
from catalog.models import Book

BASE_URL = os.environ.get("LATENCY_BASE_URL", "http://localhost:8000")
REPEAT = int(os.environ.get("LATENCY_REPEAT", "20"))


def call(path, token=None):
    request = urllib.request.Request(BASE_URL + path)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read()
        status = response.status
    elapsed_ms = (time.perf_counter() - started) * 1000
    return status, elapsed_ms, json.loads(body)


def describe(data):
    source = data.get("source") or data.get("recommended_source") or "-"
    results = data.get("results")
    count = len(results) if isinstance(results, list) else "-"
    return source, count


def measure(label, path, token=None):
    status, first_ms, data = call(path, token)
    source, count = describe(data)
    timings = []
    for _ in range(REPEAT):
        status, elapsed_ms, data = call(path, token)
        timings.append(elapsed_ms)
    timings.sort()
    p95 = timings[max(0, int(round(0.95 * len(timings))) - 1)]
    print(
        f"| {label} | `{path}` | {status} | {source} | {count} | {first_ms:.0f} | "
        f"{statistics.median(timings):.0f} | {p95:.0f} | {timings[-1]:.0f} |"
    )


def main():
    customers = User.objects.filter(role="customer", is_active=True)
    sim_user = customers.filter(email="sim001@sim.local").first()
    new_user = customers.annotate(n=Count("interactions")).filter(n=0).order_by("id").first()
    book = Book.objects.filter(is_active=True, stock__gt=0).order_by("-sold_count", "id").first()
    cart_ids = ",".join(
        str(pk)
        for pk in Book.objects.filter(is_active=True, stock__gt=0)
        .order_by("-sold_count", "id")
        .values_list("id", flat=True)[:3]
    )
    category_ids = "1,2"
    keyword = urllib.parse.quote("nha")

    print(f"Đo {REPEAT} lần mỗi API sau 1 lần làm nóng; sách mẫu: {book.slug}\n")
    print(
        "| Đối tượng | API | HTTP | source | Số sách | Lần đầu (ms) "
        "| Trung vị (ms) | p95 (ms) | Lớn nhất (ms) |"
    )
    print("|---|---|---|---|---|---|---|---|---|")

    measure("Khách vãng lai, chưa chọn thể loại", "/api/recommendations/home")
    measure(
        "Khách vãng lai, đã chọn thể loại", f"/api/recommendations/home?category_ids={category_ids}"
    )
    measure("Khách vãng lai", "/api/recommendations/popular?type=bestseller")
    measure("Khách vãng lai", "/api/recommendations/popular?type=top_rated")
    measure("Khách vãng lai", f"/api/books/{book.slug}/similar")
    measure("Khách vãng lai", f"/api/books/{book.slug}/also-liked")
    measure("Khách vãng lai (3 sách trong giỏ)", f"/api/recommendations/cart?book_ids={cart_ids}")
    measure("Khách vãng lai, ô tìm kiếm trống", "/api/search/suggestions?q=")
    measure("Khách vãng lai, đang gõ", f"/api/search/suggestions?q={keyword}")

    if sim_user:
        token = str(AccessToken.for_user(sim_user))
        measure("Khách hàng sim001 (có lịch sử)", "/api/recommendations/home", token)
        measure("Khách hàng sim001", "/api/recommendations/cart", token)
        measure("Khách hàng sim001", f"/api/books/{book.slug}/similar", token)
    else:
        print("\nKhông có sim001@sim.local: bỏ qua khách hàng có lịch sử.")

    if new_user:
        token = str(AccessToken.for_user(new_user))
        measure(
            f"Khách hàng mới (id {new_user.id}, 0 tương tác)", "/api/recommendations/home", token
        )
    else:
        print("\nKhông có khách hàng 0 tương tác: bỏ qua khách hàng mới.")


main()
