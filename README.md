# Website bán sách có gợi ý cá nhân hóa

Đồ án tốt nghiệp *"Xây dựng hệ thống bán hàng với cơ chế gợi ý sản phẩm cá nhân hóa"*: website bán sách trực tuyến với 3 vai trò (khách vãng lai, khách hàng, quản trị viên) và cơ chế gợi ý **Hybrid Filtering**, kết hợp Content-based Filtering (TF-IDF) và Collaborative Filtering (SVD/PureSVD), trọng số thay đổi theo lượng dữ liệu của từng người dùng; kèm gợi ý trong tìm kiếm.

| Thành phần | Công nghệ |
|---|---|
| Backend | Python 3.12, Django, Django REST Framework, SimpleJWT, Gunicorn |
| Frontend | React, Vite, TypeScript, Tailwind CSS, Axios |
| Cơ sở dữ liệu | PostgreSQL 16 (extension `unaccent`) |
| Gợi ý | pandas, scikit-learn (TF-IDF), Surprise (SVD), RapidFuzz |
| Tác vụ nền, bộ nhớ đệm | Celery, Celery Beat, Redis |
| Triển khai | Docker Compose, Nginx |

## Chạy thật (demo)

Yêu cầu: Docker Desktop (Compose v2), cổng 80 còn trống. Hướng dẫn đầy đủ, xử lý sự cố: [`docs/08-trien-khai.md`](docs/08-trien-khai.md).

```bash
cp .env.prod.example .env.prod        # sửa các giá trị "thay-...", DJANGO_SECRET_KEY ≥ 50 ký tự
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend python manage.py setup_demo
```

Mở `http://localhost`. `setup_demo` nhập 161 sách, nhập ảnh bìa nếu có trong `data/covers/` (xem mục *Ảnh bìa*), tạo quản trị viên, khách hàng demo, 300 khách hàng mô phỏng và huấn luyện mô hình gợi ý; chạy lại nhiều lần không lỗi. Trước buổi bảo vệ vài ngày, chạy `setup_demo --refresh-simulated` để làm mới dữ liệu theo ngày hiện tại (xem `docs/08-trien-khai.md` mục 6).

### Tài khoản demo

Mật khẩu đặt trong `.env.prod`, không ghi ở đây.

| Vai trò | Email | Biến mật khẩu |
|---|---|---|
| Quản trị viên | `ADMIN_EMAIL` (mẫu `admin@bookstore.local`) | `ADMIN_PASSWORD` |
| Khách hàng mới (khởi đầu lạnh) | `DEMO_CUSTOMER_EMAIL` (mẫu `khachthu@example.com`) | `DEMO_CUSTOMER_PASSWORD` |
| Khách hàng có lịch sử (Hybrid) | `sim001@sim.local` … `sim300@sim.local` | `SIMULATED_USER_PASSWORD` |

## Môi trường phát triển

Django `runserver` và Vite dev server, tự nạp lại khi sửa code.

```bash
cp .env.example .env                  # sửa các giá trị "thay-..."
docker compose up -d
docker compose exec backend python manage.py setup_demo
```

| Địa chỉ | Dịch vụ |
|---|---|
| `http://localhost:5173` | Frontend (Vite chuyển tiếp `/api`, `/media` sang backend) |
| `http://localhost:8000/api/health` | Backend |
| `localhost:5432` | PostgreSQL (xem bằng DBeaver) |

Kiểm thử:

```bash
docker compose exec backend pytest
docker compose exec frontend npm run test
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
```

Hai môi trường dùng volume riêng (dự án `bookstore` và `bookstore-prod`), chạy song song được. Danh sách lệnh đầy đủ: [`CLAUDE.md`](CLAUDE.md).

## Ảnh bìa

Ảnh bìa có bản quyền nên **không kèm trong repo** (`data/covers/` chỉ có `.gitkeep`). Thiếu ảnh thì sách hiện bìa thay thế (khung màu kèm tên sách). Muốn có ảnh thật:

1. Đặt tên ảnh gốc theo slug sách trong [`docs/nhat-ky/danh-sach-slug.md`](docs/nhat-ky/danh-sach-slug.md), ví dụ `dac-nhan-tam.jpg` (nhận `.jpg`, `.png`, `.webp`).
2. Chuẩn bị ảnh trên máy host (cần Python và Pillow: `pip install Pillow`). Script cắt giữa về tỉ lệ 2:3, thu về rộng 600px, lưu `data/covers/<slug>.jpg`, báo file sai tên và sách chưa có ảnh:

   ```bash
   python backend/scripts/prepare_covers.py <thư mục ảnh gốc>
   ```

   Máy không có Python thì chạy bằng container (trong container `data/` chỉ đọc nên phải gắn riêng thư mục ra):

   ```bash
   docker compose run --rm --no-deps -v "<thư mục ảnh gốc>:/src:ro" -v "./data/covers:/out" -v "./docs:/docs:ro" backend python scripts/prepare_covers.py /src --out /out --slugs /docs/nhat-ky/danh-sach-slug.md
   ```

3. Nhập vào hệ thống. `setup_demo` tự chạy bước này; chạy riêng thì:

   ```bash
   docker compose exec backend python manage.py import_covers --dry-run   # xem trước, không ghi gì
   docker compose exec backend python manage.py import_covers             # chỉ gán cho sách chưa có ảnh
   ```

   Ảnh qua cùng bước kiểm tra như khi tải lên ở trang quản trị (JPG/PNG/WebP, tối đa 2 MB). **Nếu trước đó đã tải ảnh thử qua trang quản trị**, chạy `import_covers --force` một lần để thay bằng bộ ảnh chuẩn.

Máy chạy thật: chép thư mục `data/covers/` đã chuẩn bị sang rồi chạy `setup_demo` (xem `docs/08-trien-khai.md` mục 3).

## Tài liệu

| File | Nội dung |
|---|---|
| [`docs/01-yeu-cau.md`](docs/01-yeu-cau.md) | Tác nhân, Use Case, quy tắc nghiệp vụ |
| [`docs/02-database.md`](docs/02-database.md) | Cơ sở dữ liệu |
| [`docs/03-api.md`](docs/03-api.md) | API, xác thực |
| [`docs/04-goi-y.md`](docs/04-goi-y.md) | Thuật toán gợi ý, đánh giá |
| [`docs/05-ke-hoach.md`](docs/05-ke-hoach.md) | Kế hoạch các bước B01–B23 |
| [`docs/06-giao-dien.md`](docs/06-giao-dien.md) | Định hướng giao diện |
| [`docs/07-kiem-thu.md`](docs/07-kiem-thu.md) | Kịch bản và kết quả kiểm thử |
| [`docs/08-trien-khai.md`](docs/08-trien-khai.md) | Triển khai, tài khoản demo, xử lý sự cố |
| `docs/nhat-ky/` | Nhật ký từng bước |
| `backend/reports/` | Kết quả đánh giá thuật toán gợi ý |
