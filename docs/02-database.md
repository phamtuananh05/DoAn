# Thiết kế cơ sở dữ liệu

## 1. Tổng quan

Hệ quản trị cơ sở dữ liệu: **PostgreSQL**, truy cập qua Django ORM.

Hệ thống gồm **16 bảng**, chia thành 5 nhóm:

| Nhóm | Bảng |
|---|---|
| Tài khoản | `users`, `user_preferred_categories` |
| Danh mục sách | `categories`, `authors`, `publishers`, `books`, `book_authors`, `book_categories` |
| Mua hàng | `cart_items`, `wishlists`, `orders`, `order_items` |
| Đánh giá | `reviews` |
| Gợi ý | `user_interactions`, `search_logs`, `model_training_runs` |

Quy ước chung:
- Khóa chính `id` kiểu `BIGSERIAL`.
- Thời gian dùng `TIMESTAMPTZ`; tiền dùng `NUMERIC(12,0)` (đơn vị VNĐ), API trả về dạng số nguyên.
- Múi giờ: `TIME_ZONE = "Asia/Ho_Chi_Minh"`, `USE_TZ = True`.
- Tên bảng và tên trường viết bằng tiếng Anh, dạng `snake_case` (đặt `db_table` trong model).

## 2. Nguyên tắc lưu dữ liệu tại thời điểm đặt hàng (snapshot)

> **Quan trọng.** Khi khách hàng đặt hàng, các thông tin sau phải được **sao chép** vào `orders` và `order_items`, không được tham chiếu đến dữ liệu hiện tại:
>
> - Thông tin nhận hàng: `recipient_name`, `recipient_phone`, `shipping_address` (lấy từ hồ sơ `users` hoặc do khách nhập lúc đặt).
> - Phí vận chuyển: `shipping_fee`.
> - Tên sách và đơn giá: `book_title`, `unit_price`.
>
> Sau khi đơn được tạo, việc khách đổi địa chỉ trong hồ sơ, hoặc quản trị viên đổi tên sách, giá sách, phí vận chuyển **không được làm thay đổi** các đơn hàng đã có.
>
> **Khi hiển thị đơn cũ:** tên sách, đơn giá, số tiền, thông tin nhận hàng **luôn** lấy từ snapshot. Riêng `cover_image` và `slug` được lấy từ `books` hiện tại, chỉ để hiển thị ảnh và liên kết; sách đã bị ẩn thì hiển thị không có liên kết.

## 3. Chi tiết các bảng

### 3.1. Nhóm tài khoản

**`users`**: người dùng, gồm cả khách hàng và quản trị viên (phân biệt bằng `role`)

Model kế thừa `AbstractBaseUser` (không dùng `PermissionsMixin`), `USERNAME_FIELD = "email"`. Phân quyền chỉ dựa vào `role`, không dùng `is_staff`/`is_superuser`.

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| email | VARCHAR(255) | UNIQUE, NOT NULL | Dùng để đăng nhập (BR01). Chuẩn hóa về chữ thường trước khi lưu |
| password | VARCHAR(128) | NOT NULL | Mật khẩu đã mã hóa |
| full_name | VARCHAR(100) | NOT NULL | |
| phone | VARCHAR(15) | | Số điện thoại mặc định |
| address | VARCHAR(255) | | Địa chỉ nhận hàng mặc định |
| role | VARCHAR(20) | NOT NULL, mặc định `customer` | `customer` / `admin` |
| is_active | BOOLEAN | NOT NULL, mặc định TRUE | FALSE = bị khóa (BR02) |
| is_simulated | BOOLEAN | NOT NULL, mặc định FALSE | Người dùng giả do `generate_simulated_data` tạo (`04-goi-y.md` mục 10) |
| date_joined | TIMESTAMPTZ | NOT NULL | |
| last_login | TIMESTAMPTZ | | |

Ràng buộc: UNIQUE (`LOWER(email)`), chặn email trùng khác hoa thường cả khi ghi bằng `bulk_create`/`update` (không qua bước chuẩn hóa).

**`user_preferred_categories`**: thể loại quan tâm (UC01, UC11)

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NOT NULL | |
| category_id | BIGINT | FK → categories, NOT NULL | |
| created_at | TIMESTAMPTZ | NOT NULL | |

Ràng buộc: UNIQUE (`user_id`, `category_id`).

### 3.2. Nhóm danh mục sách

**`categories`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| name | VARCHAR(100) | UNIQUE, NOT NULL | |
| slug | VARCHAR(120) | UNIQUE, NOT NULL | Dùng cho đường dẫn |
| description | TEXT | | |

**`authors`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| name | VARCHAR(150) | NOT NULL | |
| bio | TEXT | | Tiểu sử |

**`publishers`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| name | VARCHAR(150) | UNIQUE, NOT NULL | |

**`books`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| title | VARCHAR(255) | NOT NULL | |
| slug | VARCHAR(280) | UNIQUE, NOT NULL | |
| description | TEXT | NOT NULL | Mô tả sách, dùng cho TF-IDF |
| price | NUMERIC(12,0) | NOT NULL, ≥ 0 | Giá hiện tại |
| stock | INTEGER | NOT NULL, ≥ 0 | Tồn kho (BR04) |
| cover_image | VARCHAR(255) | | Đường dẫn ảnh bìa |
| publisher_id | BIGINT | FK → publishers, NOT NULL | Nhà xuất bản là thông tin bắt buộc (cột bắt buộc trong file nhập sách và trang quản trị) |
| publish_year | SMALLINT | | |
| pages | INTEGER | | |
| is_active | BOOLEAN | NOT NULL, mặc định TRUE | FALSE = bị ẩn (BR12) |
| sold_count | INTEGER | NOT NULL, mặc định 0 | Số lượng đã bán, dùng cho gợi ý bán chạy |
| avg_rating | NUMERIC(2,1) | NOT NULL, mặc định 0 | Điểm đánh giá trung bình |
| rating_count | INTEGER | NOT NULL, mặc định 0 | Số lượt đánh giá |
| created_at | TIMESTAMPTZ | NOT NULL | |
| updated_at | TIMESTAMPTZ | NOT NULL | Thay đổi nội dung thì tính lại TF-IDF |

`sold_count`, `avg_rating`, `rating_count` là trường tính sẵn: cập nhật khi đơn hàng chuyển sang `completed` hoặc khi có đánh giá mới/sửa/ẩn. `avg_rating`, `rating_count` chỉ tính các đánh giá `is_visible = TRUE`. Sau khi tạo hoặc xóa dữ liệu mô phỏng, ba trường này được **tính lại toàn bộ** từ dữ liệu trong DB. Mục đích là truy vấn sách bán chạy và đánh giá cao nhanh hơn.

**`book_authors`**: một sách có thể có nhiều tác giả

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| id | BIGSERIAL | PK |
| book_id | BIGINT | FK → books, NOT NULL |
| author_id | BIGINT | FK → authors, NOT NULL |
| position | SMALLINT | NOT NULL, ≥ 0. Thứ tự hiển thị tác giả của sách: 0, 1, 2... |

Ràng buộc: UNIQUE (`book_id`, `author_id`), UNIQUE (`book_id`, `position`).

Thứ tự tác giả (danh sách, chi tiết, giỏ hàng, yêu thích, gợi ý, văn bản TF-IDF) luôn đọc theo `position` tăng dần, không theo `id` dòng hay tên. Ghi qua một hàm duy nhất `catalog/services.py::set_book_authors(book, author_ids)`: `position` = vị trí trong `author_ids`; thứ tự đổi thì xóa các dòng của sách rồi chèn lại (tránh vướng UNIQUE khi hoán đổi). Không dùng `book.authors.set/add` (không ghi được `position`). `import_books` ghi theo thứ tự cột `authors` trong CSV; API quản trị theo thứ tự `author_ids`. Dữ liệu có trước khi thêm cột được đánh `position` theo `author_id` tăng dần (migration `0003`), sau đó lệnh `sync_author_order data/books.csv` sắp lại theo CSV.

Khai báo bằng model trung gian (`ManyToManyField(through=...)`) để đặt được `on_delete` ở mục 6 (bảng nối mặc định của Django luôn dùng `CASCADE`).

**`book_categories`**: một sách có thể thuộc nhiều thể loại

| Trường | Kiểu | Ràng buộc |
|---|---|---|
| id | BIGSERIAL | PK |
| book_id | BIGINT | FK → books, NOT NULL |
| category_id | BIGINT | FK → categories, NOT NULL |

Ràng buộc: UNIQUE (`book_id`, `category_id`). Khai báo bằng model trung gian như `book_authors`.

### 3.3. Nhóm mua hàng

**`cart_items`**: giỏ hàng của khách hàng đã đăng nhập (giỏ của khách vãng lai lưu trên trình duyệt, BR03)

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NOT NULL | |
| book_id | BIGINT | FK → books, NOT NULL | |
| quantity | INTEGER | NOT NULL, ≥ 1 | |
| added_at | TIMESTAMPTZ | NOT NULL | |

Ràng buộc: UNIQUE (`user_id`, `book_id`).

**`wishlists`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NOT NULL | |
| book_id | BIGINT | FK → books, NOT NULL | |
| created_at | TIMESTAMPTZ | NOT NULL | |

Ràng buộc: UNIQUE (`user_id`, `book_id`).

**`orders`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| code | VARCHAR(20) | UNIQUE, NOT NULL | Mã đơn hiển thị, ví dụ `DH20270115000123` (cách sinh ở dưới) |
| user_id | BIGINT | FK → users, NOT NULL | |
| recipient_name | VARCHAR(100) | NOT NULL | **Snapshot** lúc đặt hàng |
| recipient_phone | VARCHAR(15) | NOT NULL | **Snapshot** lúc đặt hàng |
| shipping_address | VARCHAR(255) | NOT NULL | **Snapshot** lúc đặt hàng |
| note | TEXT | | Ghi chú của khách |
| subtotal | NUMERIC(12,0) | NOT NULL | Tổng tiền sách = Σ (`unit_price` × `quantity`) |
| shipping_fee | NUMERIC(12,0) | NOT NULL, **không có giá trị mặc định** | **Snapshot** phí vận chuyển lúc đặt hàng, lấy từ `settings.SHIPPING_FEE` |
| total_amount | NUMERIC(12,0) | NOT NULL | = `subtotal` + `shipping_fee` |
| payment_method | VARCHAR(20) | NOT NULL, mặc định `COD` | Chừa sẵn cho VNPay sau này |
| status | VARCHAR(20) | NOT NULL, mặc định `pending` | `pending` / `confirmed` / `shipping` / `completed` / `cancelled` |
| created_at | TIMESTAMPTZ | NOT NULL | |
| updated_at | TIMESTAMPTZ | NOT NULL | |
| completed_at | TIMESTAMPTZ | | |
| cancelled_at | TIMESTAMPTZ | | |

Phí vận chuyển cố định **30.000đ**, khai báo một chỗ trong cấu hình (`settings.SHIPPING_FEE`). Giá trị này được chép vào `orders.shipping_fee` lúc đặt hàng; không đặt giá trị mặc định ở DB hay model.

**Cách sinh `code`:** `"DH"` + ngày đặt dạng `YYYYMMDD` (múi giờ `Asia/Ho_Chi_Minh`) + `id` của đơn đệm 6 chữ số. Ví dụ đơn `id = 123` đặt ngày 15/01/2027 có mã `DH20270115000123`. Mã được sinh ngay sau khi tạo dòng đơn, trong cùng transaction đặt hàng. Vì dựa trên `id` nên an toàn khi có nhiều đơn đồng thời, không cần bảng đếm.

**`order_items`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| order_id | BIGINT | FK → orders, NOT NULL | |
| book_id | BIGINT | FK → books, NOT NULL | |
| book_title | VARCHAR(255) | NOT NULL | **Snapshot** tên sách lúc đặt hàng |
| unit_price | NUMERIC(12,0) | NOT NULL | **Snapshot** đơn giá lúc đặt hàng (BR08) |
| quantity | INTEGER | NOT NULL, ≥ 1 | |

### 3.4. Nhóm đánh giá

**`reviews`**

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NOT NULL | |
| book_id | BIGINT | FK → books, NOT NULL | |
| rating | SMALLINT | NOT NULL, 1–5 | |
| comment | TEXT | | |
| is_visible | BOOLEAN | NOT NULL, mặc định TRUE | Quản trị viên ẩn đánh giá vi phạm (UC24) |
| created_at | TIMESTAMPTZ | NOT NULL | |
| updated_at | TIMESTAMPTZ | NOT NULL | |

Ràng buộc: UNIQUE (`user_id`, `book_id`) (BR11).

### 3.5. Nhóm gợi ý

**`user_interactions`**: hành vi của khách hàng với sách, dữ liệu đầu vào cho SVD (UC27)

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NOT NULL | |
| book_id | BIGINT | FK → books, NOT NULL | |
| type | VARCHAR(20) | NOT NULL | `view` / `wishlist` / `cart` / `purchase` / `rating` |
| value | SMALLINT | | Số sao khi `type = rating` |
| is_simulated | BOOLEAN | NOT NULL, mặc định FALSE | Đánh dấu dữ liệu mô phỏng |
| created_at | TIMESTAMPTZ | NOT NULL | Với `rating`: cập nhật lại khi sửa đánh giá |

Chỉ mục: (`user_id`, `created_at`), (`book_id`), (`type`).

Ràng buộc: UNIQUE (`user_id`, `book_id`) WHERE `type = 'rating'`.

- Mỗi cặp (người dùng, sách) chỉ có **một** dòng `type = rating`; sửa đánh giá thì cập nhật `value` của dòng đó. Đánh giá bị quản trị viên ẩn vẫn giữ dòng `rating`.
- Không ghi hành vi của tài khoản `role = admin`.

Điểm quy đổi cho từng loại hành vi được quy định trong `04-goi-y.md`, không lưu cố định trong bảng. Như vậy có thể đổi cách tính mà không phải sửa dữ liệu.

**`search_logs`**: lịch sử tìm kiếm, dùng cho từ khóa tìm gần đây của khách hàng và từ khóa phổ biến (`04-goi-y.md` mục 8); không dùng trong Hybrid

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| user_id | BIGINT | FK → users, NULL được | NULL nếu là khách vãng lai |
| keyword | VARCHAR(255) | NOT NULL | Từ khóa đã chuẩn hóa (chữ thường, bỏ khoảng trắng thừa) |
| category_id | BIGINT | FK → categories, NULL được | Nếu tìm theo thể loại |
| result_count | INTEGER | NOT NULL | Số kết quả trả về |
| created_at | TIMESTAMPTZ | NOT NULL | |

Chỉ mục: (`keyword`), (`user_id`, `created_at`).

Lượt tìm của khách vãng lai vẫn được ghi (không gắn người dùng) để thống kê, nhưng không dùng cho danh sách từ khóa phổ biến (chỉ đếm khách hàng đã đăng nhập, theo số người khác nhau). Lịch sử tìm kiếm *hiển thị* cho khách vãng lai lấy từ trình duyệt (BR14). Không ghi lượt tìm của quản trị viên.

**`model_training_runs`**: lịch sử huấn luyện mô hình gợi ý (UC25, UC28)

| Trường | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| id | BIGSERIAL | PK | |
| model_type | VARCHAR(20) | NOT NULL | `tfidf` / `svd` |
| status | VARCHAR(20) | NOT NULL | `running` / `success` / `failed` |
| trigger | VARCHAR(20) | NOT NULL | `schedule` / `manual` / `data_change` |
| triggered_by | BIGINT | FK → users, NULL được | Quản trị viên bấm huấn luyện lại |
| num_users | INTEGER | | Số người dùng tham gia huấn luyện |
| num_books | INTEGER | | |
| num_interactions | INTEGER | | |
| metrics | JSONB | | Ví dụ `{"rmse": 0.92, "precision_at_10": 0.18}` |
| artifact_path | VARCHAR(255) | | Đường dẫn file mô hình đã lưu |
| error_message | TEXT | | |
| started_at | TIMESTAMPTZ | NOT NULL | |
| finished_at | TIMESTAMPTZ | | |

## 4. Dữ liệu không lưu trong PostgreSQL

| Dữ liệu | Nơi lưu | Lý do |
|---|---|---|
| Ma trận TF-IDF, mô hình SVD | File `.joblib` trong thư mục `artifacts/` | Kích thước lớn, chỉ cần nạp khi tính gợi ý |
| Kết quả gợi ý đã tính sẵn (theo người dùng, theo sách) | Redis | Trả về nhanh, xóa khi huấn luyện lại |
| Giỏ hàng, thể loại quan tâm, lịch sử tìm kiếm của khách vãng lai | `localStorage` trên trình duyệt | Khách chưa có tài khoản (BR03, BR13, BR14) |

## 5. Quan hệ giữa các bảng

- `users` 1 – n `orders`, `cart_items`, `wishlists`, `reviews`, `user_interactions`, `search_logs`
- `users` n – n `categories` (qua `user_preferred_categories`)
- `orders` 1 – n `order_items`
- `books` 1 – n `order_items`, `cart_items`, `wishlists`, `reviews`, `user_interactions`
- `books` n – n `authors` (qua `book_authors`)
- `books` n – n `categories` (qua `book_categories`)
- `publishers` 1 – n `books`

## 6. Quy tắc xóa dữ liệu

Nguyên tắc nghiệp vụ:
- `books`: không xóa, chỉ ẩn (`is_active = FALSE`) (BR12). Không có API xóa sách.
- `users`: không xóa, chỉ khóa (`is_active = FALSE`). Ngoại lệ duy nhất: `clear_simulated_data` xóa người dùng giả (`04-goi-y.md` mục 10).
- `categories`, `authors`, `publishers`: chỉ xóa được khi không còn sách nào liên kết.
- `orders`: không xóa, chỉ hủy (`status = cancelled`).

Hành vi `on_delete` của các khóa ngoại:

| Khóa ngoại | `on_delete` |
|---|---|
| `orders.user_id` | `PROTECT` |
| `order_items.order_id` | `CASCADE` |
| `order_items.book_id` | `PROTECT` |
| `reviews.user_id` | `CASCADE` |
| `reviews.book_id` | `PROTECT` |
| `user_interactions.user_id`, `user_interactions.book_id` | `CASCADE` |
| `cart_items.user_id`, `cart_items.book_id` | `CASCADE` |
| `wishlists.user_id`, `wishlists.book_id` | `CASCADE` |
| `user_preferred_categories.user_id`, `user_preferred_categories.category_id` | `CASCADE` |
| `search_logs.user_id`, `search_logs.category_id` | `SET_NULL` |
| `model_training_runs.triggered_by` | `SET_NULL` |
| `books.publisher_id` | `PROTECT` |
| `book_authors.book_id`, `book_categories.book_id` | `CASCADE` |
| `book_authors.author_id`, `book_categories.category_id` | `PROTECT` |
