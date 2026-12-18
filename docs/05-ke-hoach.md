# Kế hoạch thực hiện

## 1. Nguyên tắc làm việc

- **Mỗi lần chỉ làm một bước.** Làm xong, kiểm tra đạt tiêu chí hoàn thành mới sang bước tiếp theo.
- Trước khi làm, **đọc các tài liệu tham chiếu** ghi ở từng bước.
- **Thứ tự:** làm hết backend (giai đoạn 1) rồi mới làm frontend (giai đoạn 2), vì API đã được thiết kế sẵn trong `03-api.md`.
- Mỗi bước xong:
  1. Chạy test, đảm bảo không lỗi.
  2. Đánh dấu `[x]` vào bước đó trong mục 4 của file này.
  3. Commit với nội dung dạng `B05: API danh mục sách`.
- Nếu tài liệu thiết kế chưa rõ hoặc mâu thuẫn, **dừng lại hỏi**, không tự suy đoán.
- Nếu trong lúc làm cần đổi thiết kế, cập nhật lại file tài liệu tương ứng trong `docs/`.

## 2. Công nghệ và quy ước kiểm thử

### 2.1. Frontend

- **React + Vite + TypeScript** (bật `strict`).
- **Tailwind CSS** cho giao diện.
- **Axios** gọi API, theo cơ chế xác thực ở `03-api.md` mục 1.2.

### 2.2. Kiểm thử

| Phía | Công cụ | Phạm vi |
|---|---|---|
| Backend | `pytest`, `pytest-django` | **Kỹ:** mọi API, mọi quy tắc nghiệp vụ (BR), mọi chuyển trạng thái đơn, các thành phần gợi ý |
| Frontend | `Vitest`, `React Testing Library` | **Có chọn lọc:** chỉ những phần logic quan trọng, liệt kê ở từng bước (ví dụ: Axios Interceptor, giỏ hàng khách vãng lai, gộp giỏ, ô tìm kiếm) |

### 2.3. Môi trường chạy

| Môi trường | File | Dùng từ | Đặc điểm |
|---|---|---|---|
| Phát triển | `docker-compose.yml` | B01 – B22 | Django `runserver`, Vite dev server; tự nạp lại code khi sửa |
| Chạy thật | `docker-compose.prod.yml` | B23 | Gunicorn; Nginx phục vụ bản build React và chuyển tiếp `/api`, `/media` |

Cả hai môi trường đều đảm bảo **frontend và API cùng nguồn (same-origin)** để cookie `httpOnly` hoạt động: môi trường phát triển dùng `proxy` của Vite, môi trường chạy thật dùng Nginx.

## 3. Các giai đoạn

| Giai đoạn | Bước | Kết quả |
|---|---|---|
| 0. Khởi tạo | B01 – B02 | Dự án chạy được bằng Docker Compose |
| 1. Backend nghiệp vụ | B03 – B09 | Toàn bộ API nghiệp vụ và quản trị |
| 2. Frontend nghiệp vụ | B10 – B12 | Giao diện khách hàng và quản trị |
| ⭐ **Mốc kiểm tra tiến độ** | | Website bán sách hoạt động đầy đủ, chưa có gợi ý |
| 3. Gợi ý | B13 – B20 | Toàn bộ cơ chế gợi ý tích hợp vào website |
| 4. Hoàn thiện | B21 – B23 | Đánh giá thuật toán, kiểm thử, đóng gói chạy thật |

## 4. Chi tiết các bước

### Giai đoạn 0. Khởi tạo

- [x] **B01. Khởi tạo dự án và Docker Compose (môi trường phát triển)**
  - Tạo `backend/` (Django) và `frontend/` (React + Vite + TypeScript + Tailwind CSS).
  - `docker-compose.yml` gồm 6 service: `backend` (`runserver`), `frontend` (Vite dev server), `db` (PostgreSQL), `redis`, `celery_worker`, `celery_beat`. Mã nguồn gắn bằng volume để tự nạp lại khi sửa.
  - Cấu hình `proxy` của Vite: `/api` và `/media` chuyển sang `backend`.
  - Volume cho dữ liệu PostgreSQL, `media/`, `artifacts/`.
  - File `.env.example` chứa mọi biến môi trường (kể cả `SIMULATED_USER_PASSWORD`, thông tin tài khoản quản trị cho `create_admin`); `.gitignore`; `.gitattributes` cố định kết thúc dòng LF.
  - `db` mở cổng 5432 ra máy host (xem dữ liệu bằng DBeaver).
  - *Tiêu chí:* `docker compose up` chạy được cả 6 service; mở trang frontend, gọi `/api/health` qua proxy trả `{"status": "ok"}`.

- [x] **B02. Cấu hình nền tảng backend**
  - Tạo các Django app: `accounts`, `catalog`, `shopping` (giỏ hàng, yêu thích), `orders`, `reviews`, `interactions`, `search`, `recommendations`, `stats`.
  - Cấu hình DRF, phân trang, định dạng lỗi chung và danh sách mã lỗi (`03-api.md` mục 1.5).
  - Router DRF dùng `trailing_slash=False` cho khớp `APPEND_SLASH = False` (đã đặt ở B01); đường dẫn API không có `/` cuối.
  - `TIME_ZONE = "Asia/Ho_Chi_Minh"`, `USE_TZ = True`.
  - Cấu hình SimpleJWT: access 30 phút, refresh 7 ngày, xoay vòng và blacklist; refresh token đặt trong cookie `httpOnly` theo `03-api.md` mục 1.2; kiểm tra header `X-Requested-With` cho `/api/auth/refresh` và `/api/auth/logout`. App `token_blacklist` chưa bật ở bước này (bật ở B03 cùng `AUTH_USER_MODEL`).
  - **Không** chạy `migrate` trên DB phát triển ở bước này (tránh tạo bảng `auth_user` mặc định); test dùng DB kiểm thử của pytest.
  - Bật extension `unaccent` của PostgreSQL bằng migration.
  - Khai báo `settings.SHIPPING_FEE = 30000` và `settings.RECOMMENDER` (`04-goi-y.md` mục 12).
  - Cấu hình `pytest`, `pytest-django`.
  - *Tài liệu:* `03-api.md` mục 1; `02-database.md` mục 1; `04-goi-y.md` mục 12.
  - *Tiêu chí:* lỗi trả đúng định dạng chung; `pytest` chạy được.

### Giai đoạn 1. Backend nghiệp vụ

- [x] **B03. Models và dữ liệu ban đầu**
  - Tạo toàn bộ models theo `02-database.md`, đúng ràng buộc, chỉ mục và bảng `on_delete` (mục 6). `User` kế thừa `AbstractBaseUser`, đăng nhập bằng email, có `is_simulated`. `orders.shipping_fee` không có giá trị mặc định.
  - Đặt `AUTH_USER_MODEL = "accounts.User"` và thêm `rest_framework_simplejwt.token_blacklist` vào `INSTALLED_APPS` **trước** lần `migrate` đầu tiên (DB phát triển chưa được migrate ở B01–B02).
  - Tiền trả về API dạng **số nguyên** (`86000`, không phải `86000.0` hay `"86000"`): tạo một serializer field dùng chung cho mọi trường tiền (`price`, `unit_price`, `shipping_fee`, `subtotal`, `total`…), dùng từ B04 trở đi.
  - File dữ liệu sách `data/books.csv` (đúng định dạng dưới đây).
  - Lệnh `python manage.py import_books data/books.csv`: nhập sách, tự tạo tác giả, thể loại, nhà xuất bản nếu chưa có; tạo `slug`. Chạy lại nhiều lần không tạo sách trùng (nhận diện theo `title` + tác giả đầu tiên). Sách đã có giữ nguyên hoàn toàn; tùy chọn `--update` chỉ cập nhật nội dung (mô tả, NXB, năm, số trang, tác giả, thể loại), không bao giờ đổi giá, tồn kho, ảnh bìa, trạng thái bán (đổi ở B23, trước đây ghi đè mọi trường).
  - **Định dạng `data/books.csv`** (UTF-8, có dòng tiêu đề, phân cách bằng dấu phẩy):

    | Cột | Bắt buộc | Ví dụ | Ghi chú |
    |---|---|---|---|
    | `title` | ✔ | `Đắc Nhân Tâm` | |
    | `authors` | ✔ | `Dale Carnegie` | Nhiều tác giả ngăn cách bằng `;` |
    | `categories` | ✔ | `Kỹ năng sống;Tâm lý học` | Nhiều thể loại ngăn cách bằng `;` |
    | `publisher` | ✔ | `NXB Tổng hợp TP.HCM` | |
    | `publish_year` | | `2021` | |
    | `pages` | | `320` | |
    | `price` | ✔ | `86000` | Số nguyên VNĐ |
    | `stock` | ✔ | `50` | |
    | `description` | ✔ | | Tối thiểu khoảng 50 từ (dùng cho TF-IDF) |
    | `cover_image` | | `dac-nhan-tam.jpg` | Tên file trong `data/covers/`, được chép vào `media/covers/`. Để trống thì dùng ảnh mặc định |

  - Dòng lỗi (thiếu cột bắt buộc, giá hoặc tồn kho không phải số) được bỏ qua và in ra danh sách lỗi kèm số dòng, không dừng cả quá trình.
  - Lệnh `python manage.py create_admin`: tạo tài khoản quản trị từ biến môi trường.
  - *Tài liệu:* `02-database.md`.
  - Test dùng fixture/factory riêng, **không** phụ thuộc file CSV (test lệnh nhập dùng file CSV tạm tạo trong test).
  - *Tiêu chí:* migrate thành công; nhập được toàn bộ `data/books.csv`; test các ràng buộc UNIQUE và quy tắc xóa.

- [x] **B04. API tài khoản**
  - Đăng ký (kèm `preferred_category_ids`), đăng nhập, refresh, đăng xuất (cookie `httpOnly`), thông tin cá nhân, đổi mật khẩu, thể loại quan tâm.
  - Kiểm tra dữ liệu theo `03-api.md` mục 1.7.
  - *Tài liệu:* `03-api.md` mục 1.2, 1.5, 1.7, 2; `01-yeu-cau.md` BR01, BR02, BR13.
  - *Tiêu chí:* test đăng nhập đặt cookie `httpOnly` và **không** trả refresh token trong body; refresh xoay vòng token và token cũ bị từ chối; thiếu `X-Requested-With` trả 403; tài khoản bị khóa trả 403 `ACCOUNT_LOCKED` (cả khi đăng nhập, gọi API bằng access token còn hạn và refresh); email trùng (không phân biệt hoa thường) trả 400; đổi mật khẩu vô hiệu hóa refresh token khác nhưng giữ phiên hiện tại.

- [x] **B05. API danh mục sách**
  - Thể loại, tác giả, nhà xuất bản, danh sách sách (đủ bộ lọc, sắp xếp, `ids`, tìm đơn giản `q`), chi tiết sách, đánh giá của sách.
  - Chi tiết sách ghi `view` khi khách hàng đã đăng nhập (không ghi với quản trị viên).
  - *Tài liệu:* `03-api.md` mục 3, 1.6.
  - *Tiêu chí:* sách bị ẩn không xuất hiện (kể cả qua `ids`); test từng bộ lọc và cách sắp xếp; `q=dac nhan tam` tìm được "Đắc Nhân Tâm".

- [x] **B06. API giỏ hàng và yêu thích**
  - Giỏ hàng (thêm, sửa, xóa, gộp giỏ), yêu thích; ghi `cart`, `wishlist`.
  - *Tài liệu:* `03-api.md` mục 5, 6; `01-yeu-cau.md` BR03, BR04, BR10.
  - *Tiêu chí:* test thêm/sửa vượt tồn kho trả 400 `OUT_OF_STOCK` kèm `available`; sách bị ẩn trả 400 `BOOK_UNAVAILABLE`; gộp giỏ lấy `max` rồi cắt về tồn kho, bỏ qua sách bị ẩn; thêm yêu thích lần hai trả 200 và không tạo dòng mới.

- [x] **B07. API đặt hàng và đơn hàng**
  - Tóm tắt thanh toán, đặt hàng (transaction, `select_for_update`, snapshot), lịch sử, chi tiết, khách hủy đơn.
  - Hàm dùng chung `orders/services.py::cancel_order`: hoàn tồn kho, xóa `purchase` theo quy tắc, xóa bộ nhớ đệm.
  - API của khách dùng `permission_classes = [IsAuthenticated, IsCustomer]` (👤, quản trị viên nhận 403).
  - **Thứ tự khóa cố định để tránh deadlock:** `users` → `orders` → `books` (theo `id` tăng dần, `select_for_update().order_by("id")`). Đặt hàng khóa `users` rồi `books`; hủy đơn khóa chủ đơn, dòng đơn (kiểm tra trạng thái, chống hoàn kho hai lần), rồi `books`. Thao tác giỏ hàng (B06) đã khóa dòng `users` (`accounts/services.py::lock_user`).
  - *Tài liệu:* `03-api.md` mục 7, 1.6; `02-database.md` mục 2; `01-yeu-cau.md` BR05 – BR09.
  - *Tiêu chí:*
    - Test đổi địa chỉ hồ sơ, giá sách, tên sách hoặc `SHIPPING_FEE` sau khi đặt **không** làm đổi đơn cũ.
    - Test hủy đơn hoàn tồn kho và xóa đúng `purchase` (giữ lại nếu còn đơn khác chưa hủy chứa cùng sách).
    - Khách không hủy được đơn `confirmed`.
    - Hai đơn đặt đồng thời không bán quá tồn kho.
    - Mã đơn đúng định dạng `DH` + `YYYYMMDD` + `id` đệm 6 chữ số.
    - Giỏ có sách bị ẩn hoặc không đủ hàng thì không đặt được (`BOOK_UNAVAILABLE` / `OUT_OF_STOCK`).

- [x] **B08. API đánh giá**
  - Tạo, sửa đánh giá; cập nhật `avg_rating`, `rating_count`; ghi `rating`.
  - Khóa theo thứ tự `users` → `books`; điểm sách luôn tính lại từ DB bằng hàm dùng chung `reviews/services.py::recalculate_book_rating(book_id)`.
  - Tạo, sửa đánh giá dùng `permission_classes = [IsAuthenticated, IsCustomer]` (👤, quản trị viên nhận 403).
  - *Tài liệu:* `03-api.md` mục 8; `01-yeu-cau.md` BR11.
  - *Tiêu chí:* test chưa có đơn `completed` thì không đánh giá được; mỗi sách chỉ đánh giá một lần.

- [x] **B09. API quản trị và thống kê**
  - CRUD sách (không có xóa), thể loại, tác giả, nhà xuất bản; tải ảnh bìa vào `media/covers/`.
  - Thêm sách, sửa nội dung, ẩn/hiện sách thì gọi `recommendations/services.py::on_book_content_changed(book_id)`; ở bước này hàm **để rỗng**, B19 mới nối vào Celery.
  - Quản lý đơn hàng (chuyển trạng thái hợp lệ; `completed` thì cộng `sold_count`; hủy gọi `cancel_order(order_id, allowed_statuses={pending, confirmed})`; mọi thao tác đổi trạng thái khóa theo thứ tự `users` → `orders` → `books`; chi tiết đơn dùng lại `orders/serializers.py::OrderDetailSerializer`), người dùng (khóa thì gọi `accounts/services.py::blacklist_all_refresh_tokens(user)` trong cùng transaction), đánh giá (ẩn/hiện trong một transaction: **khóa dòng `books` trước**, rồi đổi `is_visible` và gọi `reviews/services.py::recalculate_book_rating(book_id)`, cùng thứ tự với `update_review`; không khóa `users`).
  - 4 API thống kê theo quy tắc ở `03-api.md` mục 10.4.
  - *Tài liệu:* `03-api.md` mục 10.1, 10.2, 10.4.
  - *Tiêu chí:* khách hàng gọi API quản trị bị 403; test mọi chuyển trạng thái hợp lệ và không hợp lệ; quản trị viên hủy được đơn `confirmed`; khóa tài khoản thì refresh của người đó bị từ chối; doanh thu chỉ tính `subtotal` của đơn `completed` theo `completed_at`.
  - *Chia hai phần:* **B09a** (sách, ảnh bìa, thể loại, tác giả, NXB), nhật ký `nhat-ky/B09a.md`; **B09b** (đơn hàng, người dùng, đánh giá, thống kê), nhật ký `nhat-ky/B09b.md`.

### Giai đoạn 2. Frontend nghiệp vụ

- [x] **B10. Nền tảng frontend**
  - Router, layout chung, phân tách khu vực khách hàng và quản trị (`/admin/*` chỉ cho `role = admin`).
  - Axios Interceptor theo `03-api.md` mục 1.2: access token trong bộ nhớ, `withCredentials`, header `X-Requested-With`, tự refresh **một lần** khi nhiều request cùng nhận 401 `TOKEN_INVALID` (chỉ mã này mới gọi refresh), refresh lỗi thì về trang đăng nhập.
  - Khôi phục phiên khi tải lại trang bằng cách gọi refresh lúc khởi động.
  - `localStorage` chỉ dùng cho giỏ hàng, thể loại quan tâm, lịch sử tìm kiếm của khách vãng lai.
  - Luồng sau đăng nhập (`03-api.md` mục 1.2): gộp giỏ hàng; chuyển thể loại quan tâm khi tài khoản chưa có (BR13).
  - Trang đăng nhập tối giản (đủ kiểm tra tiêu chí); B11 hoàn thiện giao diện.
  - Cấu hình `Vitest`, `React Testing Library`.
  - *Tài liệu:* `03-api.md` mục 1.2; `01-yeu-cau.md` BR13.
  - *Test frontend:* Interceptor (refresh một lần cho nhiều request, refresh lỗi thì đăng xuất); giỏ hàng khách vãng lai; gộp giỏ.
  - *Tiêu chí:* access token hết hạn thì tự làm mới mà người dùng không thấy lỗi; tải lại trang vẫn giữ đăng nhập; không có token nào trong `localStorage`.
  - *Chia hai phần:* **B10a** (Vitest, kiểu TypeScript dùng chung, Axios Interceptor, `localStorage` khách vãng lai), nhật ký `nhat-ky/B10a.md`; **B10b** (router, layout, `AuthProvider` khôi phục phiên, phân quyền route, trang đăng nhập tối giản, luồng sau đăng nhập), nhật ký `nhat-ky/B10b.md`.

- [x] **B11. Giao diện khách hàng**
  - Trang chủ (tạm hiển thị sách mới), danh sách và bộ lọc, chi tiết sách, giỏ hàng, thanh toán, đơn hàng, yêu thích, tài khoản, đăng ký; hoàn thiện giao diện trang đăng nhập (B10 đã có bản tối giản).
  - Trang có dữ liệu cá nhân hóa (trang chủ, chi tiết sách, gợi ý) chỉ gọi API khi `status` của `AuthProvider` khác `'loading'`, để request có token ngay lần đầu.
  - Trang cần đăng nhập (thanh toán, đơn hàng, yêu thích, tài khoản) đặt dưới `RequireAuth`. Trang giỏ hàng công khai (BR03): khách vãng lai đọc giỏ trong `localStorage`, bấm "Đặt hàng" thì chuyển đến trang đăng nhập (BR05).
  - Ô tìm kiếm đơn giản dùng `GET /api/books?q=` (B20 thay bằng ô tìm kiếm 4 trạng thái).
  - Trang thanh toán tự điền sẵn thông tin nhận hàng từ `/api/checkout/summary`; giỏ hiển thị sách không còn bán (`is_available`, `stock`).
  - Nút "Đặt hàng" bị tắt trong lúc gửi request; nhận `CART_EMPTY` ngay sau một lần đặt thành công thì bỏ qua. Đơn hàng có `book_slug = null` thì hiển thị tên sách không có liên kết.
  - Hộp chọn thể loại quan tâm ở lần truy cập đầu của khách vãng lai (có nút "Bỏ qua", không hiện lại); khách hàng đổi thể loại ở trang tài khoản.
  - **Chống XSS:** bình luận đánh giá và mọi nội dung người dùng nhập (ghi chú đơn hàng, họ tên, địa chỉ...) hiển thị dạng văn bản thường, **không dùng `dangerouslySetInnerHTML`**.
  - Đăng ký gửi kèm `preferred_category_ids` từ `localStorage`. Đăng ký thành công (API không cấp token) thì frontend tự gọi `POST /api/auth/login` bằng email, mật khẩu vừa nhập, rồi chạy luồng sau đăng nhập như bình thường (gộp giỏ hàng khách vãng lai); người dùng không phải nhập lại.
  - Nhận 429 `TOO_MANY_REQUESTS` ở đăng nhập, đăng ký: hiển thị thông báo chờ theo `details.retry_after`.
  - *Tài liệu:* `01-yeu-cau.md` mục 3.1, 3.2.
  - *Test frontend:* hộp chọn thể loại (lưu, bỏ qua, không hiện lại); chặn khách vãng lai đặt hàng và yêu thích.
  - *Tiêu chí:* đi trọn luồng xem sách → thêm giỏ → đăng nhập → đặt hàng → xem đơn → hủy đơn; hiển thị tốt trên điện thoại.
  - *Chia bốn phần* (kế hoạch chi tiết ở `docs/ke-hoach-B11.md`, đã xóa sau B12; định hướng giao diện chung chuyển sang `docs/06-giao-dien.md`): **B11a** (giao diện chung, đăng nhập, đăng ký, hộp chọn thể loại), **B11b** (danh mục, chi tiết sách, đánh giá, thêm giỏ, nút yêu thích), **B11c** (giỏ hàng, thanh toán, đơn hàng), **B11d** (yêu thích, tài khoản, kiểm tra toàn luồng); mỗi phần một nhật ký `nhat-ky/B11x.md`.

- [x] **B12. Giao diện quản trị**
  - Bảng điều khiển thống kê (biểu đồ doanh thu, sách bán chạy, đơn theo trạng thái).
  - Quản lý sách (kèm tải ảnh bìa), thể loại, tác giả, nhà xuất bản, đơn hàng, người dùng, đánh giá.
  - *Tài liệu:* `01-yeu-cau.md` mục 3.3; `03-api.md` mục 10.
  - Form sửa sách tải lại dữ liệu mới nhất (`GET /api/admin/books/{id}`) ngay trước khi mở và hiển thị rõ tồn kho hiện tại, vì API ghi `stock` theo giá trị tuyệt đối (gửi `stock` là ghi đè). Không đổi tồn kho thì không gửi trường `stock`.
  - Ảnh bìa tải riêng qua `POST /api/admin/books/{id}/cover` sau khi lưu sách; hiển thị lỗi `INVALID_FILE` theo `details.file`.
  - Thống kê: `change_percent = null` (kỳ trước bằng 0) thì hiển thị "—", không hiển thị 0% hay ∞. Chọn khoảng quá 366 ngày thì xem doanh thu theo tháng (`group_by=month`).
  - Đổi trạng thái đơn nhận `INVALID_STATUS_TRANSITION` (đơn vừa bị người khác đổi) thì tải lại chi tiết đơn; lấy trạng thái hiện tại từ `details.from`.
  - Không hiển thị nút khóa ở dòng của chính mình (`CANNOT_LOCK_SELF`).
  - *Tiêu chí:* thực hiện được mọi Use Case UC17 – UC24, UC26; chỉ hiển thị nút chuyển trạng thái đơn hợp lệ.
  - *Chia bốn phần* (kế hoạch chi tiết ở `docs/ke-hoach-B12.md`, đã xóa khi xong B12): **B12a** (hạ tầng quản trị, tải riêng trang quản trị, thể loại, tác giả, NXB), **B12b** (sách, ảnh bìa, cảnh báo rời trang khi chưa lưu), **B12c** (đơn hàng, người dùng, đánh giá), **B12d** (bảng điều khiển thống kê bằng Recharts, mỗi biểu đồ kèm bảng số liệu; chuyển định hướng giao diện sang `docs/06-giao-dien.md`, xóa `docs/ke-hoach-B11.md`); mỗi phần một nhật ký `nhat-ky/B12x.md`.

> ⭐ **Mốc kiểm tra tiến độ:** website bán sách hoạt động đầy đủ, chưa có gợi ý.

### Giai đoạn 3. Gợi ý

- [x] **B13. Dữ liệu mô phỏng**
  - Lệnh `generate_simulated_data` và `clear_simulated_data`.
  - *Tài liệu:* `04-goi-y.md` mục 10.
  - *Tiêu chí:* tạo đủ 300 khách hàng giả, đăng nhập được bằng `SIMULATED_USER_PASSWORD`; đơn `completed` và đánh giá thật nhất quán với `user_interactions` (đánh giá chỉ với sách đã mua); tồn kho không đổi; `sold_count`, `avg_rating`, `rating_count` được tính lại; xóa sạch được mà không ảnh hưởng dữ liệu thật.

- [x] **B14. Content-based Filtering (TF-IDF)**
  - Tiền xử lý tiếng Việt, từ dừng, vector hóa, top 50 sách tương tự, hồ sơ người dùng; lưu vào `artifacts/`.
  - Bộ vector TF-IDF riêng cho tìm kiếm trên văn bản đã bỏ dấu (`04-goi-y.md` mục 8), huấn luyện cùng lúc.
  - API `GET /api/books/{slug}/similar`.
  - *Tài liệu:* `04-goi-y.md` mục 2, 3.
  - *Tiêu chí:* test sách cùng tác giả, cùng thể loại có điểm tương đồng cao hơn sách khác thể loại.

- [x] **B15. Popularity và Preference**
  - Bán chạy, đánh giá cao (Bayesian), gợi ý theo thể loại quan tâm.
  - API `GET /api/recommendations/popular`; `GET /api/recommendations/home` cho khách vãng lai.
  - *Tài liệu:* `04-goi-y.md` mục 6, 7.
  - *Tiêu chí:* sách 1 đánh giá 5 sao không vượt sách nhiều đánh giá 4,8 sao.

- [x] **B16. Collaborative Filtering (SVD)**
  - Xây ma trận điểm, huấn luyện Surprise SVD, dự đoán người dùng – sách, sách – sách từ `q_i`; kiểm tra các ngưỡng.
  - API `GET /api/books/{slug}/also-liked`.
  - *Tài liệu:* `04-goi-y.md` mục 2, 4.
  - *Tiêu chí:* chưa đủ ngưỡng thì không huấn luyện và dùng CB thay thế.

- [x] **B17. Hybrid và bộ nhớ đệm**
  - Kết hợp theo trọng số động, tập ứng viên, lọc BR15, giới hạn 3 sách cùng tác giả, chuỗi dự phòng.
  - API `home` cho khách hàng, `cart`; trường `source`.
  - Bộ nhớ đệm Redis và xóa bộ nhớ đệm khi có hành vi mới.
  - *Tài liệu:* `04-goi-y.md` mục 5, 7, 9.2.
  - *Tiêu chí:* test α đổi đúng theo số tương tác; khách 0 tương tác dùng Preference/Popularity; `source` phản ánh đúng phương pháp (α = 1 là `cb`); không gợi ý sách đã mua; đọc từ bộ nhớ đệm vẫn lọc sách vừa bị ẩn/hết hàng; không bao giờ trả danh sách rỗng.

- [x] **B18. Gợi ý trong tìm kiếm**
  - 4 trạng thái; so khớp không dấu bằng `unaccent`; RapidFuzz; ghi `search_logs`.
  - API `/api/search/suggestions`, `/api/search`.
  - *Tài liệu:* `04-goi-y.md` mục 8; `03-api.md` mục 4.
  - *Tiêu chí:* "dac nhan tam" tìm được "Đắc Nhân Tâm"; gõ sai chính tả có `did_you_mean`.

- [x] **B19. Huấn luyện định kỳ và quản lý mô hình**
  - Tác vụ Celery huấn luyện; Celery Beat lúc 02:00; nối `on_book_content_changed` vào tác vụ tính lại TF-IDF (gộp trong 5 phút); ghi `model_training_runs` (mỗi loại một dòng); chỉ đổi mô hình khi thành công; lần chạy treo quá 30 phút đánh dấu `failed`.
  - API `/api/admin/recommender/*`; trang quản trị "Mô hình gợi ý" với nút **"Huấn luyện lại ngay"**.
  - *Tài liệu:* `04-goi-y.md` mục 9.1; `03-api.md` mục 10.3.
  - *Tiêu chí:* bấm nút thì thấy trạng thái chuyển `running` → `success`; `all` trả `run_ids` gồm hai lần chạy; bấm lần hai khi đang chạy bị chặn (409); lần chạy treo quá 30 phút không còn chặn; huấn luyện lỗi vẫn giữ mô hình cũ.

- [x] **B20. Tích hợp gợi ý vào giao diện**
  - Các khối gợi ý ở trang chủ, chi tiết sách, giỏ hàng, kết quả tìm kiếm.
  - Ô tìm kiếm với 4 trạng thái gợi ý (chờ 300 ms sau lần gõ cuối), thay cho ô tìm kiếm đơn giản ở B11.
  - *Chia năm phần* (kế hoạch chi tiết ở `docs/ke-hoach-B20.md`, đã xóa sau B20e; giao diện gợi ý và tìm kiếm ghi ở `docs/06-giao-dien.md`): **B20a** (nền tảng: kiểu, API, bộ nhớ đệm phía client, `BookShelf`, `RecommendationSection`, `ErrorBoundary`), **B20b** (trang chủ, chọn lại thể loại quan tâm của khách vãng lai), **B20c** (chi tiết sách, giỏ hàng), **B20d** (ô tìm kiếm 4 trạng thái), **B20e** (trang kết quả tìm kiếm `/search`, hoàn thiện tài liệu); mỗi phần một nhật ký `nhat-ky/B20x.md`.
  - *Tài liệu:* `04-goi-y.md` mục 7, 8.
  - *Test frontend:* ô tìm kiếm (chờ 300 ms, đúng trạng thái theo độ dài từ khóa, lưu lịch sử khách vãng lai).
  - *Tiêu chí:* đăng nhập bằng tài khoản mô phỏng thấy gợi ý khác với khách vãng lai.

### Giai đoạn 4. Hoàn thiện

- [x] **B21. Đánh giá thuật toán**
  - Lệnh `evaluate_recommender`: RMSE, Precision@10, Recall@10 cho Popularity, CB, CF, Hybrid.
  - Xuất bảng CSV và biểu đồ PNG vào `reports/`.
  - Tinh chỉnh siêu tham số SVD (`n_factors`, `reg_all`, `n_epochs`, `lr_all`) bằng `GridSearchCV`:
    - kiểm định chéo **chỉ** trên tập huấn luyện 80%;
    - báo cáo cả tham số mặc định và tham số đã chỉnh.

    Lý do: B16 cho thấy SVD mặc định quá khớp (`rmse_train` 1,14, RMSE kiểm tra thử 1,52) và chưa tốt hơn mô hình chỉ có độ lệch (1,508).
  - *Tài liệu:* `04-goi-y.md` mục 11.
  - *Tiêu chí:* có bảng so sánh 4 phương pháp dùng được cho Chương 3.
  - *Bổ sung* (kế hoạch ở `docs/ke-hoach-B21b.md`, đã xóa sau khi làm): **B21b** sửa thiên lệch thời gian của dữ liệu mô phỏng (lượt xem đầu rải đều, không phụ thuộc độ sâu phễu; bước rơi vào tương lai thì dừng), sinh lại dữ liệu và đánh giá lại; giữ `SVD_PARAMS` mặc định. Nhật ký `nhat-ky/B21b.md`.
  - *Bổ sung* (kế hoạch ở `docs/ke-hoach-B21c.md`): **B21c** thử biến thể CF cho top-N (PureSVD điểm 1–5/nhị phân, điểm theo `q_i`) và lưới α của Hybrid, chọn trên tập kiểm định tách từ phần huấn luyện (train'/validation), đánh giá cấu hình đã chọn trên tập kiểm tra một lần; lệnh `evaluate_topn`, `04-goi-y.md` mục 11.6. Nhật ký `nhat-ky/B21c.md`.
  - *Bổ sung* (kế hoạch ở mục B21d của `docs/ke-hoach-B21c.md`, đã xóa sau khi làm): **B21d** áp dụng cấu hình B21c vào hệ thống: điểm CF người dùng – sách ("Dành cho bạn", giỏ hàng, cá nhân hóa tìm kiếm) là PureSVD nhị phân 10 nhân tố (`PURESVD_PARAMS`, huấn luyện cùng lần và cùng file với SVD), α 1,0 / 0,5 / 0,2; *"Người đọc sách này cũng thích"* và RMSE vẫn dùng SVD của Surprise; `evaluate_recommender` đánh giá cấu hình hệ thống (GridSearchCV chỉ cho RMSE); `evaluate_topn` giữ mốc B21c cố định (`EVAL_TOPN_REFERENCE_ALPHA`). Không migration. `04-goi-y.md` mục 4.1, 4.2, 5.2, 11.3–11.6, 12. Nhật ký `nhat-ky/B21d.md`.

- [x] **B22. Kiểm thử tổng thể**
  - Bổ sung test còn thiếu cho các luồng chính; viết `docs/07-kiem-thu.md` gồm các kịch bản kiểm thử và kết quả.
  - *Tiêu chí:* toàn bộ test backend và frontend đạt; có tài liệu kịch bản kiểm thử cho Chương 3.

- [x] **B23. Đóng gói chạy thật và hướng dẫn**
  - `docker-compose.prod.yml`:
    - `backend` chạy **Gunicorn**, `DEBUG=False`.
    - `nginx`: phục vụ bản build React (nhiều giai đoạn trong Dockerfile: build bằng Node, chạy bằng Nginx), chuyển tiếp `/api` sang Gunicorn, phục vụ `/media`.
    - Giữ `db`, `redis`, `celery_worker`, `celery_beat`.
    - Cookie refresh token bật `Secure` khi có HTTPS.
    - `DRF_NUM_PROXIES=1` (Nginx đứng trước Gunicorn) để giới hạn tần suất lấy đúng IP người dùng; Nginx đặt `X-Forwarded-For`.
  - Lệnh `python manage.py setup_demo`: nhập sách, tạo quản trị viên, tạo tài khoản khách demo từ `DEMO_CUSTOMER_EMAIL`, `DEMO_CUSTOMER_PASSWORD` (`.env`), sinh dữ liệu mô phỏng, huấn luyện mô hình, tất cả trong một lần.
  - `README.md`: hướng dẫn chạy cả hai môi trường, tài khoản demo.
  - *Tiêu chí:* máy mới chỉ cần `docker compose -f docker-compose.prod.yml up` và `setup_demo` là demo được; đăng nhập, tải lại trang vẫn giữ phiên.
