# Kế hoạch B23: Đóng gói chạy thật và hướng dẫn

## Bối cảnh

B01–B22 chỉ chạy bằng `docker-compose.yml` (runserver, Vite dev server). B23 (`docs/05-ke-hoach.md` dòng 270) cần môi trường chạy thật: Gunicorn + Nginx, `DEBUG=False`, lệnh `setup_demo` một phát, README. Tiêu chí: máy mới chỉ cần `docker compose -f docker-compose.prod.yml up -d --build` và `setup_demo` là demo được; đăng nhập, tải lại trang vẫn giữ phiên (tiêu chí đề cương số 6).

Đồng thời xử lý các vấn đề còn treo trong nhật ký: IP sau Nginx (B04, B18), `client_max_body_size` (B09a), `import_books` ghi đè dữ liệu (du-lieu-sach.md), `setup_demo` khi `khachthu@example.com` đã tồn tại (B22), huấn luyện `all` sau khi sinh dữ liệu (B14, B16, B19, B21d).

## Quyết định đã chốt với người dùng

| Vấn đề | Quyết định |
|---|---|
| Từ khóa phổ biến 7 ngày | Dữ liệu mô phỏng không sinh `search_logs`; **không đổi thiết kế**. Tài liệu triển khai hướng dẫn: trước buổi bảo vệ, đăng nhập 2 tài khoản (khachthu, sim001) tìm vài từ khóa. |
| Cookie `Secure` | `settings.py`: `REFRESH_COOKIE_SECURE` **mặc định True** khi thiếu biến. `.env.prod.example` ghi `REFRESH_COOKIE_SECURE=0` kèm chú thích "chỉ dùng khi demo qua HTTP (localhost/IP LAN); triển khai thật có HTTPS phải đặt 1". `HttpOnly`, `SameSite=Strict` giữ nguyên. Có test "thiếu biến → Secure bật". |
| `import_books` | Mặc định **chỉ tạo sách mới**, sách đã có giữ nguyên hoàn toàn. `--update`: chỉ cập nhật nội dung (mô tả, NXB, năm, số trang, tác giả, thể loại); **không bao giờ** đụng `price`, `stock`, `cover_image`, `is_active`. Cập nhật B03 trong `05-ke-hoach.md`. |
| Prod và dev | Chạy **song song, tách riêng**: `name: bookstore-prod` → volume, mạng riêng; `.env.prod`; Nginx cổng 80; không mở cổng DB, backend, Redis. Dev giữ 5173/8000/5432, dữ liệu dev không bị đụng. |

## 1. `docker-compose.prod.yml`

```
name: bookstore-prod
x-backend-common: build {context: ./backend, dockerfile: Dockerfile.prod}, env_file: .env.prod,
  volumes: media:/app/media, artifacts:/app/artifacts, ./data:/app/data:ro, restart: unless-stopped
services:
  db        postgres:16-alpine, volume postgres_data, healthcheck pg_isready, KHÔNG ports
  redis     redis:7-alpine, healthcheck redis-cli ping
  backend   command: sh -c "python manage.py migrate --noinput && exec gunicorn -c config/gunicorn.conf.py config.wsgi"
            healthcheck: python urllib GET http://127.0.0.1:8000/api/health; depends db, redis healthy
  celery_worker  celery -A config worker -l info --concurrency 2; depends backend healthy (migrate xong)
  celery_beat    celery -A config beat -l info -s /tmp/celerybeat-schedule; depends backend healthy
  nginx     build {context: ./frontend, dockerfile: Dockerfile.prod}; ports "80:80";
            volumes media:/srv/media:ro; depends backend healthy; healthcheck wget http://127.0.0.1/
volumes: postgres_data, media, artifacts
```

- **Gunicorn** (`backend/config/gunicorn.conf.py`, đọc env): `workers = GUNICORN_WORKERS` (mặc định **3**, theo 2×CPU+1 nhưng giới hạn vì mỗi worker nạp mô hình TF-IDF/SVD vào RAM), `bind 0.0.0.0:8000`, `timeout 60`, `accesslog "-"`. Dùng file cấu hình Python thay cho script `.sh` để tránh lỗi CRLF trên Windows.
- **migrate** tự chạy khi backend khởi động; celery phụ thuộc backend healthy nên không chạy trước migrate.
- **collectstatic: không cần, không chạy.** Không cài `django.contrib.admin`, DRF chỉ dùng `JSONRenderer` → không có file tĩnh Django nào được phục vụ; giao diện do Nginx phục vụ từ bản build. Ghi lý do trong nhật ký.
- **`backend/Dockerfile.prod`**: `python:3.12-slim`, chỉ cài `requirements.txt` (thêm `gunicorn` vào file này), tạo user không phải root `app`, tạo sẵn `/app/media`, `/app/artifacts` thuộc `app` (volume mới nhận quyền này), `USER app`.
- **`backend/.dockerignore`**: `media/`, `artifacts/`, `data/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `htmlcov/`, `.coverage`.
- **`frontend/Dockerfile.prod`** nhiều giai đoạn: `node:24-alpine` (`npm ci`, `npm run build` = `tsc -b && vite build`) → `nginx:stable-alpine` chép `dist/` vào `/usr/share/nginx/html` và `nginx/default.conf`.
- **`frontend/.dockerignore`**: `node_modules/`, `dist/`, `coverage/`.
- **`frontend/nginx/default.conf`**:
  - `client_max_body_size 3m` (B09a); `gzip on` cho js/css/json/svg.
  - `location /api/` → `proxy_pass http://backend:8000`; `proxy_set_header Host $host`; **`X-Forwarded-For $remote_addr`** (ghi đè, không nối); `X-Forwarded-Proto $scheme`; `proxy_read_timeout 60s`.
  - `location /media/` → `alias /srv/media/`, `expires 7d`.
  - `location /assets/` → cache 1 năm `immutable` (tên file có hash).
  - `location /` → `try_files $uri /index.html` (SPA); `index.html` gửi `Cache-Control: no-cache`.
  - Header `X-Content-Type-Options nosniff`, `Referrer-Policy same-origin`.

## 2. Cấu hình chạy thật

- `settings.py`:
  - `REFRESH_COOKIE["SECURE"] = env.bool("REFRESH_COOKIE_SECURE", default=True)`.
  - Khi `DEBUG=False`: `DJANGO_SECRET_KEY` bắt buộc dài ≥ 50 ký tự và khác giá trị mẫu, nếu không thì `ImproperlyConfigured` (thông báo tiếng Việt). Thiếu biến thì đã lỗi sẵn do `env(...)`.
  - `DEBUG` vẫn mặc định False; `ALLOWED_HOSTS` từ env.
- **CORS, CSRF: không cần.** Nginx đặt frontend và API cùng nguồn; xác thực bằng Bearer (không SessionAuthentication, không CsrfViewMiddleware); refresh/logout đã có `SameSite=Strict` + bắt buộc `X-Requested-With`. Ghi rõ trong tài liệu.
- **`.env.prod.example`** (không có giá trị thật): `DJANGO_SECRET_KEY` (hướng dẫn sinh), `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1` (+ ghi chú thêm IP LAN; healthcheck dùng `127.0.0.1`), `REFRESH_COOKIE_SECURE=0` kèm chú thích đã chốt, `DRF_NUM_PROXIES=1`, `GUNICORN_WORKERS=3`, `POSTGRES_*` (mật khẩu thay), `REDIS_URL`, `CELERY_BROKER_URL`, `RECOMMENDER_DAILY_TRAINING_TIME=02:00`, `ADMIN_*`, `DEMO_CUSTOMER_EMAIL/PASSWORD/FULL_NAME`, `SIMULATED_USER_PASSWORD`.
- `.env.example` (dev): thêm `DEMO_CUSTOMER_FULL_NAME`; giữ `REFRESH_COOKIE_SECURE=0` (ghi chú: thiếu biến thì mặc định bật).
- `.gitignore`: thêm `.env.prod`.

## 3. Vấn đề còn lại từ nhật ký

**(a) IP sau Nginx.** Nginx ghi đè `X-Forwarded-For $remote_addr`, `.env.prod` đặt `DRF_NUM_PROXIES=1` (DRF lấy phần tử cuối của XFF). Không mở cổng backend ra ngoài nên client không gửi thẳng XFF tới Gunicorn được. Test mới `accounts/tests/test_throttle.py` (dùng `override_settings` cho `REST_FRAMEWORK["NUM_PROXIES"]`):
- `NUM_PROXIES=1`: 10 lần sai với XFF `1.1.1.1` → lần 11 bị 429; XFF `2.2.2.2` → 200 (khách khác sau Nginx không bị chặn chung).
- `NUM_PROXIES=1`, client giả mạo `9.9.9.9, 1.1.1.1` → vẫn tính `1.1.1.1` → 429.
- `NUM_PROXIES=0`: đổi XFF không lách được giới hạn (dùng `REMOTE_ADDR`).
- Kiểm tra thật qua Nginx bằng curl (mục 6).

**(b) `import_books`** (`catalog/services.py::_save_book`, `import_books_from_csv`; command `catalog/management/commands/import_books.py`):
- Tham số `update: bool = False`. Sách đã có (nhận diện title + tác giả đầu như cũ): không `--update` → bỏ qua, đếm `skipped`; có `--update` → chỉ ghi `description`, `publisher`, `publish_year`, `pages`, tác giả (`set_book_authors`), thể loại; gọi `notify_books_content_changed_on_commit` cho sách thay đổi. Sách mới: tạo đủ như cũ (kể cả giá, tồn kho, ảnh bìa).
- Ảnh bìa chỉ chép khi tạo sách mới.
- Kết quả in: `x sách mới, y bỏ qua (đã có), z cập nhật`.
- Sửa test cũ trong `catalog/tests/test_import_books.py` đang kỳ vọng ghi đè; thêm test: chạy lại không đổi `price/stock/cover_image/description/updated_at`; `--update` đổi mô tả, thể loại nhưng giữ giá, tồn kho, ảnh bìa, `is_active`; sách mới vẫn được tạo khi chạy lại.

**(c) Tài khoản khách demo đã tồn tại**: `setup_demo` giữ nguyên tài khoản (không đổi mật khẩu, không lỗi), in "đã tồn tại, giữ nguyên".

## 4. Lệnh `setup_demo`

- Vị trí: `recommendations/management/commands/setup_demo.py` (điều phối); logic tạo khách demo ở `accounts/services.py::ensure_demo_customer(email, password, full_name) -> (user, created)` (dùng `validate_person_name`, `normalize_email`).
- Kiểm tra trước mọi thao tác: `ADMIN_*`, `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD`, `SIMULATED_USER_PASSWORD` đủ, thiếu thì `CommandError`, chưa làm gì.
- Các bước (in tiêu đề từng bước, không in mật khẩu):
  1. `migrate --noinput`.
  2. `import_books <--csv, mặc định data/books.csv>` (chỉ tạo sách mới).
  3. `create_admin` (đã có thì giữ nguyên, như hiện tại).
  4. `ensure_demo_customer` (`DEMO_CUSTOMER_FULL_NAME` mặc định "Khách Thử").
  5. Dữ liệu mô phỏng: đã có → bỏ qua (in gợi ý dùng `--refresh-simulated`); chưa có → `generate_simulated_data`; `--refresh-simulated` → `clear_simulated_data` rồi `generate_simulated_data` (mốc thời gian tính lại theo hiện tại → thống kê 90 ngày mới). Truyền `--users`, `--seed` (mặc định 300, 42 như B13).
  6. `train_recommender --model all` (`training.train_now`); có lỗi → `CommandError`.
- Chạy lại nhiều lần không lỗi, không tạo trùng.
- Test `recommendations/tests/test_setup_demo.py` (mock phần sinh dữ liệu và huấn luyện nặng, dùng CSV tạm nhỏ): thiếu biến → lỗi, DB không đổi; chạy 2 lần không lỗi, không trùng sách/tài khoản; khách demo có sẵn (mật khẩu khác) → giữ nguyên mật khẩu; đã có dữ liệu mô phỏng → không gọi generate; `--refresh-simulated` → gọi clear rồi generate; output không chứa mật khẩu. Test `accounts`: `ensure_demo_customer` tạo mới / đã tồn tại.
- Test cookie: chạy `python -c` trong subprocess không có `REFRESH_COOKIE_SECURE` → `REFRESH_COOKIE["SECURE"] is True`; và `DEBUG=0` với khóa ngắn → lỗi `ImproperlyConfigured`.

## 5. Tài liệu

- **`README.md`** (mới, B23 yêu cầu): giới thiệu ngắn, công nghệ, chạy môi trường phát triển, chạy thật (một lệnh + `setup_demo`), tài khoản demo (email, không mật khẩu — lấy từ `.env.prod`), trỏ tới `docs/08-trien-khai.md` và các tài liệu khác.
- **`docs/08-trien-khai.md`** (mới): yêu cầu máy (Docker Desktop, RAM ≥ 4 GB trống, cổng 80 trống, Windows/WSL2); các bước cài đặt; sơ đồ dịch vụ; biến `.env.prod`; tài khoản demo; **làm mới dữ liệu trước buổi bảo vệ** (2–3 ngày trước: `setup_demo --refresh-simulated`, rồi 2 tài khoản tìm vài từ khóa cho mục từ khóa phổ biến 7 ngày; nhắc rằng tài khoản khachthu và đơn thật được giữ); sao lưu/khôi phục (`pg_dump`); cập nhật code (`up -d --build`); dừng (`down`, **không `-v`**); xử lý sự cố (cổng 80 bận → đổi `"8080:80"`; 400 Bad Request → thiếu host trong `DJANGO_ALLOWED_HOSTS`; tải lại mất phiên → `REFRESH_COOKIE_SECURE`/HTTPS/IP LAN; container unhealthy → `logs`; gợi ý chỉ Popularity → chưa huấn luyện; `SECRET_KEY` ngắn).
- Cập nhật: `CLAUDE.md` (bảng tài liệu thêm 08; lệnh `setup_demo [--refresh-simulated]`, `import_books --update`, lệnh prod), `docs/05-ke-hoach.md` (B03 dòng 83 theo hành vi mới; B23 `[x]`), `docs/07-kiem-thu.md` (số test mới, tiêu chí 6 → Đạt, nếu đo lại latency qua Gunicorn thì ghi), `docs/02-database.md` dòng 130 nếu có nhắc cách nhập lại sách.
- Nhật ký `docs/nhat-ky/B23.md` đủ 6 mục; commit `B23: Đóng gói chạy thật và hướng dẫn` (không dòng Co-Authored-By).

## 6. Kiểm tra

1. `docker compose exec backend pytest`, `ruff format --check`, `ruff check`; `docker compose exec frontend npm run test`, `lint`, `typecheck` — tất cả đạt.
2. Tạo `.env.prod` từ mẫu (khóa ngẫu nhiên, không commit). `docker compose -f docker-compose.prod.yml up -d --build` → `ps`: mọi dịch vụ healthy; log backend có migrate và Gunicorn 3 worker. `docker compose ps` (dev) vẫn chạy, số sách/người dùng DB dev không đổi.
3. `docker compose -f docker-compose.prod.yml exec backend python manage.py setup_demo` (ghi thời gian), chạy lần 2 → không lỗi; `--refresh-simulated` → không lỗi.
4. Qua Nginx (`http://localhost`): `/` trả index; `/books/<slug>` trả index (SPA); `/api/health`, `/api/books` 200; `/api/khong-co` → JSON 404 không traceback (DEBUG tắt); ảnh bìa: quản trị viên tải ảnh qua API → `GET /media/covers/...` 200; ảnh > 3 MB → 413 từ Nginx.
5. Phiên: `POST /api/auth/login` → `Set-Cookie refresh_token; HttpOnly; SameSite=Strict; Path=/api/auth/` (không body refresh); `POST /api/auth/refresh` kèm cookie + `X-Requested-With` → 200 (mô phỏng tải lại trang).
6. Gợi ý: `/api/recommendations/home` với sim001 → `source` hybrid; với khachthu (mới) → popularity/preference; khách vãng lai → không rỗng.
7. Throttle qua Nginx: 10 lần đăng nhập sai, mỗi lần gửi XFF giả khác nhau → lần 11 vẫn 429.
8. Nhờ người dùng kiểm tra trên trình duyệt: đăng nhập, F5 giữ phiên, xem gợi ý, giao diện điện thoại.
9. **Bằng chứng tái lập:** sau `setup_demo` trên bản prod (DB mới, seed 42), chạy `docker compose -f docker-compose.prod.yml exec backend python manage.py evaluate_recommender --output-dir /tmp/eval-b23` (lệnh đã có `--output-dir`; chỉ đọc DB; có `MSYS_NO_PATHCONV=1` nếu chạy từ Git Bash). Đọc JSON kết quả trong container, so RMSE SVD, P@10, R@10 của 4 phương pháp với `backend/reports/` đã commit. Ghi bảng đối chiếu (giá trị, chênh lệch, giải thích nếu khác, ví dụ id sách khác do thứ tự nhập) vào `docs/nhat-ky/B23.md` và `docs/07-kiem-thu.md`. **Không ghi đè `backend/reports/`** (thư mục tạm trong container, không gắn ra host).
10. (Tùy chọn) đo lại latency qua Gunicorn bằng `measure_recommendation_latency.py` với `LATENCY_BASE_URL`.
