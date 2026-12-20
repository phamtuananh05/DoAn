# Triển khai và hướng dẫn sử dụng

Hướng dẫn cài đặt môi trường chạy thật (`docker-compose.prod.yml`) trên một máy mới, chuẩn bị dữ liệu demo và xử lý sự cố. Môi trường phát triển xem `README.md`.

## 1. Yêu cầu máy

| Hạng mục | Yêu cầu |
|---|---|
| Hệ điều hành | Windows 10/11 (Docker Desktop dùng WSL2), macOS hoặc Linux |
| Phần mềm | Docker Desktop (hoặc Docker Engine) có Docker Compose v2; Git |
| Bộ nhớ | Còn trống khoảng 4 GB RAM cho Docker; khoảng 5 GB ổ đĩa cho image và dữ liệu |
| Cổng | Cổng **80** trên máy chưa bị chương trình khác dùng (xem mục 7 nếu bị chiếm) |
| Mạng | Cần Internet ở lần build đầu tiên (tải image và thư viện) |

## 2. Thành phần

```
Trình duyệt ──HTTP :80──▶ nginx ──/api/──▶ backend (Gunicorn, 3 tiến trình) ──▶ db (PostgreSQL 16)
                           │  /media/ (ảnh bìa, đọc từ volume media)        └──▶ redis (bộ nhớ đệm, hàng đợi)
                           └─ /  (bản build React, mọi đường dẫn khác trả index.html)
                                     celery_worker, celery_beat ──▶ db, redis (huấn luyện mô hình 02:00 hằng ngày)
```

| Dịch vụ | Vai trò |
|---|---|
| `nginx` | Phục vụ bản build React; chuyển tiếp `/api/` sang Gunicorn; phục vụ `/media/`. Frontend và API **cùng nguồn** nên không cần CORS, cookie `httpOnly` hoạt động |
| `backend` | Django chạy bằng Gunicorn, `DEBUG=False`. Khi khởi động tự chạy `migrate` |
| `celery_worker`, `celery_beat` | Huấn luyện TF-IDF, SVD theo lịch và theo yêu cầu của quản trị viên |
| `db`, `redis` | Cơ sở dữ liệu, bộ nhớ đệm. **Không mở cổng ra ngoài máy** |

Dữ liệu lưu trong 3 volume: `postgres_data` (cơ sở dữ liệu), `media` (ảnh bìa), `artifacts` (mô hình đã huấn luyện). Tên dự án là `bookstore-prod` nên các volume này **tách riêng** khỏi môi trường phát triển; hai môi trường chạy song song được (phát triển dùng cổng 5173, 8000, 5432; chạy thật dùng cổng 80).

Không chạy `collectstatic`: dự án không dùng trang quản trị của Django và API chỉ trả JSON, nên không có file tĩnh nào của Django cần phục vụ.

## 3. Cài đặt

```bash
git clone <địa chỉ kho mã> bookstore
cd bookstore

# 1. Tạo file cấu hình từ mẫu, rồi sửa các giá trị "thay-..."
cp .env.prod.example .env.prod
```

Các biến cần sửa trong `.env.prod`:

| Biến | Ghi chú |
|---|---|
| `DJANGO_SECRET_KEY` | **Bắt buộc**, tối thiểu 50 ký tự. Tạo bằng `python -c "import secrets; print(secrets.token_urlsafe(50))"`. Ngắn hơn thì backend báo lỗi và không chạy |
| `POSTGRES_PASSWORD` | Mật khẩu cơ sở dữ liệu |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Tài khoản quản trị viên |
| `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD` | Tài khoản khách hàng demo (mật khẩu ≥ 8 ký tự, không toàn chữ số) |
| `SIMULATED_USER_PASSWORD` | Mật khẩu chung của 300 khách hàng mô phỏng |
| `DJANGO_ALLOWED_HOSTS` | Mặc định `localhost,127.0.0.1`. Muốn mở từ máy khác (điện thoại) trong mạng LAN thì thêm IP của máy chạy Docker |
| `REFRESH_COOKIE_SECURE` | Xem mục 5 |

```bash
# 2. Build và chạy (một lệnh). Lần đầu mất vài phút để tải image và build
docker compose -f docker-compose.prod.yml up -d --build

# 3. Kiểm tra: mọi dịch vụ "Up", backend và nginx "(healthy)"
docker compose -f docker-compose.prod.yml ps

# 4. Chuẩn bị dữ liệu demo (khoảng 10 giây)
docker compose -f docker-compose.prod.yml exec backend python manage.py setup_demo
```

Mở `http://localhost`.

### Lệnh `setup_demo`

Chạy lần lượt 7 bước, **chạy lại nhiều lần không lỗi và không tạo trùng**, không in mật khẩu:

1. `migrate`.
2. Nhập sách từ `data/books.csv`: chỉ thêm sách mới; sách đã có giữ nguyên giá, tồn kho, ảnh bìa (quản trị viên có thể đã sửa).
3. Nhập ảnh bìa từ thư mục `covers/` cạnh file CSV (`data/covers/`) bằng `import_covers`: chỉ gán cho sách chưa có ảnh. Thư mục trống thì bỏ qua (sách hiện bìa thay thế).
4. Tạo quản trị viên từ `ADMIN_*` (đã có thì giữ nguyên).
5. Tạo khách hàng demo từ `DEMO_CUSTOMER_*` (đã có thì giữ nguyên, không đổi mật khẩu).
6. Dữ liệu mô phỏng 300 khách hàng (seed 42): chưa có thì tạo; đã có thì bỏ qua.
7. Huấn luyện TF-IDF và SVD để gợi ý dùng được ngay (không phải chờ lịch 02:00).

| Tùy chọn | Ý nghĩa |
|---|---|
| `--refresh-simulated` | Xóa rồi tạo lại dữ liệu mô phỏng, mốc thời gian tính lại theo ngày chạy |
| `--users N`, `--seed S` | Số khách hàng mô phỏng, seed (mặc định 300, 42) |
| `--csv đường-dẫn` | File sách khác (mặc định `data/books.csv`) |

### Ảnh bìa

Ảnh bìa có bản quyền nên **không kèm trong repo**. Thiếu ảnh thì sách hiện bìa thay thế; hệ thống vẫn chạy bình thường.

1. Chuẩn bị ảnh trên máy phát triển theo README mục *Ảnh bìa* (đặt tên theo `docs/nhat-ky/danh-sach-slug.md`, chạy `backend/scripts/prepare_covers.py`). Kết quả là các file `data/covers/<slug>.jpg`.
2. Chép thư mục `data/covers/` sang máy chạy thật, đặt cạnh `data/books.csv`, **trước** khi chạy `setup_demo`. Thư mục `data/` được gắn chỉ đọc; ảnh được lưu vào volume `media`.
3. Chép thêm ảnh sau khi đã chạy `setup_demo`: chạy `import_covers` (mục 7). **Nếu trước đó đã tải ảnh thử qua trang quản trị**, chạy `import_covers --force` một lần để thay bằng bộ ảnh chuẩn.

## 4. Tài khoản demo

Mật khẩu lấy trong `.env.prod`, không ghi ở tài liệu.

| Vai trò | Email | Mật khẩu | Dùng để |
|---|---|---|---|
| Quản trị viên | Giá trị `ADMIN_EMAIL` (mẫu: `admin@bookstore.local`) | `ADMIN_PASSWORD` | Trang quản trị `/admin` |
| Khách hàng mới | Giá trị `DEMO_CUSTOMER_EMAIL` (mẫu: `khachthu@example.com`) | `DEMO_CUSTOMER_PASSWORD` | Trình diễn khởi đầu lạnh: gợi ý `popularity` → `preference` → `cb` → `hybrid` khi có hành vi |
| Khách hàng có lịch sử | `sim001@sim.local` … `sim300@sim.local` | `SIMULATED_USER_PASSWORD` | Gợi ý Hybrid (`source = hybrid`) |
| Khách vãng lai | (không đăng nhập) | | Cửa sổ ẩn danh |

## 5. Cookie refresh token và HTTPS

Refresh token nằm trong cookie `HttpOnly`, `SameSite=Strict`, `Path=/api/auth/`. Cờ `Secure` (chỉ gửi cookie qua HTTPS) do biến `REFRESH_COOKIE_SECURE` quyết định; **thiếu biến thì mặc định bật**.

| Cách mở website | Giá trị nên đặt |
|---|---|
| Demo qua HTTP: `http://localhost` hoặc `http://<IP LAN>` | `REFRESH_COOKIE_SECURE=0` (mẫu `.env.prod.example`) |
| Triển khai thật có HTTPS | **`REFRESH_COOKIE_SECURE=1`** (bắt buộc) |

Đặt 1 mà mở qua HTTP: Chrome, Firefox vẫn nhận cookie trên `http://localhost`, nhưng mở qua IP LAN hoặc Safari thì trình duyệt bỏ cookie, **tải lại trang sẽ mất phiên đăng nhập**.

Không cần cấu hình CORS, CSRF: Nginx đặt giao diện và API cùng nguồn; API xác thực bằng header `Authorization: Bearer`; hai API dùng cookie (`/api/auth/refresh`, `/api/auth/logout`) đã có `SameSite=Strict` và bắt buộc header `X-Requested-With`.

**Giới hạn tần suất theo IP:** Nginx ghi đè header `X-Forwarded-For` bằng IP thật của người truy cập, backend đặt `DRF_NUM_PROXIES=1` để đọc IP này. Người dùng tự gửi `X-Forwarded-For` giả cũng không lách được giới hạn đăng nhập, đăng ký, tìm kiếm.

## 6. Làm mới dữ liệu trước buổi bảo vệ

Dữ liệu mô phỏng có mốc thời gian tính theo ngày tạo (hành vi, đơn hàng nằm trong khoảng 90 ngày trước đó). Sau vài tuần, các thống kê theo khoảng thời gian (trang tổng quan mặc định 30 ngày gần nhất) sẽ thưa dần hoặc trống. Làm như sau **2–3 ngày trước buổi bảo vệ**:

```bash
# 1. Tạo lại dữ liệu mô phỏng theo ngày hiện tại và huấn luyện lại mô hình
docker compose -f docker-compose.prod.yml exec backend python manage.py setup_demo --refresh-simulated
```

- Chỉ dữ liệu của khách hàng mô phỏng (`*@sim.local`) bị xóa và tạo lại. Sách, quản trị viên, tài khoản khách demo và đơn hàng của khách hàng thật được giữ nguyên.
- Cùng seed 42 nên kết quả đánh giá thuật toán giống số liệu đã báo cáo (đã kiểm tra ở B23, xem `docs/07-kiem-thu.md` mục 8.1).

**2. Từ khóa phổ biến (7 ngày gần nhất)** chỉ lấy từ lượt tìm kiếm của khách hàng thật, cần ít nhất 2 khách hàng khác nhau; dữ liệu mô phỏng không tạo lượt tìm kiếm. Trước buổi bảo vệ (trong vòng 7 ngày):

1. Đăng nhập `khachthu`, tìm 3–4 từ khóa (ví dụ `nguyen nhat anh`, `trinh tham`, `harry potter`, `kinh te`).
2. Đăng xuất, đăng nhập `sim001@sim.local`, tìm lại các từ khóa đó.
3. Bấm vào ô tìm kiếm khi chưa gõ gì: mục *Từ khóa phổ biến* hiển thị các từ khóa trên (bộ nhớ đệm làm mới sau tối đa 10 phút).

**3. Kiểm tra nhanh:** đăng nhập từng tài khoản ở mục 4, tải lại trang (F5) vẫn giữ đăng nhập; trang chủ của `sim001` có khối *Dành cho bạn*; trang quản trị → *Mô hình gợi ý* có lần huấn luyện mới nhất `success`.

## 7. Vận hành

```bash
# Xem log
docker compose -f docker-compose.prod.yml logs -f backend nginx

# Cập nhật mã nguồn mới: build lại và khởi động lại (dữ liệu giữ nguyên; migrate tự chạy)
git pull
docker compose -f docker-compose.prod.yml up -d --build

# Dừng (giữ dữ liệu). KHÔNG thêm -v: -v xóa luôn cơ sở dữ liệu, ảnh bìa, mô hình
docker compose -f docker-compose.prod.yml down

# Sao lưu, khôi phục cơ sở dữ liệu
docker compose -f docker-compose.prod.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql
docker compose -f docker-compose.prod.yml exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < backup.sql

# Huấn luyện ngay (thay vì chờ 02:00)
docker compose -f docker-compose.prod.yml exec backend python manage.py train_recommender --model all

# Nhập thêm sách mới từ CSV; --update cập nhật nội dung sách đã có (không đổi giá, tồn kho, ảnh bìa)
docker compose -f docker-compose.prod.yml exec backend python manage.py import_books data/books.csv

# Nhập ảnh bìa từ data/covers/<slug>.jpg: chỉ sách chưa có ảnh; --dry-run xem trước; --force ghi đè ảnh đã có
docker compose -f docker-compose.prod.yml exec backend python manage.py import_covers --dry-run
docker compose -f docker-compose.prod.yml exec backend python manage.py import_covers
```

## 8. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `up` báo lỗi `port is already allocated` hoặc `bind ... :80` | Cổng 80 đang bị chương trình khác dùng (IIS, Skype, XAMPP...) | Tắt chương trình đó, hoặc sửa `docker-compose.prod.yml`: `ports: - "8080:80"` rồi mở `http://localhost:8080` |
| `backend` khởi động lại liên tục, log có `ImproperlyConfigured ... DJANGO_SECRET_KEY` | Khóa bí mật ngắn hơn 50 ký tự hoặc còn giá trị mẫu | Tạo khóa mới (mục 3), chạy lại `up -d` |
| `backend` không `healthy`, log có lỗi kết nối DB | Sai `POSTGRES_*`; hoặc đổi `POSTGRES_PASSWORD` sau khi volume DB đã tạo (PostgreSQL chỉ đặt mật khẩu ở lần tạo đầu) | Đặt lại mật khẩu cũ; nếu là máy demo mới và chấp nhận mất dữ liệu thì `down -v` rồi `up -d --build` |
| Trang trả `400 Bad Request` | Host trên thanh địa chỉ không có trong `DJANGO_ALLOWED_HOSTS` (thường khi mở bằng IP LAN) | Thêm host/IP vào `DJANGO_ALLOWED_HOSTS`, chạy `up -d` |
| Đăng nhập được nhưng tải lại trang bị đăng xuất | `REFRESH_COOKIE_SECURE=1` (hoặc thiếu biến) khi mở qua HTTP bằng IP LAN hoặc Safari | Đặt `REFRESH_COOKIE_SECURE=0` khi demo qua HTTP (mục 5), chạy `up -d` |
| Gợi ý chỉ có `popularity`, không có *Sách tương tự* | Chưa chạy `setup_demo` hoặc huấn luyện lỗi | Chạy `setup_demo`; xem trang quản trị → *Mô hình gợi ý* hoặc `train_recommender --model all` |
| Thống kê doanh thu 30 ngày gần nhất, *Từ khóa phổ biến* trống | Dữ liệu mô phỏng đã cũ; chưa có lượt tìm kiếm thật | Làm theo mục 6 |
| Tải ảnh bìa báo lỗi `413` | File lớn hơn 3 MB (Nginx chặn) | Ảnh bìa tối đa 2 MB |
| `setup_demo` báo `Thiếu biến môi trường` | `.env.prod` thiếu biến | Bổ sung theo `.env.prod.example` rồi `up -d` (tạo lại container để nhận biến) |
| Sửa `.env.prod` nhưng không có tác dụng | Container giữ biến môi trường cũ | `docker compose -f docker-compose.prod.yml up -d` (tự tạo lại container có cấu hình đổi) |
