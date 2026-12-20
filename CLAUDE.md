# CLAUDE.md

## Dự án

**Website bán sách trực tuyến có cơ chế gợi ý sách cá nhân hóa**, thuộc đồ án tốt nghiệp *"Xây dựng hệ thống bán hàng với cơ chế gợi ý sản phẩm cá nhân hóa"*.

- **3 vai trò:** Khách vãng lai, Khách hàng, Quản trị viên.
- **Trọng tâm:** cơ chế gợi ý **Hybrid Filtering**, kết hợp Content-based Filtering (TF-IDF) và Collaborative Filtering (SVD), trọng số thay đổi theo lượng dữ liệu; kèm gợi ý trong tìm kiếm.

## Tài liệu thiết kế (đọc trước khi làm)

| File | Nội dung | Đọc khi |
|---|---|---|
| `docs/01-yeu-cau.md` | Tác nhân, Use Case (UC01–UC28), quy tắc nghiệp vụ (BR01–BR16), ngoài phạm vi | Mọi bước |
| `docs/02-database.md` | 16 bảng, ràng buộc, quy tắc snapshot, quy tắc xóa | Làm models, đơn hàng |
| `docs/03-api.md` | Quy ước API, xác thực bằng cookie `httpOnly`, toàn bộ endpoint | Làm API, frontend |
| `docs/04-goi-y.md` | Thuật toán, trọng số, ngưỡng, bộ nhớ đệm, huấn luyện, đánh giá | Giai đoạn gợi ý |
| `docs/05-ke-hoach.md` | Các bước B01–B23, tài liệu tham chiếu, tiêu chí hoàn thành | **Mỗi lần bắt đầu làm việc** |
| `docs/06-giao-dien.md` | Định hướng giao diện, token màu/phông/bo góc, thành phần dùng chung, biểu đồ | Làm frontend |
| `docs/07-kiem-thu.md` | Kịch bản kiểm thử theo Use Case, kết quả test tự động, độ bao phủ, đồng thời, bảo mật, hiệu năng, đối chiếu tiêu chí đề cương | Thêm tính năng, cập nhật số liệu kiểm thử |
| `docs/08-trien-khai.md` | Môi trường chạy thật (`docker-compose.prod.yml`), `.env.prod`, `setup_demo`, tài khoản demo, làm mới dữ liệu trước buổi bảo vệ, xử lý sự cố | Sửa cấu hình Docker, Nginx, biến môi trường |

Tài liệu thiết kế là nguồn chính xác nhất. Nếu code và tài liệu khác nhau, làm theo tài liệu hoặc hỏi lại.

## Cách làm việc

1. Mở `docs/05-ke-hoach.md`, xác định bước được yêu cầu (hoặc bước đầu tiên chưa đánh dấu `[x]`).
2. Đọc **các tài liệu tham chiếu** ghi ở bước đó.
3. **Chỉ làm đúng bước đó**, không làm trước bước sau.
4. Viết test theo tiêu chí hoàn thành; chạy toàn bộ test và đảm bảo đạt.
5. Đánh dấu `[x]` vào bước trong `docs/05-ke-hoach.md`.
6. Ghi nhật ký vào `docs/nhat-ky/<mã bước>.md` (ví dụ `docs/nhat-ky/B02.md`), gồm các mục: **Mục tiêu**; **Đã làm**; **File thay đổi**; **Quyết định và thay đổi so với kế hoạch** (kèm lý do); **Kiểm tra** (lệnh đã chạy, kết quả, số test đạt); **Vấn đề còn lại cho các bước sau**.
7. Commit (nhật ký nằm cùng commit với code của bước) với nội dung dạng `B05: API danh mục sách`.
8. Báo lại ngắn gọn: đã làm gì, file nào thay đổi, cách kiểm tra.

- Tài liệu chưa rõ hoặc mâu thuẫn → **dừng lại hỏi**, không tự suy đoán.
- Cần đổi thiết kế → hỏi trước, sau đó cập nhật file tài liệu tương ứng trong `docs/`.
- Không tự thêm tính năng ngoài tài liệu.

## Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Backend | Python, Django, Django REST Framework, SimpleJWT |
| Frontend | React, Vite, **TypeScript** (`strict`), **Tailwind CSS**, Axios |
| Cơ sở dữ liệu | PostgreSQL (bật extension `unaccent`) |
| Gợi ý | pandas, scikit-learn (TF-IDF), **Surprise** (SVD), RapidFuzz |
| Tác vụ nền, bộ nhớ đệm | Celery, Celery Beat, Redis |
| Triển khai | Docker, Docker Compose |
| Kiểm thử | Backend: `pytest`, `pytest-django`, `pytest-cov`. Frontend: `Vitest`, `React Testing Library` |

## Cấu trúc thư mục

```
bookstore/
├── CLAUDE.md
├── README.md
├── docker-compose.yml          # môi trường phát triển (B01–B22)
├── docker-compose.prod.yml     # môi trường chạy thật (B23)
├── .env.example                # biến môi trường phát triển (.env)
├── .env.prod.example           # biến môi trường chạy thật (.env.prod, không commit)
├── docs/                       # tài liệu thiết kế
│   └── nhat-ky/                # nhật ký từng bước (B01.md, B02.md, ...)
├── data/
│   └── books.csv               # dữ liệu sách thật
├── backend/
│   ├── config/                 # settings, urls, celery
│   ├── accounts/               # người dùng, xác thực, thể loại quan tâm
│   ├── catalog/                # sách, thể loại, tác giả, nhà xuất bản
│   ├── shopping/               # giỏ hàng, yêu thích
│   ├── orders/                 # đặt hàng, đơn hàng (services.py: cancel_order)
│   ├── reviews/                # đánh giá
│   ├── interactions/           # ghi nhận hành vi
│   ├── search/                 # tìm kiếm, search_logs
│   ├── recommendations/        # TF-IDF, SVD, Hybrid, huấn luyện, đánh giá
│   ├── stats/                  # thống kê
│   ├── media/                  # ảnh bìa (Docker volume)
│   ├── artifacts/              # mô hình đã huấn luyện (Docker volume)
│   └── reports/                # kết quả đánh giá thuật toán
└── frontend/
    └── src/
        ├── api/                # Axios client, interceptor, các hàm gọi API
        ├── pages/              # trang khách hàng
        ├── admin/              # trang quản trị
        ├── components/
        ├── hooks/
        └── types/
```

Logic nghiệp vụ đặt trong `services.py` của từng app, không viết dồn trong view hay serializer.

## Lệnh thường dùng

```bash
# Chạy môi trường phát triển
docker compose up -d
docker compose logs -f backend
docker compose restart celery_worker celery_beat   # sau khi sửa code task Celery
docker compose up -d --no-deps --force-recreate celery_worker celery_beat   # sau khi sửa .env (ví dụ RECOMMENDER_DAILY_TRAINING_TIME); --no-deps để không khởi động lại db, redis
docker compose exec frontend npm install           # khi thêm package frontend (node_modules nằm trong named volume)
docker compose build backend celery_worker celery_beat && docker compose up -d   # sau khi sửa requirements*.txt
docker compose down -v && docker compose up -d     # làm mới toàn bộ (xóa cả DB, media, artifacts)
docker compose exec frontend npm install           # bắt buộc chạy sau "docker compose down -v": volume node_modules bị xóa

# Lệnh Django (chạy trong container)
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py import_books data/books.csv   # chỉ thêm sách mới; --update cập nhật nội dung sách đã có (không đổi giá, tồn kho, ảnh bìa)
python backend/scripts/prepare_covers.py <thư mục ảnh gốc>   # chạy trên host: cắt 2:3, rộng 600px, ghi data/covers/<slug>.jpg (tên file = slug, xem docs/nhat-ky/danh-sach-slug.md)
docker compose exec backend python manage.py import_covers   # gán ảnh data/covers/<slug>.* cho sách chưa có ảnh; --force ghi đè, --dry-run xem trước
docker compose exec backend python manage.py sync_author_order data/books.csv   # chỉ sắp lại thứ tự tác giả theo CSV; --dry-run để xem trước
docker compose exec backend python manage.py create_admin
docker compose exec backend python manage.py generate_simulated_data   # --users 300 --seed 42 (mặc định); chạy clear trước nếu đã có
docker compose exec backend python manage.py clear_simulated_data
docker compose exec backend python manage.py train_recommender --model tfidf   # huấn luyện ngay, ghi model_training_runs (tfidf / svd / all)
docker compose exec backend python manage.py evaluate_recommender   # ghi JSON, CSV, PNG vào reports/; --no-tune bỏ GridSearchCV; chỉ đọc DB
docker compose exec backend python manage.py evaluate_topn   # B21c: chọn biến thể CF, α trên validation, đánh giá test một lần; ghi reports/topn_*; chỉ đọc DB
docker compose exec -T backend python manage.py shell < backend/scripts/measure_recommendation_latency.py   # B22: đo thời gian API gợi ý khi có đệm; chỉ đọc DB
docker compose exec backend python manage.py setup_demo   # migrate, nhập sách, ảnh bìa, admin, khách demo, dữ liệu mô phỏng, huấn luyện; chạy lại được
docker compose exec backend python manage.py setup_demo --refresh-simulated   # tạo lại dữ liệu mô phỏng theo ngày hiện tại (trước buổi bảo vệ)

# Kiểm thử
docker compose exec backend pytest
docker compose exec backend pytest --cov --cov-report=term-missing:skip-covered   # đo độ bao phủ test
docker compose exec frontend npm run test
docker compose exec frontend npm run test:coverage   # đo độ bao phủ frontend (@vitest/coverage-v8)
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck

# Chạy thật (B23; dự án bookstore-prod, volume riêng, cổng 80; cần .env.prod từ .env.prod.example)
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend python manage.py setup_demo
docker compose -f docker-compose.prod.yml logs -f backend nginx
docker compose -f docker-compose.prod.yml down              # KHÔNG thêm -v (xóa DB, ảnh bìa, mô hình)
```

Khi tạo lệnh mới, cập nhật danh sách này.

## Quy tắc bắt buộc

Các quy tắc dưới đây dễ làm sai và ảnh hưởng lớn. Luôn kiểm tra lại trước khi hoàn thành bước liên quan.

### Đơn hàng
- **Snapshot khi đặt hàng:** chép `recipient_name`, `recipient_phone`, `shipping_address`, `shipping_fee`, `book_title`, `unit_price` vào đơn. Không tham chiếu dữ liệu hiện tại của `users` hay `books` khi hiển thị đơn cũ (`02-database.md` mục 2).
- Đặt hàng chạy trong **một transaction** với `select_for_update` trên các dòng sách.
- **Mọi thao tác hủy đơn** (khách hoặc quản trị viên) đều gọi `orders/services.py::cancel_order`: hoàn tồn kho, xóa `purchase` theo quy tắc ở `03-api.md` mục 1.6, xóa bộ nhớ đệm gợi ý.
- Khách hàng chỉ hủy được đơn `pending`; quản trị viên hủy được `pending` và `confirmed`.
- Phí vận chuyển lấy từ `settings.SHIPPING_FEE`, không viết cứng.

### Xác thực
- Refresh token **chỉ** nằm trong cookie `httpOnly`; không bao giờ trả trong body.
- Access token **chỉ** giữ trong bộ nhớ React; **không lưu token vào `localStorage`**.
- `localStorage` chỉ dùng cho giỏ hàng, thể loại quan tâm, lịch sử tìm kiếm của khách vãng lai.
- `/api/auth/refresh` và `/api/auth/logout` bắt buộc header `X-Requested-With`.

### Dữ liệu
- **Không xóa sách**, chỉ ẩn (`is_active = FALSE`). Không xóa người dùng, chỉ khóa.
- Sách bị ẩn không hiển thị ở phía khách hàng và không được gợi ý.

### Gợi ý
- Hành vi người dùng được ghi **ở phía server** trong các API nghiệp vụ, không có API ghi hành vi riêng cho frontend.
- Mọi trọng số, ngưỡng, tham số lấy từ `settings.RECOMMENDER`; không viết cứng trong code.
- Danh sách gợi ý **không bao giờ rỗng**: luôn có chuỗi dự phòng Hybrid → CB → Preference → Popularity.
- Mọi API gợi ý trả trường `source`.
- Chỉ chuyển sang mô hình mới khi huấn luyện thành công.

### Môi trường Windows
- Trong Git Bash, lệnh `docker compose exec` có đường dẫn bắt đầu bằng `/` (ví dụ `/tmp/...`) phải đặt `MSYS_NO_PATHCONV=1`. Git Bash tự đổi `/tmp` thành `C:/Users/...`; trong container đó là đường dẫn tương đối nên file bị ghi nhầm vào thư mục được gắn vào container (`backend/`).
- Khi ghi file bằng Python, dùng `newline="\n"` (`open(..., "w", newline="\n")` hoặc `write_text(..., newline="\n")`): `write_text` trên Windows sinh CRLF.

## Quy ước code

### Chung
- Tên biến, hàm, lớp, bảng, trường: **tiếng Anh**.
- Chú thích trong code và thông báo commit: **tiếng Việt**.
- Mọi nội dung hiển thị cho người dùng (giao diện, thông báo lỗi `message`): **tiếng Việt**.
- Claude luôn trả lời và đặt câu hỏi cho người dùng bằng **tiếng Việt**.
- Tiền tệ là số nguyên VNĐ; hiển thị dạng `86.000đ`.
- Không đưa mật khẩu, khóa bí mật vào code; dùng biến môi trường và cập nhật `.env.example`.

### Backend
- Định dạng bằng `ruff format`, kiểm tra bằng `ruff check`.
- Lỗi nghiệp vụ trả đúng định dạng chung và mã `code` viết hoa (ví dụ `OUT_OF_STOCK`, `INVALID_STATUS_TRANSITION`).
- Mỗi app có thư mục `tests/`; mỗi quy tắc nghiệp vụ (BR) có ít nhất một test.

### Frontend
- TypeScript `strict`, không dùng `any`.
- Kiểu dữ liệu trả về từ API khai báo trong `src/types/`.
- Mọi lời gọi API đi qua `src/api/`, không gọi Axios trực tiếp trong component.
- Giao diện responsive, kiểm tra trên màn hình điện thoại.
- **Token giao diện:** màu sắc, phông chữ, bo góc khai báo tập trung trong `src/index.css` (khối `@theme` của Tailwind v4) bằng tên theo vai trò (`primary`, `primary-hover`, `primary-soft`, `surface`, `text`, `text-muted`, `price`, `rating`, `border`, `danger`, `success`...; bo góc `rounded-card`, `rounded-control`). Component chỉ dùng các tên này (`bg-primary`, `text-price`, `border-border`...), không dùng trực tiếp tên bảng màu (`emerald-700`, `stone-200`...) hay `rounded-xl`, `rounded-lg`. Đổi giao diện chỉ cần sửa một chỗ. Định hướng giao diện chung: `docs/06-giao-dien.md`.

## Ngoài phạm vi (không làm)

- Quên mật khẩu, khôi phục mật khẩu qua email.
- Đăng nhập bằng Google, Facebook.
- Thanh toán trực tuyến (chỉ COD), kết nối đơn vị vận chuyển.
- Mã giảm giá, khuyến mãi.
- Ứng dụng di động.
- Thư viện tách từ tiếng Việt (dùng n-gram âm tiết); giảm trọng số theo thời gian (time decay).

VNPay sandbox chỉ làm khi đã hoàn thành B23 và được yêu cầu.
