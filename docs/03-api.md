# Thiết kế API

## 1. Quy ước chung

### 1.1. Định dạng

- **Tiền tố:** mọi API bắt đầu bằng `/api/`; API quản trị bắt đầu bằng `/api/admin/`.
- **Định dạng:** JSON, mã hóa UTF-8. Riêng upload ảnh bìa dùng `multipart/form-data`.
- **Giao diện:** cả phần khách hàng và phần quản trị đều làm bằng **ReactJS**, gọi các API trong tài liệu này. Không dùng Django Admin làm giao diện quản trị.

### 1.2. Xác thực

- JWT (`djangorestframework-simplejwt`). Access token sống **30 phút**, refresh token sống **7 ngày**, bật xoay vòng (rotate) và blacklist refresh token cũ.
- **Cách lưu token:**

| Token | Nơi lưu | Cách gửi |
|---|---|---|
| `access_token` | **Bộ nhớ của ứng dụng React** (biến/state), không lưu `localStorage` | Header `Authorization: Bearer <access_token>` |
| `refresh_token` | **Cookie `httpOnly`** do server đặt; JavaScript không đọc được | Trình duyệt tự gửi kèm khi gọi `/api/auth/*` |

- **Thuộc tính cookie `refresh_token`:** `HttpOnly`, `SameSite=Strict`, `Path=/api/auth/`, `Max-Age` = 7 ngày, `Secure` khi chạy thật (HTTPS).
- **Cùng nguồn (same-origin):** frontend và API được phục vụ chung một tên miền để cookie hoạt động mà không cần cấu hình CORS có cookie:
  - Môi trường phát triển: Vite chuyển tiếp (`proxy`) `/api` và `/media` sang backend.
  - Môi trường chạy thật: Nginx phục vụ bản build React và chuyển tiếp `/api`, `/media` sang Gunicorn.
- **Chống CSRF:** ngoài `SameSite=Strict`, các API `/api/auth/refresh` và `/api/auth/logout` bắt buộc có header `X-Requested-With: XMLHttpRequest`, thiếu thì trả 403.
- **Phía frontend (Axios Interceptor):**
  - Request: tự gắn header `Authorization` từ access token trong bộ nhớ; gửi kèm cookie (`withCredentials: true`).
  - Response: khi nhận 401 do access token hết hạn, tự gọi `POST /api/auth/refresh`, cập nhật access token mới rồi gửi lại request ban đầu.
  - Nếu nhiều request cùng nhận 401, chỉ gọi refresh **một lần**; các request còn lại chờ và gửi lại sau khi có token mới.
  - Nếu refresh thất bại (refresh token hết hạn hoặc bị vô hiệu hóa): xóa access token trong bộ nhớ, chuyển về trang đăng nhập.
  - **Khi tải lại trang** (access token trong bộ nhớ bị mất): ứng dụng gọi `POST /api/auth/refresh` một lần lúc khởi động để khôi phục phiên đăng nhập. Thất bại thì coi là khách vãng lai.
- `localStorage` **chỉ** dùng cho dữ liệu của khách vãng lai: giỏ hàng, thể loại quan tâm, lịch sử tìm kiếm. Không lưu token.

### 1.3. Quyền truy cập

| Ký hiệu | Ý nghĩa |
|---|---|
| 🌐 Công khai | Ai cũng gọi được. Nếu có token thì kết quả được cá nhân hóa |
| 👤 Khách hàng | Phải đăng nhập |
| 🛠 Quản trị | Phải đăng nhập với `role = admin` |

### 1.4. Phân trang

`?page=1&page_size=20` (tối đa 100). Kết quả dạng:

```json
{ "count": 120, "next": "...", "previous": null, "results": [ ... ] }
```

### 1.5. Lỗi

Trả về mã HTTP phù hợp, kèm nội dung:

```json
{ "error": { "code": "OUT_OF_STOCK", "message": "Sách đã hết hàng", "details": {} } }
```

| Mã HTTP | Khi nào |
|---|---|
| 400 | Dữ liệu không hợp lệ, vi phạm quy tắc nghiệp vụ |
| 401 | Chưa đăng nhập hoặc token hết hạn |
| 403 | Không có quyền, hoặc tài khoản bị khóa |
| 404 | Không tìm thấy |
| 409 | Xung đột, ví dụ đang có lần huấn luyện chạy |

### 1.6. Ghi nhận hành vi

Được thực hiện **tự động ở phía server** trong chính các API nghiệp vụ. Frontend không cần gọi API riêng.

| Hành vi | Ghi khi |
|---|---|
| `view` | Khách hàng gọi API chi tiết sách |
| `wishlist` | Thêm vào yêu thích |
| `cart` | Thêm vào giỏ hàng |
| `purchase` | **Đặt hàng thành công** (mỗi sách trong đơn một dòng) |
| `rating` | Tạo hoặc sửa đánh giá |

**Quy tắc khi hủy đơn:** khi một đơn chuyển sang `cancelled` (do khách hàng hoặc quản trị viên hủy), với **từng sách trong đơn**:

- Nếu khách hàng **không còn đơn nào khác chưa bị hủy** (`status ≠ cancelled`) chứa cuốn sách đó → **xóa** các bản ghi `user_interactions` có `type = 'purchase'` của khách hàng với cuốn sách đó.
- Nếu còn đơn khác chứa cuốn sách đó → giữ nguyên.
- Sau đó xóa bộ nhớ đệm gợi ý của khách hàng (`rec:user:{id}:home`).

Quy tắc này nằm trong **một hàm dùng chung** (ví dụ `orders/services.py::cancel_order`), được gọi từ cả API khách hàng hủy đơn và API quản trị viên cập nhật trạng thái. Hàm này cũng hoàn tồn kho và ghi `cancelled_at`, tất cả trong một transaction.

## 2. Tài khoản

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| POST | `/api/auth/register` | 🌐 | Đăng ký. Nhận thêm `preferred_category_ids` để chuyển thể loại quan tâm của khách vãng lai vào tài khoản (BR13) | UC07 |
| POST | `/api/auth/login` | 🌐 | Đăng nhập. Body trả về `access` và thông tin người dùng (gồm `role`); refresh token được đặt vào cookie `httpOnly`, **không** trả trong body. Tài khoản bị khóa trả 403 (BR02) | UC08, UC17 |
| POST | `/api/auth/refresh` | 🌐 | Đọc refresh token từ cookie, trả `access` mới và đặt lại cookie refresh token mới (xoay vòng). Yêu cầu header `X-Requested-With` | |
| POST | `/api/auth/logout` | 🌐 | Blacklist refresh token trong cookie và xóa cookie. Yêu cầu header `X-Requested-With` | UC09 |
| GET | `/api/me` | 👤 | Xem thông tin cá nhân | UC10 |
| PATCH | `/api/me` | 👤 | Sửa họ tên, số điện thoại, địa chỉ mặc định | UC10 |
| POST | `/api/me/change-password` | 👤 | Đổi mật khẩu (`old_password`, `new_password`) | UC10 |
| GET | `/api/me/preferred-categories` | 👤 | Xem thể loại quan tâm | UC11 |
| PUT | `/api/me/preferred-categories` | 👤 | Thay toàn bộ thể loại quan tâm (`category_ids`). Xóa bộ nhớ đệm gợi ý | UC11 |

## 3. Danh mục sách

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/categories` | 🌐 | Danh sách thể loại (dùng cho bước chọn thể loại quan tâm và bộ lọc) | UC01, UC02 |
| GET | `/api/authors` | 🌐 | Danh sách tác giả, hỗ trợ `?search=` | UC02 |
| GET | `/api/publishers` | 🌐 | Danh sách nhà xuất bản | UC02 |
| GET | `/api/books` | 🌐 | Danh sách sách đang hiển thị (`is_active = TRUE`) | UC02 |
| GET | `/api/books/{slug}` | 🌐 | Chi tiết sách. Khách hàng: ghi `view`, trả thêm `is_in_wishlist`, `can_review`, `my_review` | UC04 |
| GET | `/api/books/{slug}/reviews` | 🌐 | Đánh giá đang hiển thị của sách, mới nhất trước | UC04 |

**Tham số lọc của `GET /api/books`:**

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| `category` | `van-hoc` | Lọc theo slug thể loại |
| `author` | `12` | Lọc theo id tác giả |
| `publisher` | `3` | Lọc theo id nhà xuất bản |
| `min_price`, `max_price` | `50000`, `200000` | Khoảng giá |
| `in_stock` | `true` | Chỉ sách còn hàng |
| `ids` | `5,9,14` | Lấy nhiều sách theo id (dùng cho giỏ hàng của khách vãng lai) |
| `ordering` | `-created_at`, `price`, `-price`, `-sold_count`, `-avg_rating` | Sắp xếp |

**Dữ liệu một sách trong danh sách** (dùng chung cho mọi danh sách sách, kể cả gợi ý):

```json
{
  "id": 5, "slug": "dac-nhan-tam", "title": "Đắc Nhân Tâm",
  "authors": [{ "id": 2, "name": "Dale Carnegie" }],
  "cover_image": "/media/covers/dac-nhan-tam.jpg",
  "price": 86000, "stock": 24, "avg_rating": 4.7, "rating_count": 35, "sold_count": 120
}
```

## 4. Tìm kiếm

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/search/suggestions?q=` | 🌐 | Gợi ý ở trạng thái 1 (`q` rỗng) và trạng thái 2 (`q` từ 2 ký tự) | UC03 |
| GET | `/api/search?q=&category=&page=` | 🌐 | Kết quả tìm kiếm ở trạng thái 3 và 4. Ghi `search_logs` | UC03 |

**`/api/search/suggestions` khi `q` rỗng:**

```json
{
  "recent_keywords": ["tâm lý học", "nguyễn nhật ánh"],
  "popular_keywords": ["đắc nhân tâm", "harry potter"],
  "recommended_books": [ ... ]
}
```

`recent_keywords` chỉ có khi đã đăng nhập; khách vãng lai lấy từ trình duyệt.

**`/api/search/suggestions` khi đang nhập:**

```json
{ "books": [ ... ], "authors": [ { "id": 2, "name": "..." } ], "categories": [ { "slug": "...", "name": "..." } ] }
```

**`/api/search`:**

```json
{
  "count": 14, "next": null, "previous": null,
  "results": [ ... ],
  "did_you_mean": null,
  "fallback": null,
  "recommendations": [ ... ]
}
```

- **Có kết quả:** `results` có dữ liệu, `recommendations` là mục *"Có thể bạn cũng thích"*.
- **Không có kết quả:** `results` rỗng, `did_you_mean` là từ khóa gần đúng (nếu có), `fallback` là danh sách sách nội dung gần hoặc bán chạy.

## 5. Giỏ hàng

Giỏ hàng của khách vãng lai lưu trên trình duyệt (BR03). Các API dưới đây dành cho khách hàng đã đăng nhập.

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/cart` | 👤 | Xem giỏ: danh sách sách, số lượng, thành tiền, tạm tính | UC05 |
| POST | `/api/cart/items` | 👤 | Thêm sách (`book_id`, `quantity`). Đã có thì cộng dồn. Kiểm tra tồn kho (BR04). Ghi `cart` | UC05 |
| PATCH | `/api/cart/items/{book_id}` | 👤 | Sửa số lượng | UC05 |
| DELETE | `/api/cart/items/{book_id}` | 👤 | Xóa sách khỏi giỏ | UC05 |
| POST | `/api/cart/merge` | 👤 | Gộp giỏ của khách vãng lai vào tài khoản sau khi đăng nhập (`items: [{book_id, quantity}]`). Số lượng vượt tồn kho được giảm về tồn kho | UC05 |

## 6. Yêu thích

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/wishlist` | 👤 | Danh sách sách yêu thích | UC12 |
| POST | `/api/wishlist` | 👤 | Thêm sách (`book_id`). Ghi `wishlist`, xóa bộ nhớ đệm gợi ý | UC12 |
| DELETE | `/api/wishlist/{book_id}` | 👤 | Bỏ yêu thích | UC12 |

## 7. Đặt hàng và đơn hàng

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/checkout/summary` | 👤 | Trước khi đặt: giỏ hàng, `subtotal`, `shipping_fee`, `total_amount` và thông tin nhận hàng mặc định từ hồ sơ | UC13 |
| POST | `/api/orders` | 👤 | Đặt hàng từ giỏ hàng | UC13 |
| GET | `/api/orders` | 👤 | Lịch sử đơn hàng của mình, lọc theo `?status=` | UC14 |
| GET | `/api/orders/{code}` | 👤 | Chi tiết đơn | UC14 |
| POST | `/api/orders/{code}/cancel` | 👤 | Hủy đơn, **chỉ khi `pending`** (BR09). Gọi `cancel_order` (mục 1.6) | UC14 |

**`POST /api/orders`:**

```json
{
  "recipient_name": "Nguyễn Văn A",
  "recipient_phone": "0912345678",
  "shipping_address": "12 Trần Phú, Hà Đông, Hà Nội",
  "note": "Giao giờ hành chính"
}
```

Xử lý trong **một transaction**, khóa dòng sách (`select_for_update`) để tránh bán quá tồn kho:

1. Kiểm tra giỏ không rỗng; mọi sách còn hiển thị và đủ tồn kho.
2. **Snapshot** thông tin nhận hàng, `shipping_fee`, `book_title`, `unit_price` vào đơn (theo mục 2 của `02-database.md`).
3. Tính `subtotal`, `total_amount`; sinh `code`; `payment_method = COD`; `status = pending`.
4. Trừ tồn kho (BR07), xóa giỏ hàng.
5. Ghi `purchase` cho từng sách; xóa bộ nhớ đệm gợi ý của người dùng.

## 8. Đánh giá

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| POST | `/api/books/{slug}/reviews` | 👤 | Tạo đánh giá (`rating` 1–5, `comment`). Chỉ khi đã có đơn `completed` chứa sách này và chưa đánh giá (BR11). Ghi `rating`, cập nhật `avg_rating`, `rating_count` | UC15 |
| PATCH | `/api/reviews/{id}` | 👤 | Sửa đánh giá của chính mình | UC15 |

## 9. Gợi ý

Mọi API gợi ý trả về `source` cho biết phương pháp đã dùng (`hybrid` / `cb` / `cf` / `preference` / `popularity`). Thông tin này dùng để kiểm thử và demo.

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/recommendations/home?category_ids=` | 🌐 | *"Dành cho bạn"*. Khách hàng: Hybrid. Khách vãng lai: theo `category_ids` lấy từ trình duyệt; không có thì Popularity | UC06, UC16 |
| GET | `/api/recommendations/popular?type=` | 🌐 | `type=bestseller` hoặc `top_rated` | UC06 |
| GET | `/api/books/{slug}/similar` | 🌐 | *"Sách tương tự"* (CB) | UC06 |
| GET | `/api/books/{slug}/also-liked` | 🌐 | *"Người đọc sách này cũng thích"* (CF, dự phòng CB) | UC06 |
| GET | `/api/recommendations/cart?book_ids=` | 🌐 | *"Có thể bạn cần thêm"*. Khách hàng: lấy từ giỏ trên server, bỏ qua `book_ids`. Khách vãng lai: truyền `book_ids` từ giỏ trên trình duyệt | UC06, UC16 |

**Dữ liệu trả về:**

```json
{ "source": "hybrid", "results": [ ... ] }
```

## 10. Quản trị (🛠)

### 10.1. Danh mục và sách

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET, POST | `/api/admin/books` | Danh sách (gồm cả sách bị ẩn, lọc `?is_active=`, `?search=`, `?low_stock=true`) và thêm sách | UC18 |
| GET, PATCH | `/api/admin/books/{id}` | Xem, sửa sách; ẩn hoặc hiện bằng `is_active`. Thay đổi nội dung thì kích hoạt tính lại TF-IDF | UC18 |
| POST | `/api/admin/books/{id}/cover` | Tải ảnh bìa (`multipart/form-data`, JPG/PNG/WebP, tối đa 2 MB) | UC18 |
| GET, POST | `/api/admin/categories` | Danh sách, thêm thể loại | UC19 |
| PATCH, DELETE | `/api/admin/categories/{id}` | Sửa, xóa (chỉ xóa khi không còn sách, trả 400 nếu còn) | UC19 |
| GET, POST | `/api/admin/authors` | Như trên, cho tác giả | UC20 |
| PATCH, DELETE | `/api/admin/authors/{id}` | | UC20 |
| GET, POST | `/api/admin/publishers` | Như trên, cho nhà xuất bản | UC21 |
| PATCH, DELETE | `/api/admin/publishers/{id}` | | UC21 |

Không có API xóa sách (BR12).

**Lưu ảnh bìa:** lưu trong thư mục `media/covers/` của backend, gắn **Docker volume** để không mất khi khởi động lại container. Ảnh được phục vụ qua đường dẫn `/media/...`.

### 10.2. Đơn hàng, người dùng, đánh giá

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/orders` | Danh sách đơn, lọc `?status=`, `?search=` (mã đơn, tên, số điện thoại), `?from=&to=` | UC22 |
| GET | `/api/admin/orders/{code}` | Chi tiết đơn | UC22 |
| PATCH | `/api/admin/orders/{code}/status` | Cập nhật trạng thái (`status`) theo chuyển đổi hợp lệ bên dưới | UC22 |
| GET | `/api/admin/users` | Danh sách người dùng, lọc `?role=`, `?is_active=`, `?search=` | UC23 |
| PATCH | `/api/admin/users/{id}` | Khóa hoặc mở khóa (`is_active`). Không tự khóa chính mình | UC23 |
| GET | `/api/admin/reviews` | Danh sách đánh giá, lọc `?is_visible=`, `?book=` | UC24 |
| PATCH | `/api/admin/reviews/{id}` | Ẩn hoặc hiện (`is_visible`), cập nhật lại `avg_rating`, `rating_count` | UC24 |

**Chuyển đổi trạng thái đơn hợp lệ:**

| Từ | Quản trị viên chuyển sang được | Khách hàng | Tác động |
|---|---|---|---|
| `pending` | `confirmed`, `cancelled` | `cancelled` | Hủy: gọi `cancel_order` (mục 1.6) |
| `confirmed` | `shipping`, `cancelled` | (không được hủy) | Hủy: gọi `cancel_order` (mục 1.6) |
| `shipping` | `completed` | | Ghi `completed_at`, cộng `sold_count` |
| `completed`, `cancelled` | (không đổi được) | | |

Chuyển đổi không hợp lệ trả 400 với `code = INVALID_STATUS_TRANSITION`.

### 10.3. Mô hình gợi ý

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/recommender/status` | Trạng thái hiện tại: mô hình đang dùng, lần huấn luyện gần nhất của TF-IDF và SVD, số người dùng/sách/tương tác, có lần nào đang chạy không | UC25 |
| GET | `/api/admin/recommender/runs` | Lịch sử huấn luyện (`model_training_runs`), lọc `?model_type=` | UC25 |
| POST | `/api/admin/recommender/train` | **"Huấn luyện lại ngay"** (`model_type`: `all` / `tfidf` / `svd`). Trả 202 kèm `run_id`; trả 409 nếu đang có lần chạy cùng loại | UC25 |

Trang quản trị gọi lại `/api/admin/recommender/status` mỗi vài giây khi đang có lần huấn luyện chạy, để cập nhật trạng thái.

### 10.4. Thống kê

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/stats/overview` | Tổng doanh thu, số đơn, số khách hàng, số sách; so sánh với kỳ trước | UC26 |
| GET | `/api/admin/stats/revenue?from=&to=&group_by=` | Doanh thu theo `day` / `month` (chỉ tính đơn `completed`) | UC26 |
| GET | `/api/admin/stats/top-books?from=&to=&limit=` | Sách bán chạy trong khoảng thời gian | UC26 |
| GET | `/api/admin/stats/orders-by-status` | Số đơn theo từng trạng thái | UC26 |
