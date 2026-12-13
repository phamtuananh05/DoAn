# Kế hoạch B09b (đã duyệt)

Phần thứ hai của B09 trong `05-ke-hoach.md`. B09a (sách, ảnh bìa, thể loại, tác giả, NXB) đã xong ở commit `5926173`, nhật ký `nhat-ky/B09a.md`. Các mục bên dưới chép nguyên văn từ kế hoạch B09 đã được duyệt.

## Quyết định đã chốt

- Quản trị viên **khóa được quản trị viên khác**; chỉ không tự khóa chính mình (`CANNOT_LOCK_SELF`).
- `change_percent = null` khi giá trị kỳ trước bằng 0 (không chia cho 0); frontend hiển thị "—". Ghi vào `03-api.md` mục 10.4.
- Thứ tự khóa chung của hệ thống: `users` → `orders` → `books` (sách theo `id` tăng dần).
- Ẩn/hiện đánh giá **khóa dòng `books` trước**, rồi mới ghi `is_visible` và gọi `recalculate_book_rating`, để cùng thứ tự với `update_review` của B08 và tránh deadlock.
- `overview` tính theo kỳ: `revenue`, `orders` (đơn tạo trong kỳ, mọi trạng thái), `new_customers`; số sách là tổng sách đang hiển thị (không so sánh kỳ trước).
- Chỉ đánh dấu `[x]` B09 trong `05-ke-hoach.md` sau khi xong B09b. Nhật ký `docs/nhat-ky/B09b.md`; commit `B09b: API quản trị đơn hàng, người dùng, đánh giá và thống kê`.

## Dùng lại từ B09a

- `accounts/permissions.py::ADMIN_PERMISSIONS` (`[IsAuthenticated, IsAdmin]`).
- `config/fields.py::BooleanQueryField` cho tham số `true`/`false`.
- View đặt trong `admin_views.py` + `admin_urls.py` của từng app, gắn dưới `/api/admin/` trong `config/urls.py`.
- Thêm các endpoint mới vào `config/tests/test_admin_permissions.py::ENDPOINTS`.

## B09b: Đơn hàng, người dùng, đánh giá, thống kê (`03-api.md` mục 10.2, 10.4)

### Đơn hàng: `orders/admin_views.py`, `orders/services.py`

- **`GET /api/admin/orders`**
  - Phân trang, mới nhất trước.
  - Lọc `?status=` (5 giá trị).
  - `?search=`: mã đơn `icontains`, `recipient_name` không dấu, `recipient_phone`.
  - `?from=&to=`: ngày `YYYY-MM-DD` theo `created_at` giờ Việt Nam, tính cả hai đầu.
  - Mỗi đơn gồm các trường của `OrderListSerializer`, thêm `recipient_name`, `recipient_phone`, `user: {id, email, full_name}`.
  - `select_related("user")` + `orders_with_items()`; có test số câu truy vấn.
- **`GET /api/admin/orders/{code}`**: `OrderDetailSerializer` + `orders_with_items()` (đúng snapshot), thêm `user`. Mã lạ → 404.
- **`PATCH /api/admin/orders/{code}/status`** `{status}` → `admin_update_order_status(code, new_status)`:
  - Bảng chuyển đổi `ADMIN_TRANSITIONS = {pending: {confirmed, cancelled}, confirmed: {shipping, cancelled}, shipping: {completed}}`.
  - `status` ngoài 5 giá trị → `VALIDATION_ERROR`.
  - **Hủy:** `cancel_order(order.id, allowed_statuses={pending, confirmed})`. `cancel_order` tự khóa `users` → `orders` → `books`. Nếu trong lúc chờ khóa đơn đã đổi trạng thái thì `CANNOT_CANCEL` được đổi thành `INVALID_STATUS_TRANSITION`.
  - **Chuyển khác:** trong `transaction.atomic`:
    1. `lock_user(owner)`, rồi `select_for_update` dòng đơn.
    2. Kiểm tra chuyển đổi **trên dòng đã khóa**; sai → 400 `INVALID_STATUS_TRANSITION`, `details = {from, to}`.
    3. `completed`: ghi `completed_at = now`; khóa sách theo `id` tăng dần; cộng `sold_count` bằng `update(F("sold_count") + qty)` (không chạm `updated_at`).
  - Trả chi tiết đơn.

### Người dùng: `accounts/admin_views.py`, `accounts/services.py`

- **`GET /api/admin/users`**
  - Phân trang, mới nhất trước.
  - Lọc `?role=`, `?is_active=`. `?search=`: email, họ tên không dấu, số điện thoại.
  - Trả `id, email, full_name, phone, role, is_active, date_joined`.
- **`PATCH /api/admin/users/{id}`** `{is_active}` → `set_user_active(actor, user_id, is_active)` trong `transaction.atomic`:
  - Khóa chính mình → 400 `CANNOT_LOCK_SELF`; mở khóa chính mình thì không có gì để làm (vẫn 200).
  - `lock_user(id)`; ghi `is_active`.
  - Khi khóa: gọi `blacklist_all_refresh_tokens(user)` **trong cùng transaction**.
  - Khóa được admin khác. Mở khóa không khôi phục token cũ, người dùng phải đăng nhập lại.
  - Không tồn tại → 404.

### Đánh giá: `reviews/admin_views.py`, `reviews/services.py`

- **`GET /api/admin/reviews`**
  - Phân trang, mới nhất trước.
  - Lọc `?is_visible=`, `?book=` (id).
  - Trả `id, rating, comment, is_visible, created_at, updated_at, user {id, email, full_name}, book {id, title, slug}`; `select_related("user", "book")`.
- **`PATCH /api/admin/reviews/{id}`** `{is_visible}` → `set_review_visibility(review_id, is_visible)` trong một transaction:
  1. **Khóa dòng `books` trước** (cùng thứ tự với `update_review` của B08: khách giữ khóa sách rồi mới ghi review; nếu admin ghi review trước rồi mới khóa sách thì có thể deadlock).
  2. Đổi `is_visible` bằng `update_fields=["is_visible", "updated_at"]`.
  3. `recalculate_book_rating(book_id)`.
  - Không khóa `users`; không xóa bộ nhớ đệm gợi ý (dòng `rating` vẫn giữ).
  - Áp dụng cả với sách bị ẩn.

### Thống kê: app `stats` (`services.py`, `serializers.py`, `views.py`, `urls.py`)

- **Tham số `from`, `to`** (`StatsRangeSerializer`):
  - Định dạng ngày `YYYY-MM-DD`, tính cả hai đầu, theo giờ `Asia/Ho_Chi_Minh`. Đổi thành `[from 00:00, to+1 00:00)` có múi giờ.
  - Phải gửi cả hai hoặc không gửi; `from > to`, sai định dạng, khoảng quá 366 ngày với `group_by=day` → 400 `VALIDATION_ERROR`.
  - Mặc định 30 ngày gần nhất: `to = hôm nay`, `from = hôm nay − 29`.
- **`overview`**: kỳ trước = cùng số ngày, nằm ngay trước `from`. Trả:
  - `period {from, to}`, `previous_period`.
  - `revenue`: Σ `subtotal` của đơn `completed` theo `completed_at`.
  - `orders`: đơn tạo trong kỳ, mọi trạng thái.
  - `new_customers`: `role = customer`, theo `date_joined`.
  - Mỗi số dạng `{value, previous, change_percent}`.
  - Kỳ trước bằng 0 → `change_percent = null`, không chia cho 0; frontend hiển thị "—". Có test riêng, và ghi quy tắc này vào `03-api.md` mục 10.4.
  - `books`: tổng sách `is_active` hiện tại.
  - Dữ liệu mô phỏng được tính.
- **`revenue`**: `group_by=day|month` (mặc định `day`); `Trunc*("completed_at", tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))`. Trả `[{period: "2026-12-01" | "2026-12", revenue, orders}]`, **điền 0** cho ngày hoặc tháng không có đơn.
- **`top-books`**: `limit` mặc định 10, tối đa 50.
  - Nhóm `order_items` của đơn `completed` trong khoảng theo `completed_at`, theo `book_id`; `Sum(quantity)` giảm dần, khóa phụ `book_id`.
  - Trả `{book: {id, title, slug, cover_image, is_active}, quantity, revenue}`, một câu truy vấn kèm `select_related`.
- **`orders-by-status`**: toàn thời gian, luôn đủ 5 trạng thái (kể cả 0).

### Tài liệu B09b

- `03-api.md` mục 10.2: định dạng; `details` của `INVALID_STATUS_TRANSITION`; quy tắc khóa admin.
- `03-api.md` mục 10.4: tham số, mặc định, định dạng trả về, kỳ trước, giới hạn; `change_percent = null` khi kỳ trước bằng 0 (frontend hiển thị "—").
- `05-ke-hoach.md`, ghi chú cho B12: hiển thị "—" khi `change_percent` là `null`.
- `05-ke-hoach.md`: `[x]` B09 và ghi chú cho B12 (trang quản trị).
- `CLAUDE.md`: không có lệnh mới.

## Hàm có sẵn được dùng lại

- `accounts/services.py`: `lock_user`, `blacklist_all_refresh_tokens`.
- `orders/services.py`: `cancel_order`, `orders_with_items`.
- `orders/serializers.py`: `OrderDetailSerializer`, `OrderItemSerializer`.
- `reviews/services.py::recalculate_book_rating`.
- `catalog/services.py`: `authors_prefetch`, cách viết `Exists` trong `filter_books`.
- `catalog/utils.py::make_slug`; `BY_NAME` trong `catalog/views.py` (chuyển sang `catalog/services.py` để dùng chung).
- `config/fields.py`: `MoneyField`, `StrictIntegerField`; `accounts/serializers.py::CategoryIdsField` (tổng quát hóa cho `author_ids`).
- `config/exceptions.py`: các mã `IN_USE`, `CANNOT_LOCK_SELF`, `INVALID_FILE`, `INVALID_STATUS_TRANSITION` đã có sẵn.

## Kiểm tra

Mỗi phần chạy:

```
docker compose exec backend pytest
docker compose exec backend ruff format --check .
docker compose exec backend ruff check .
docker compose exec backend python manage.py makemigrations --check --dry-run
```

**Test chính của B09b:**

- **Đơn hàng:**
  - Mọi cặp (từ, sang) trong 5×5 trạng thái: hợp lệ hay `INVALID_STATUS_TRANSITION`.
  - Admin hủy được đơn `confirmed`: hoàn kho, xóa `purchase`.
  - `completed` ghi `completed_at`, cộng `sold_count`, không chạm `updated_at`.
  - **Đồng thời** (DB thật): admin hủy song song với khách hủy; `completed` song song với đặt hàng mới → không deadlock, kho đúng.
- **Người dùng:**
  - Khóa → refresh của người đó trả 403 `ACCOUNT_LOCKED`, access token cũ bị chặn.
  - Tự khóa → `CANNOT_LOCK_SELF`.
  - Khóa admin khác được.
  - Mở khóa thì đăng nhập lại được.
- **Đánh giá:** ẩn/hiện tính lại `avg_rating`, `rating_count`; đồng thời với `update_review` của khách không deadlock.
- **Thống kê:**
  - Doanh thu chỉ tính `subtotal` của đơn `completed` theo `completed_at`: đơn tạo trong kỳ nhưng hoàn thành ngoài kỳ không tính, đơn `shipping` không tính, phí vận chuyển không tính.
  - Đơn hoàn thành lúc 23:30 giờ Việt Nam rơi đúng ngày.
  - Nhóm theo tháng; điền 0.
  - Kỳ trước cùng độ dài.
  - Tham số sai → 400.
  - `top-books` theo tổng `quantity`.

**Thử thật trên server phát triển** (tài khoản tạm, xóa sau khi thử): tạo sách, tải ảnh bìa, rồi xem `/media/covers/...`; đi hết vòng đời một đơn tới `completed`; khóa rồi mở khóa người dùng; gọi 4 API thống kê.
