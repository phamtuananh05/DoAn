# Thiết kế API

## 1. Quy ước chung

### 1.1. Định dạng

- **Tiền tố:** mọi API bắt đầu bằng `/api/`; API quản trị bắt đầu bằng `/api/admin/`.
- **Định dạng:** JSON, mã hóa UTF-8. Riêng upload ảnh bìa dùng `multipart/form-data`.
- **Giao diện:** cả phần khách hàng và phần quản trị đều làm bằng **ReactJS**, gọi các API trong tài liệu này. Không dùng Django Admin làm giao diện quản trị.

### 1.2. Xác thực

- JWT (`djangorestframework-simplejwt`). Access token sống **30 phút**, refresh token sống **7 ngày**, bật xoay vòng (rotate) và blacklist refresh token cũ. Chấp nhận đồng hồ server lệch tối đa 5 giây khi kiểm tra `iat`, `exp` (`LEEWAY`).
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
  - Response: **chỉ** khi nhận 401 có `code = TOKEN_INVALID` (access token hết hạn hoặc không hợp lệ) mới tự gọi `POST /api/auth/refresh`, cập nhật access token mới rồi gửi lại request ban đầu. 401 `NOT_AUTHENTICATED` (không gửi token) không gọi refresh. Không tự refresh khi chính request `/api/auth/refresh` bị lỗi.
  - Nếu nhiều request cùng nhận 401, chỉ gọi refresh **một lần**; các request còn lại chờ và gửi lại sau khi có token mới.
  - Nếu refresh thất bại (refresh token hết hạn hoặc bị vô hiệu hóa): xóa access token trong bộ nhớ, chuyển về trang đăng nhập.
  - **Khi tải lại trang** (access token trong bộ nhớ bị mất): ứng dụng gọi `POST /api/auth/refresh` một lần lúc khởi động để khôi phục phiên đăng nhập. Thất bại thì coi là khách vãng lai.
  - Nhận 403 `ACCOUNT_LOCKED` ở bất kỳ request nào (kể cả `/api/auth/refresh`): xóa access token, đăng xuất và thông báo tài khoản bị khóa. Riêng `/api/auth/login`: người dùng chưa có phiên nên form đăng nhập tự hiển thị thông báo, không xử lý chung.
- **Luồng sau đăng nhập (frontend):** chỉ với `role = customer` (hai API dưới là 👤). Hai việc độc lập; lỗi không chặn đăng nhập:
  1. Giỏ khách vãng lai không rỗng → `POST /api/cart/merge`; thành công thì xóa giỏ trong `localStorage`, lỗi thì giữ lại.
  2. Có thể loại quan tâm trong `localStorage` → `GET /api/me/preferred-categories`; tài khoản chưa có thể loại nào thì lọc id theo `GET /api/categories` (PUT trả 400 nếu có id không tồn tại) rồi `PUT /api/me/preferred-categories` (BR13). Dữ liệu `localStorage` giữ nguyên.
  - Đăng ký dùng lại luồng này sau khi tự đăng nhập (bước 2 thấy tài khoản đã có thể loại nên không `PUT`).
- **Tài khoản bị khóa (BR02):**
  - Mỗi request có token đều kiểm tra `is_active` của người dùng. Tài khoản bị khóa: mọi API cần đăng nhập và cả `/api/auth/refresh` đều trả **403 `ACCOUNT_LOCKED`** (kể cả khi access token còn hạn).
  - Khi quản trị viên khóa tài khoản: blacklist **toàn bộ** refresh token của người đó.
  - Đăng nhập đúng mật khẩu mới báo `ACCOUNT_LOCKED`; sai mật khẩu luôn trả `INVALID_CREDENTIALS` (không lộ trạng thái tài khoản).
- **Lỗi ở `/api/auth/refresh`:** thiếu cookie trả 401 `NOT_AUTHENTICATED`; token hỏng, hết hạn hoặc đã blacklist trả 401 `TOKEN_INVALID`, riêng token đã blacklist (chữ ký đúng, còn hạn) của tài khoản bị khóa trả 403 `ACCOUNT_LOCKED`. Mọi lỗi đều kèm lệnh xóa cookie, **trừ** 403 `CSRF_HEADER_MISSING` (request có thể do trang web lạ gửi, không được làm người dùng bị đăng xuất).
- **Đổi mật khẩu:** blacklist mọi refresh token khác của người dùng; phiên hiện tại được cấp access token và cookie refresh token mới.
- `localStorage` **chỉ** dùng cho dữ liệu của khách vãng lai: giỏ hàng, thể loại quan tâm, lịch sử tìm kiếm. Không lưu token.

### 1.3. Quyền truy cập

| Ký hiệu | Ý nghĩa |
|---|---|
| 🌐 Công khai | Ai cũng gọi được. Nếu có token thì kết quả được cá nhân hóa |
| 🔑 Đã đăng nhập | Phải đăng nhập, mọi vai trò (khách hàng và quản trị viên) |
| 👤 Khách hàng | Phải đăng nhập và **chỉ khách hàng** (`role = customer`). Chưa đăng nhập trả 401 `NOT_AUTHENTICATED`; quản trị viên gọi trả **403 `PERMISSION_DENIED`** (permission `accounts/permissions.py::IsCustomer`) |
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
| 405 | Phương thức HTTP không được hỗ trợ |
| 409 | Xung đột, ví dụ đang có lần huấn luyện chạy |
| 415 | Định dạng dữ liệu gửi lên không được hỗ trợ |
| 429 | Gửi quá nhiều request trong thời gian ngắn (giới hạn tần suất) |
| 500 | Lỗi không lường trước; chỉ trả thông báo chung, chi tiết ghi vào log |

**Danh sách mã lỗi (`code`):**

| `code` | HTTP | Khi nào |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Dữ liệu không hợp lệ hoặc JSON sai cú pháp; `details` chứa lỗi theo từng trường (lỗi không gắn trường nằm trong `non_field_errors`) |
| `EMAIL_EXISTS` | 400 | Đăng ký bằng email đã tồn tại (BR01) |
| `INVALID_CREDENTIALS` | 401 | Sai email hoặc mật khẩu |
| `WRONG_PASSWORD` | 400 | Đổi mật khẩu nhưng `old_password` sai |
| `NOT_AUTHENTICATED` | 401 | Chưa đăng nhập (không gửi token) |
| `TOKEN_INVALID` | 401 | Token hết hạn hoặc không hợp lệ; frontend gọi refresh khi gặp mã này |
| `ACCOUNT_LOCKED` | 403 | Tài khoản bị khóa (BR02) |
| `PERMISSION_DENIED` | 403 | Không có quyền (ví dụ khách hàng gọi API quản trị) |
| `CSRF_HEADER_MISSING` | 403 | Thiếu header `X-Requested-With` ở `/api/auth/refresh`, `/api/auth/logout` |
| `NOT_FOUND` | 404 | Không tìm thấy |
| `BOOK_UNAVAILABLE` | 400 | Sách bị ẩn (thêm giỏ, yêu thích, đặt hàng) |
| `OUT_OF_STOCK` | 400 | Không đủ tồn kho; `details` gồm `book_id`, `available` (tồn kho hiện tại). Ở giỏ hàng có thêm `in_cart` (số lượng đang có trong giỏ) |
| `CART_EMPTY` | 400 | Đặt hàng khi giỏ rỗng |
| `CANNOT_CANCEL` | 400 | Khách hủy đơn không ở trạng thái `pending` (BR09) |
| `INVALID_STATUS_TRANSITION` | 400 | Quản trị viên chuyển trạng thái đơn không hợp lệ |
| `NOT_PURCHASED` | 400 | Đánh giá sách chưa có trong đơn `completed` (BR11) |
| `ALREADY_REVIEWED` | 400 | Đánh giá lần hai cùng một sách (BR11) |
| `IN_USE` | 400 | Xóa thể loại, tác giả, nhà xuất bản còn sách liên kết |
| `CANNOT_LOCK_SELF` | 400 | Quản trị viên tự khóa chính mình |
| `INVALID_FILE` | 400 | Ảnh bìa sai định dạng hoặc quá 2 MB |
| `TRAINING_RUNNING` | 409 | Đang có lần huấn luyện cùng loại |
| `METHOD_NOT_ALLOWED` | 405 | Gọi API bằng phương thức không được hỗ trợ |
| `UNSUPPORTED_MEDIA_TYPE` | 415 | `Content-Type` không được hỗ trợ (chỉ nhận JSON, `multipart/form-data`) |
| `TOO_MANY_REQUESTS` | 429 | Vượt giới hạn tần suất: `/api/auth/login` 10 lần/phút, `/api/auth/register` 5 lần/phút (theo IP); `/api/search/suggestions` 120 lần/phút, `/api/search` 60 lần/phút (theo người dùng, chưa đăng nhập thì theo IP). `details.retry_after` là số giây cần chờ (kèm header `Retry-After`) |
| `INTERNAL_ERROR` | 500 | Lỗi không lường trước; `details` rỗng |

Thêm mã mới khi cần thì cập nhật bảng này.

### 1.6. Ghi nhận hành vi

Được thực hiện **tự động ở phía server** trong chính các API nghiệp vụ. Frontend không cần gọi API riêng.

| Hành vi | Ghi khi |
|---|---|
| `view` | Khách hàng gọi API chi tiết sách. Không ghi thêm nếu cùng (người dùng, sách) đã có dòng `view` trong `VIEW_DEDUP_MINUTES` phút gần nhất (`04-goi-y.md` mục 2.1). Lượt xem **đầu tiên** của cặp (người dùng, sách) xóa bộ nhớ đệm `rec:user:{id}:home` |
| `wishlist` | Thêm vào yêu thích (lần thêm lặp lại không ghi) |
| `cart` | Thêm vào giỏ hàng; gộp giỏ (chỉ với sách **mới** được thêm vào giỏ trên server). Có sách mới vào giỏ thì xóa bộ nhớ đệm `rec:user:{id}:home` |
| `purchase` | **Đặt hàng thành công** (mỗi sách trong đơn một dòng) |
| `rating` | Tạo đánh giá thì thêm dòng; sửa đánh giá thì **cập nhật** dòng đã có (mỗi cặp người dùng – sách một dòng) |

Không ghi hành vi của tài khoản `role = admin`.

**Quy tắc khi hủy đơn:** khi một đơn chuyển sang `cancelled` (do khách hàng hoặc quản trị viên hủy), với **từng sách trong đơn**:

- Nếu khách hàng **không còn đơn nào khác chưa bị hủy** (`status ≠ cancelled`) chứa cuốn sách đó → **xóa** các bản ghi `user_interactions` có `type = 'purchase'` của khách hàng với cuốn sách đó.
- Nếu còn đơn khác chứa cuốn sách đó → giữ nguyên.
- Sau đó xóa bộ nhớ đệm gợi ý của khách hàng (`rec:user:{id}:home`).

Quy tắc này nằm trong **một hàm dùng chung** (ví dụ `orders/services.py::cancel_order`), được gọi từ cả API khách hàng hủy đơn và API quản trị viên cập nhật trạng thái. Hàm này cũng hoàn tồn kho và ghi `cancelled_at`, tất cả trong một transaction.

### 1.7. Kiểm tra dữ liệu

| Trường | Quy tắc |
|---|---|
| `email` | Đúng định dạng email; chuẩn hóa về chữ thường trước khi lưu và khi đăng nhập |
| `password`, `new_password` | Tối thiểu 8 ký tự, không được toàn chữ số |
| `full_name`, `recipient_name` | Bắt buộc, không rỗng sau khi bỏ khoảng trắng đầu cuối, tối đa 100 ký tự |
| `phone`, `recipient_phone` | Số điện thoại Việt Nam: đúng 10 chữ số, bắt đầu bằng `0` |
| `shipping_address` | Bắt buộc, không rỗng, tối đa 255 ký tự |
| `note` (đơn hàng) | Tùy chọn (`null` hoặc rỗng được), bỏ khoảng trắng đầu cuối, tối đa 500 ký tự |
| `quantity` | Số nguyên ≥ 1 |
| `rating` | Số nguyên 1–5 |
| `comment` (đánh giá) | Tùy chọn (`null` hoặc rỗng được, lưu thành chuỗi rỗng), bỏ khoảng trắng đầu cuối, tối đa 2000 ký tự |

Lỗi kiểm tra trả 400 `VALIDATION_ERROR`, `details` dạng `{ "<tên trường>": ["<thông báo tiếng Việt>"] }`.

## 2. Tài khoản

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| POST | `/api/auth/register` | 🌐 | Đăng ký. Bắt buộc `email`, `password`, `full_name`; tùy chọn `preferred_category_ids` để chuyển thể loại quan tâm của khách vãng lai vào tài khoản (BR13). Email trùng trả 400 `EMAIL_EXISTS`. Thành công trả 201 kèm thông tin người dùng, **không** cấp token: frontend tự gọi `/api/auth/login` ngay sau đó | UC07 |
| POST | `/api/auth/login` | 🌐 | Đăng nhập. Body trả về `access` và thông tin người dùng (gồm `role`); refresh token được đặt vào cookie `httpOnly`, **không** trả trong body. Tài khoản bị khóa trả 403 (BR02) | UC08, UC17 |
| POST | `/api/auth/refresh` | 🌐 | Đọc refresh token từ cookie, trả `access` mới và đặt lại cookie refresh token mới (xoay vòng). Yêu cầu header `X-Requested-With` | |
| POST | `/api/auth/logout` | 🌐 | Blacklist refresh token trong cookie và xóa cookie; trả 204, kể cả khi không có cookie hoặc cookie hỏng. Yêu cầu header `X-Requested-With` | UC09 |
| GET | `/api/me` | 🔑 | Xem thông tin cá nhân | UC10 |
| PATCH | `/api/me` | 🔑 | Sửa họ tên, số điện thoại, địa chỉ mặc định | UC10 |
| POST | `/api/me/change-password` | 🔑 | Đổi mật khẩu (`old_password`, `new_password`). Blacklist các refresh token khác; trả `access` mới và đặt lại cookie refresh token (mục 1.2) | UC10 |
| GET | `/api/me/preferred-categories` | 👤 | Xem thể loại quan tâm | UC11 |
| PUT | `/api/me/preferred-categories` | 👤 | Thay toàn bộ thể loại quan tâm (`category_ids`). Xóa bộ nhớ đệm gợi ý | UC11 |

## 3. Danh mục sách

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/categories` | 🌐 | Danh sách thể loại (dùng cho bước chọn thể loại quan tâm và bộ lọc). Trả **mảng đầy đủ**, không phân trang: `[{id, name, slug}]` | UC01, UC02 |
| GET | `/api/authors` | 🌐 | Danh sách tác giả `{id, name}`, **có phân trang** (mục 1.4), hỗ trợ `?search=` (không phân biệt dấu, hoa thường) | UC02 |
| GET | `/api/publishers` | 🌐 | Danh sách nhà xuất bản. Trả **mảng đầy đủ**, không phân trang: `[{id, name}]` | UC02 |
| GET | `/api/books` | 🌐 | Danh sách sách đang hiển thị (`is_active = TRUE`), có phân trang | UC02 |
| GET | `/api/books/{slug}` | 🌐 | Chi tiết sách. Sách bị ẩn hoặc không tồn tại trả 404 `NOT_FOUND`. Khách hàng: ghi `view` (mục 1.6) | UC04 |
| GET | `/api/books/{slug}/reviews` | 🌐 | Đánh giá đang hiển thị của sách, mới nhất trước, có phân trang. Mỗi đánh giá: `id`, `user_name` (họ tên, không trả email), `rating`, `comment`, `created_at`, `updated_at`. Sách bị ẩn trả 404 | UC04 |

Thể loại, tác giả, nhà xuất bản sắp xếp theo tên đã bỏ dấu.

**Tham số lọc của `GET /api/books`:**

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| `category` | `van-hoc` | Lọc theo slug thể loại |
| `author` | `12` | Lọc theo id tác giả |
| `publisher` | `3` | Lọc theo id nhà xuất bản |
| `min_price`, `max_price` | `50000`, `200000` | Khoảng giá |
| `in_stock` | `true` | Chỉ sách còn hàng |
| `q` | `dac nhan tam` | Tìm đơn giản: lọc bằng `unaccent` + `ILIKE` trên tên sách và tên tác giả. Giao diện không còn dùng tham số này từ B20: ô tìm kiếm dùng `/api/search`, đường dẫn `/books?q=` chuyển sang trang `/search`. Mọi sách khớp ở đây đều có trong kết quả `/api/search` |
| `ids` | `5,9,14` | Lấy nhiều sách theo id (dùng cho giỏ hàng của khách vãng lai), tối đa **100 id**. **Không** trả sách bị ẩn; frontend tự xóa các sách không còn được trả về khỏi giỏ trên trình duyệt. Kết quả vẫn phân trang: frontend gửi kèm `page_size=100` |
| `ordering` | `-created_at`, `price`, `-price`, `-sold_count`, `-avg_rating` | Sắp xếp. Mặc định `-created_at`; giá trị bằng nhau thì sách mới thêm (id lớn hơn) đứng trước |

Tham số sai (giá không phải số nguyên không âm, `author`/`publisher` không phải số nguyên dương, `in_stock` khác `true`/`false`, `ordering` ngoài danh sách, `ids` sai định dạng hoặc quá 100 id) trả 400 `VALIDATION_ERROR`, `details` theo tên tham số. `category` không tồn tại thì trả danh sách rỗng.

**Dữ liệu một sách trong danh sách** (dùng chung cho mọi danh sách sách, kể cả gợi ý):

```json
{
  "id": 5, "slug": "dac-nhan-tam", "title": "Đắc Nhân Tâm",
  "authors": [{ "id": 2, "name": "Dale Carnegie" }],
  "cover_image": "/media/covers/dac-nhan-tam.jpg",
  "price": 86000, "stock": 24, "avg_rating": 4.7, "rating_count": 35, "sold_count": 120
}
```

`price` là số nguyên VNĐ; `avg_rating` là số (không phải chuỗi); `cover_image` là `null` khi sách chưa có ảnh bìa; `authors` giữ thứ tự tác giả như khi nhập.

**Chi tiết sách** (`GET /api/books/{slug}`) gồm mọi trường ở trên, thêm:

```json
{
  "description": "...",
  "publisher": { "id": 3, "name": "NXB Tổng hợp TP.HCM" },
  "categories": [{ "id": 1, "name": "Kỹ năng sống", "slug": "ky-nang-song" }],
  "publish_year": 2020, "pages": 320,
  "is_in_wishlist": false,
  "can_review": false,
  "my_review": {
    "id": 7, "rating": 4, "comment": "...", "is_visible": false,
    "created_at": "...", "updated_at": "..."
  }
}
```

- Ba trường `is_in_wishlist`, `can_review`, `my_review` **luôn có**. Khách vãng lai nhận `false`, `false`, `null`.
- `can_review = true` khi người dùng đã có đơn `completed` chứa sách này và chưa đánh giá (BR11).
- `my_review` là đánh giá của chính người dùng với sách này, `null` nếu chưa đánh giá. **Trả cả khi đánh giá bị quản trị viên ẩn**, kèm `is_visible = false`, để khách hàng biết đánh giá của mình đang bị ẩn (vẫn sửa được qua `PATCH /api/reviews/{id}`).

## 4. Tìm kiếm

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/search/suggestions?q=&category_ids=` | 🌐 | Gợi ý ở trạng thái 1 (`q` rỗng) và trạng thái 2 (`q` từ 2 ký tự). Không ghi `search_logs` | UC03 |
| GET | `/api/search?q=&category=&page=` | 🌐 | Kết quả tìm kiếm ở trạng thái 3 và 4. Trang 1 ghi `search_logs` | UC03 |

Quy tắc chung (`04-goi-y.md` mục 8):

- `q` được chuẩn hóa (NFC, chữ thường, gộp khoảng trắng; giữ dấu), tối đa **100 ký tự**; dài hơn trả 400 `VALIDATION_ERROR` (`details.q`). Ở `/api/search`, `q` thiếu, rỗng hoặc chỉ có khoảng trắng trả 400 `VALIDATION_ERROR`.
- Ký tự đặc biệt được tìm như chữ thường (`%`, `_` không phải ký tự đại diện).
- `category` (slug) không tồn tại thì không có kết quả, như `GET /api/books`.
- Giới hạn tần suất (theo người dùng nếu đã đăng nhập, theo IP nếu chưa): `/api/search/suggestions` 120 lần/phút, `/api/search` 60 lần/phút; vượt trả 429 `TOO_MANY_REQUESTS`.

**`/api/search/suggestions` khi `q` rỗng:**

```json
{
  "recent_keywords": ["tâm lý học", "nguyễn nhật ánh"],
  "popular_keywords": ["đắc nhân tâm", "harry potter"],
  "recommended_source": "preference",
  "recommended_books": [ ... ]
}
```

- `recent_keywords` luôn có: khách hàng nhận 5 từ khóa gần nhất; khách vãng lai, quản trị viên nhận `[]` (khách vãng lai lấy lịch sử từ trình duyệt).
- `recommended_books`: 4 sách như *"Dành cho bạn"*; `recommended_source` có cùng ý nghĩa với `source` ở mục 9. Khách vãng lai gửi `category_ids` (thể loại quan tâm lưu trên trình duyệt) như `/api/recommendations/home`.

**`/api/search/suggestions` khi đang nhập** (`q` 1 ký tự trả ba mảng rỗng):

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
  "recommendations_source": "cb",
  "recommendations": [ ... ]
}
```

- **Có kết quả:** `results` có dữ liệu (phân trang theo mục 1.4), `fallback = null`, `recommendations` là mục *"Có thể bạn cũng thích"* kèm `recommendations_source` (`hybrid`, `cb` hoặc `popularity`). `did_you_mean` thường là `null`; là chuỗi khi không sách nào chứa nguyên cụm từ khóa trong tên sách/tác giả (kết quả chỉ khớp lỏng theo nội dung, thường do gõ sai, ví dụ "dac nhan tamm") và có từ khóa gần đúng.
- **Không có kết quả:** `results = []`, `recommendations = []`, `recommendations_source = null`, `did_you_mean` là chuỗi từ khóa gần đúng hoặc `null`, `fallback` có dạng:

```json
{ "source": "cb", "results": [ ... ] }
```

`fallback.source` là `cb` (sách nội dung gần, ngưỡng liên quan hạ thấp) hoặc `popularity` (sách bán chạy). Phần tử trong `results`, `recommendations`, `fallback.results` dùng định dạng sách chung (mục 3).

## 5. Giỏ hàng

Giỏ hàng của khách vãng lai lưu trên trình duyệt (BR03). Các API dưới đây dành cho khách hàng đã đăng nhập.

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/cart` | 👤 | Xem giỏ: danh sách sách, số lượng, thành tiền, tạm tính. Mỗi dòng có thêm `is_available` (sách còn hiển thị) và `stock` hiện tại | UC05 |
| POST | `/api/cart/items` | 👤 | Thêm sách (`book_id`, `quantity`). Đã có thì cộng dồn. Sách bị ẩn trả 400 `BOOK_UNAVAILABLE`; tổng số lượng vượt tồn kho trả 400 `OUT_OF_STOCK` kèm `available`, `in_cart` trong `details` (BR04), **không** tự cắt. Ghi `cart` khi sách **mới** vào giỏ (cộng dồn không ghi thêm). Trả về giỏ: 201 nếu sách mới vào giỏ, 200 nếu cộng dồn | UC05 |
| PATCH | `/api/cart/items/{book_id}` | 👤 | Đặt lại số lượng (`quantity` ≥ 1; muốn bỏ sách thì gọi DELETE). Vượt tồn kho trả 400 `OUT_OF_STOCK`; sách bị ẩn trả 400 `BOOK_UNAVAILABLE`; sách không có trong giỏ trả 404 `NOT_FOUND`. Trả về giỏ | UC05 |
| DELETE | `/api/cart/items/{book_id}` | 👤 | Xóa sách khỏi giỏ. Trả 204, kể cả khi sách không có trong giỏ | UC05 |
| POST | `/api/cart/merge` | 👤 | Gộp giỏ của khách vãng lai vào tài khoản sau khi đăng nhập (`items: [{book_id, quantity}]`, tối đa 100 phần tử; một phần tử sai định dạng thì trả 400 cho cả request). Bỏ qua sách bị ẩn hoặc không tồn tại. Số lượng = `max(giỏ server, giỏ khách)`, rồi cắt về tồn kho (sách hết hàng bị bỏ qua, dòng có sẵn trên server giữ nguyên). `book_id` lặp lại trong `items` thì lấy số lượng lớn nhất. Ghi `cart` cho sách mới được thêm vào giỏ server. Trả về giỏ sau khi gộp | UC05 |

**Dữ liệu giỏ hàng** (trả về từ `GET /api/cart` và các API sửa giỏ):

```json
{
  "items": [
    { "book": { ... }, "quantity": 2, "line_total": 172000, "is_available": true, "stock": 24 }
  ],
  "subtotal": 172000
}
```

- `book` dùng định dạng sách chung (mục 3). Dòng mới thêm đứng trước.
- Sách bị ẩn vẫn nằm trong giỏ với `is_available = false` để khách thấy và xóa; **không** tính vào `subtotal`.
- Giỏ không giữ hàng: `quantity` có thể lớn hơn `stock` nếu tồn kho giảm sau khi thêm; frontend cảnh báo, đặt hàng (mục 7) kiểm tra lại.

## 6. Yêu thích

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/wishlist` | 👤 | Danh sách sách yêu thích, mới thêm trước, có phân trang, phần tử dùng định dạng sách chung (mục 3). Sách bị ẩn không hiển thị (vẫn giữ trong danh sách, hiện lại khi sách được hiện) | UC12 |
| POST | `/api/wishlist` | 👤 | Thêm sách (`book_id`). Ghi `wishlist`, xóa bộ nhớ đệm gợi ý. Đã có trong danh sách thì bỏ qua và trả 200 (idempotent); thêm mới trả 201. Body trả về `{ "book": { ... } }`. Sách bị ẩn trả 400 `BOOK_UNAVAILABLE` | UC12 |
| DELETE | `/api/wishlist/{book_id}` | 👤 | Bỏ yêu thích. Trả 204, kể cả khi sách chưa có trong danh sách | UC12 |

`book_id` không tồn tại (giỏ hàng, yêu thích) trả 400 `VALIDATION_ERROR` ở trường `book_id`.

## 7. Đặt hàng và đơn hàng

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/checkout/summary` | 👤 | Trước khi đặt: giỏ hàng, `subtotal`, `shipping_fee`, `total_amount` và thông tin nhận hàng mặc định từ hồ sơ | UC13 |
| POST | `/api/orders` | 👤 | Đặt hàng từ giỏ hàng | UC13 |
| GET | `/api/orders` | 👤 | Lịch sử đơn hàng của mình, lọc theo `?status=` | UC14 |
| GET | `/api/orders/{code}` | 👤 | Chi tiết đơn | UC14 |
| POST | `/api/orders/{code}/cancel` | 👤 | Hủy đơn, **chỉ khi `pending`** (BR09), nếu không trả 400 `CANNOT_CANCEL`. Gọi `cancel_order` (mục 1.6) | UC14 |

Chi tiết đơn (khách hàng và quản trị viên) hiển thị theo quy tắc snapshot ở `02-database.md` mục 2: mỗi dòng sách trả `book_title`, `unit_price`, `quantity` từ snapshot, kèm `book_slug` và `cover_image` lấy từ sách hiện tại; `book_slug = null` nếu sách đã bị ẩn.

Đơn của khách hàng khác, hoặc mã đơn không tồn tại, trả 404 `NOT_FOUND` (không lộ mã đơn có tồn tại hay không).

**`GET /api/checkout/summary`:**

```json
{
  "items": [ { "book": { ... }, "quantity": 2, "line_total": 172000, "is_available": true, "stock": 24 } ],
  "subtotal": 172000,
  "shipping_fee": 30000,
  "total_amount": 202000,
  "recipient_name": "Nguyễn Văn A",
  "recipient_phone": "0912345678",
  "shipping_address": "12 Trần Phú, Hà Đông, Hà Nội"
}
```

- `items` cùng định dạng dòng giỏ (mục 5); `subtotal` chỉ tính sách còn hiển thị; `total_amount = subtotal + shipping_fee`.
- `recipient_*` lấy từ hồ sơ (`full_name`, `phone`, `address`); hồ sơ chưa có thì là chuỗi rỗng.
- Giỏ rỗng vẫn trả 200 với `items = []`; `CART_EMPTY` chỉ trả ở `POST /api/orders`.

**Chi tiết đơn** (`POST /api/orders` trả 201, `GET /api/orders/{code}` và `POST /api/orders/{code}/cancel` trả 200, cùng định dạng):

```json
{
  "code": "DH20270115000123",
  "status": "pending",
  "recipient_name": "Nguyễn Văn A",
  "recipient_phone": "0912345678",
  "shipping_address": "12 Trần Phú, Hà Đông, Hà Nội",
  "note": "",
  "payment_method": "COD",
  "subtotal": 172000,
  "shipping_fee": 30000,
  "total_amount": 202000,
  "created_at": "...",
  "completed_at": null,
  "cancelled_at": null,
  "items": [
    { "book_id": 1, "book_title": "Đắc Nhân Tâm", "unit_price": 86000, "quantity": 2,
      "line_total": 172000, "book_slug": "dac-nhan-tam", "cover_image": "/media/covers/dac-nhan-tam.jpg" }
  ]
}
```

**Lịch sử đơn** (`GET /api/orders`): phân trang, mới nhất trước. Mỗi phần tử gồm `code`, `status`, `created_at`, `total_amount`, `total_quantity` (tổng số cuốn) và `items` (định dạng như chi tiết đơn). `status` không thuộc 5 trạng thái trả 400 `VALIDATION_ERROR`.

**Hủy đơn của khách:** đơn không ở `pending` (kể cả đã `cancelled`) trả 400 `CANNOT_CANCEL`, `details = { "status": "<trạng thái hiện tại>" }`.

**`POST /api/orders`:**

```json
{
  "recipient_name": "Nguyễn Văn A",
  "recipient_phone": "0912345678",
  "shipping_address": "12 Trần Phú, Hà Đông, Hà Nội",
  "note": "Giao giờ hành chính"
}
```

`recipient_name`, `recipient_phone`, `shipping_address` **bắt buộc** (kiểm tra theo mục 1.7); `note` tùy chọn. Backend **không** tự lấy từ hồ sơ; frontend tự điền sẵn từ `/api/checkout/summary` để khách sửa.

Xử lý trong **một transaction**, khóa dòng sách (`select_for_update`) để tránh bán quá tồn kho:

0. Khóa dòng `users` của khách, rồi khóa các dòng sách trong giỏ theo `id` tăng dần. Thứ tự khóa chung của hệ thống: `users` → `orders` → `books`.
1. Kiểm tra giỏ không rỗng (`CART_EMPTY`); mọi sách còn hiển thị (`BOOK_UNAVAILABLE`, `details = {book_id}`) và đủ tồn kho (`OUT_OF_STOCK`, `details = {book_id, available}`). Sách bị ẩn được báo trước thiếu hàng; nhiều sách lỗi thì báo sách có `id` nhỏ nhất (frontend xem đủ qua `checkout/summary`). Có lỗi thì không tạo đơn.
2. **Snapshot** thông tin nhận hàng, `shipping_fee` (từ `settings.SHIPPING_FEE`), `book_title`, `unit_price` vào đơn (theo mục 2 của `02-database.md`).
3. Tính `subtotal`, `total_amount`; `payment_method = COD`; `status = pending`. Tạo dòng đơn rồi sinh `code` từ `id` (`02-database.md`, bảng `orders`).
4. Trừ tồn kho (BR07), xóa giỏ hàng.
5. Ghi `purchase` cho từng sách; xóa bộ nhớ đệm gợi ý của người dùng.

**Bấm "Đặt hàng" hai lần liên tiếp:** request sau chờ khóa dòng `users`; khi được chạy thì giỏ đã bị xóa nên nhận 400 `CART_EMPTY`. Chỉ có một đơn được tạo. Frontend tắt nút trong lúc gửi.

## 8. Đánh giá

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| POST | `/api/books/{slug}/reviews` | 👤 | Tạo đánh giá (`rating` 1–5, `comment`). Chỉ khi đã có đơn `completed` chứa sách này (`NOT_PURCHASED`) và chưa đánh giá (`ALREADY_REVIEWED`) (BR11). Ghi `rating`, cập nhật `avg_rating`, `rating_count`, xóa bộ nhớ đệm gợi ý | UC15 |
| PATCH | `/api/reviews/{id}` | 👤 | Sửa đánh giá của chính mình. Cập nhật dòng `rating` đã có trong `user_interactions`, cập nhật `avg_rating`, xóa bộ nhớ đệm gợi ý | UC15 |

- **Kết quả:** tạo trả 201, sửa trả 200. Body có cùng định dạng `my_review` ở mục 3: `{id, rating, comment, is_visible, created_at, updated_at}`.
- **Tạo đánh giá, thứ tự báo lỗi:**
  1. Sách bị ẩn hoặc không tồn tại → 404 `NOT_FOUND`.
  2. Dữ liệu sai → 400 `VALIDATION_ERROR`.
  3. Chưa có đơn `completed` của chính mình chứa sách → `NOT_PURCHASED`.
  4. Đã đánh giá sách này, kể cả khi đánh giá đang bị ẩn → `ALREADY_REVIEWED`.
- **Sửa đánh giá:**
  - Gửi `rating`, `comment` hoặc cả hai. Không gửi trường nào → 400 `VALIDATION_ERROR`.
  - Đánh giá của người khác, `id` không tồn tại, hoặc sách đã bị ẩn → 404 `NOT_FOUND`.
  - Không đổi được `is_visible`: đánh giá đang bị quản trị viên ẩn vẫn bị ẩn sau khi sửa (dòng `rating` vẫn được cập nhật).
  - Mỗi lần sửa thành công, dòng `rating` được cập nhật `value` và `created_at`.
- **`avg_rating`, `rating_count`:**
  - Luôn tính lại từ các đánh giá `is_visible = TRUE` (hàm `reviews/services.py::recalculate_book_rating`, dùng cả khi quản trị viên ẩn, hiện đánh giá ở mục 10.2).
  - `avg_rating` làm tròn nửa lên một chữ số thập phân (4.25 → 4.3).
  - Không làm đổi `books.updated_at`.
- **Đồng thời:**
  - Khóa dòng `users` rồi dòng `books`, khớp thứ tự chung `users` → `orders` → `books` (mục 7).
  - Hai người đánh giá cùng một sách cùng lúc thì lần lượt tính lại điểm, không mất đánh giá nào.
  - Một người gửi hai lần cùng lúc thì lần sau nhận `ALREADY_REVIEWED`.

## 9. Gợi ý

Mọi API gợi ý trả về `source` cho biết phương pháp **thực tế** đã dùng (`hybrid` / `cb` / `cf` / `preference` / `popularity`). Ví dụ: α = 1 (không dùng CF) thì `source = "cb"`; chỉ khi có kết hợp CF mới là `"hybrid"`. Nếu phải bổ sung từ bước dự phòng, `source` là phương pháp chính của danh sách (bước đầu tiên trả được kết quả). Thông tin này dùng để kiểm thử và demo.

| Phương thức | Đường dẫn | Quyền | Mô tả | UC |
|---|---|---|---|---|
| GET | `/api/recommendations/home?category_ids=` | 🌐 | *"Dành cho bạn"*, 12 sách. Khách hàng có ≥ 1 tương tác: Hybrid → CB → Preference → Popularity, loại sách đã tương tác, `source` là `hybrid`, `cb`, `cf`, `preference` hoặc `popularity` (`04-goi-y.md` mục 5). Khách hàng 0 tương tác: Preference theo thể loại quan tâm đã lưu, không có thì Popularity; **bỏ qua** `category_ids`. Khách vãng lai (và quản trị viên): Preference theo `category_ids` lấy từ trình duyệt (không lưu DB); không có thì Popularity (`04-goi-y.md` mục 6.3, 7) | UC06, UC16 |
| GET | `/api/recommendations/popular?type=` | 🌐 | `type=bestseller` hoặc `top_rated`, 12 sách, `source = "popularity"`. `top_rated` chỉ gồm sách có đánh giá, thiếu thì bổ sung sách bán chạy. Có token khách hàng thì loại sách đã mua | UC06 |
| GET | `/api/books/{slug}/similar` | 🌐 | *"Sách tương tự"* (CB), tối đa 8 sách. Loại sách đang xem, bị ẩn, hết hàng, sách khách hàng đã mua; tối đa 3 sách mỗi tác giả. Thiếu thì bổ sung sách bán chạy; chưa có mô hình TF-IDF hoặc CB không còn sách nào thì `source = "popularity"`. Sách bị ẩn hoặc không tồn tại: 404. Không ghi hành vi (`04-goi-y.md` mục 3.4) | UC06 |
| GET | `/api/books/{slug}/also-liked` | 🌐 | *"Người đọc sách này cũng thích"* (CF sách – sách theo Cosine `q_i`), tối đa 8 sách (`ALSO_LIKED_LIMIT`). Lọc giống `/similar`: loại sách đang xem, bị ẩn, hết hàng, sách khách hàng đã mua; tối đa 3 sách mỗi tác giả. Chưa có mô hình SVD, hoặc sách không có trong mô hình (dưới 5 người dùng lúc huấn luyện, hay thêm sau đó): dùng *"Sách tương tự"* (CB). Thiếu thì bổ sung từ CB, rồi sách bán chạy. `source` là `cf`, `cb` hoặc `popularity` (bước đầu tiên trả được sách). Sách bị ẩn hoặc không tồn tại: 404. Không ghi hành vi (`04-goi-y.md` mục 4.2, 4.3) | UC06 |
| GET | `/api/recommendations/cart?book_ids=` | 🌐 | *"Có thể bạn cần thêm"*, tối đa 6 sách (`CART_LIMIT`). Khách hàng: lấy từ giỏ trên server, bỏ qua `book_ids`. Khách vãng lai (và quản trị viên): truyền `book_ids` từ giỏ trên trình duyệt. Gộp sách tương tự (CB) theo điểm lớn nhất; khách hàng xếp lại theo Hybrid. Loại sách trong giỏ, bị ẩn, hết hàng, đã mua; tối đa 3 sách mỗi tác giả; thiếu thì bổ sung Popularity. `source` là `hybrid`, `cb` hoặc `popularity` (giỏ rỗng, chưa có mô hình TF-IDF) (`04-goi-y.md` mục 7) | UC06, UC16 |

**Tham số:**

- `category_ids`: danh sách id thể loại dạng `1,4,7` (số nguyên dương, loại trùng, tối đa 100 id); thiếu hoặc rỗng là chưa chọn thể loại. Sai định dạng trả 400 `VALIDATION_ERROR` (`details.category_ids`). Id đúng định dạng nhưng không tồn tại (thể loại đã bị xóa) bị **bỏ qua**; không còn id nào thì dùng Popularity.
- `book_ids`: danh sách id sách dạng `5,9,14`, cùng quy tắc với `category_ids`; thiếu hoặc rỗng là giỏ rỗng. Sai định dạng trả 400 `VALIDATION_ERROR` (`details.book_ids`). Id không tồn tại bị bỏ qua.
- `type` thiếu hoặc khác `bestseller`/`top_rated` trả 400 `VALIDATION_ERROR` (`details.type`).

Các API gợi ý không ghi hành vi.

**Dữ liệu trả về:**

```json
{ "source": "hybrid", "results": [ ... ] }
```

## 10. Quản trị (🛠)

### 10.1. Danh mục và sách

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET, POST | `/api/admin/books` | Danh sách (gồm cả sách bị ẩn, lọc `?is_active=`, `?search=`, `?low_stock=true`) và thêm sách | UC18 |
| GET, PATCH | `/api/admin/books/{id}` | Xem, sửa sách; ẩn hoặc hiện bằng `is_active`. Thêm sách, thay đổi nội dung (tên, mô tả, tác giả, thể loại, nhà xuất bản) hoặc ẩn/hiện thì gọi `recommendations/services.py::on_book_content_changed(book_id)` để kích hoạt tính lại TF-IDF | UC18 |
| POST | `/api/admin/books/{id}/cover` | Tải ảnh bìa (`multipart/form-data`, JPG/PNG/WebP, tối đa 2 MB) | UC18 |
| GET, POST | `/api/admin/categories` | Danh sách, thêm thể loại | UC19 |
| PATCH, DELETE | `/api/admin/categories/{id}` | Sửa, xóa (chỉ xóa khi không còn sách, trả 400 `IN_USE` nếu còn) | UC19 |
| GET, POST | `/api/admin/authors` | Như trên, cho tác giả | UC20 |
| PATCH, DELETE | `/api/admin/authors/{id}` | | UC20 |
| GET, POST | `/api/admin/publishers` | Như trên, cho nhà xuất bản | UC21 |
| PATCH, DELETE | `/api/admin/publishers/{id}` | | UC21 |

Không có API xóa sách (BR12): `DELETE`, `PUT` trả 405.

Mọi API quản trị: chưa đăng nhập trả 401 `NOT_AUTHENTICATED`; khách hàng gọi trả 403 `PERMISSION_DENIED` (permission `accounts/permissions.py::IsAdmin`).

**Danh sách sách quản trị** (`GET /api/admin/books`): phân trang, mới thêm trước. Phần tử gồm các trường của định dạng sách chung (mục 3), thêm `publisher`, `categories`, `is_active`, `created_at`, `updated_at`.
- `?is_active=true|false`, `?low_stock=true|false`: giá trị khác trả 400 `VALIDATION_ERROR`.
- `?low_stock=true`: `stock ≤ settings.LOW_STOCK_THRESHOLD` (= 5).
- `?search=`: không phân biệt dấu, hoa thường, trên tên sách và tên tác giả (`unaccent`).

**Chi tiết sách quản trị** (`GET`, kết quả của `POST`, `PATCH`, tải ảnh bìa): các trường của danh sách, thêm `description`, `publish_year`, `pages`.

**Thêm sách** (`POST`, trả 201) và **sửa sách** (`PATCH`, gửi một phần), dữ liệu JSON:

| Trường | Quy tắc |
|---|---|
| `title` | Bắt buộc, bỏ khoảng trắng thừa, tối đa 255 ký tự |
| `description` | Bắt buộc, không rỗng |
| `price` | Số nguyên ≥ 0 |
| `stock` | Số nguyên ≥ 0. Ghi **giá trị tuyệt đối**; không gửi thì giữ nguyên tồn kho hiện tại |
| `publisher_id` | Bắt buộc, phải tồn tại |
| `author_ids` | Bắt buộc, ít nhất 1 id, phải tồn tại. **Thứ tự gửi lên là thứ tự hiển thị tác giả** |
| `category_ids` | Bắt buộc, ít nhất 1 id, phải tồn tại |
| `publish_year`, `pages` | Tùy chọn, `null` được; số nguyên ≥ 1 (`publish_year` ≤ 9999) |
| `is_active` | Tùy chọn, mặc định `true`; `false` = ẩn sách |

- `slug` do server tạo **một lần** khi thêm sách, từ tên sách (chữ "đ" thành "d"; trùng thì thêm `-2`, `-3`...). Đổi tên sách **giữ nguyên** slug để liên kết cũ vẫn dùng được.
- `slug`, `cover_image`, `sold_count`, `avg_rating`, `rating_count` gửi lên bị bỏ qua.
- `PATCH` body rỗng trả 400 `VALIDATION_ERROR`.
- Id tác giả, thể loại không tồn tại thì `details` liệt kê các id sai, ví dụ `"Tác giả không tồn tại: 7, 9."`.

**Nội dung sách** (dùng cho TF-IDF, `04-goi-y.md` mục 3.1) gồm tên sách, mô tả, tác giả (cả thứ tự), thể loại, nhà xuất bản, và trạng thái ẩn/hiện.
- Thêm sách, hoặc một trong các trường này **thực sự đổi giá trị**, thì sau khi commit gọi `on_book_content_changed(book_id)` và cập nhật `books.updated_at`.
- Đổi giá, tồn kho, năm xuất bản, số trang, ảnh bìa thì không gọi, và không đổi `updated_at`.
- Đổi **tên** thể loại, tác giả, nhà xuất bản cũng gọi `on_book_content_changed` cho từng sách **đang hiển thị** liên kết với mục đó.

**Tải ảnh bìa** (`POST /api/admin/books/{id}/cover`, `multipart/form-data`, trường `file`):
- Định dạng được kiểm tra theo **nội dung thật** của file (đọc bằng Pillow), không dựa vào đuôi tên file hay `Content-Type`. Chỉ nhận JPEG, PNG, WebP; tối đa 2 MB; tối đa 25 triệu điểm ảnh. Sai thì trả 400 `INVALID_FILE`, `details = { "file": ["<lý do>"] }`. Thiếu `file` trả 400 `VALIDATION_ERROR`; gửi JSON trả 415.
- File lưu với tên không trùng: `covers/{book_id}-{chuỗi ngẫu nhiên}.{jpg|png|webp}`, đuôi theo định dạng thật.
- Sau khi lưu thành công, ảnh cũ bị xóa, trừ khi còn sách khác dùng chung ảnh đó.
- Trả 200 kèm chi tiết sách quản trị.

**Thể loại, tác giả, nhà xuất bản:**
- `GET`: phân trang, sắp xếp theo tên đã bỏ dấu, `?search=` không phân biệt dấu. Mỗi phần tử có `book_count` (số sách liên kết, **kể cả sách bị ẩn**).
  - Thể loại: `{id, name, slug, description, book_count}`.
  - Tác giả: `{id, name, bio, book_count}`.
  - Nhà xuất bản: `{id, name, book_count}`.
- `POST` (201), `PATCH` (200) nhận `name` (thể loại tối đa 100 ký tự, tác giả và NXB tối đa 150 ký tự) cùng `description` (thể loại) hoặc `bio` (tác giả).
  - Tên thể loại, nhà xuất bản không được trùng (không phân biệt hoa thường), nếu trùng trả 400 `VALIDATION_ERROR` ở trường `name`. Tên tác giả được trùng.
  - `slug` thể loại tạo một lần khi thêm, đổi tên vẫn giữ nguyên.
- `DELETE` trả 204. Còn sách liên kết (kể cả sách bị ẩn) thì trả 400 `IN_USE`, `details = { "book_count": n }`. Xóa thể loại thì các dòng thể loại quan tâm của khách hàng chứa nó cũng bị xóa.

**Lưu ảnh bìa:** lưu trong thư mục `media/covers/` của backend, gắn **Docker volume** để không mất khi khởi động lại container. Ảnh được phục vụ qua đường dẫn `/media/...`.

### 10.2. Đơn hàng, người dùng, đánh giá

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/orders` | Danh sách đơn, lọc `?status=`, `?search=` (mã đơn, tên, số điện thoại), `?from=&to=` | UC22 |
| GET | `/api/admin/orders/{code}` | Chi tiết đơn | UC22 |
| PATCH | `/api/admin/orders/{code}/status` | Cập nhật trạng thái (`status`) theo chuyển đổi hợp lệ bên dưới | UC22 |
| GET | `/api/admin/users` | Danh sách người dùng, lọc `?role=`, `?is_active=`, `?search=` | UC23 |
| PATCH | `/api/admin/users/{id}` | Khóa hoặc mở khóa (`is_active`). Khóa thì blacklist toàn bộ refresh token của người đó (mục 1.2). Không tự khóa chính mình (`CANNOT_LOCK_SELF`) | UC23 |
| GET | `/api/admin/reviews` | Danh sách đánh giá, lọc `?is_visible=`, `?book=` | UC24 |
| PATCH | `/api/admin/reviews/{id}` | Ẩn hoặc hiện (`is_visible`), cập nhật lại `avg_rating`, `rating_count` | UC24 |

**Chuyển đổi trạng thái đơn hợp lệ:**

| Từ | Quản trị viên chuyển sang được | Khách hàng | Tác động |
|---|---|---|---|
| `pending` | `confirmed`, `cancelled` | `cancelled` | Hủy: gọi `cancel_order` (mục 1.6) |
| `confirmed` | `shipping`, `cancelled` | (không được hủy) | Hủy: gọi `cancel_order` (mục 1.6) |
| `shipping` | `completed` | | Ghi `completed_at`, cộng `sold_count` |
| `completed`, `cancelled` | (không đổi được) | | |

Chuyển đổi không hợp lệ trả 400 với `code = INVALID_STATUS_TRANSITION`, `details = { "from": "<trạng thái hiện tại>", "to": "<trạng thái gửi lên>" }`. `status` ngoài 5 giá trị trả `VALIDATION_ERROR`.

**Đơn hàng:**
- `GET /api/admin/orders`: phân trang, mới nhất trước.
  - `?status=`: một trong 5 trạng thái.
  - `?search=`: mã đơn (một phần, không phân biệt hoa thường), tên người nhận (không dấu), số điện thoại người nhận.
  - `?from=&to=`: ngày đặt `YYYY-MM-DD` theo giờ Việt Nam, tính cả hai đầu; gửi một hoặc cả hai; `from > to` → 400.
  - Mỗi đơn có định dạng của lịch sử đơn (mục 7), thêm `recipient_name`, `recipient_phone`, `user: { id, email, full_name }`.
- `GET /api/admin/orders/{code}` và kết quả của `PATCH .../status`: định dạng chi tiết đơn (mục 7, đúng snapshot), thêm `user`. Mã lạ → 404.
- **Thứ tự khóa** (`users` → `orders` → `books`):
  - Hủy gọi `cancel_order` với `{pending, confirmed}`. Đơn vừa đổi trạng thái trong lúc chờ khóa thì trả `INVALID_STATUS_TRANSITION`.
  - Chuyển khác khóa chủ đơn rồi khóa dòng đơn, kiểm tra trạng thái trên dòng đã khóa.
  - `completed`: ghi `completed_at`, khóa sách theo `id` tăng dần và cộng `sold_count` (kể cả sách đang ẩn). Không chạm `books.updated_at`, không đổi tồn kho.

**Người dùng:**
- `GET /api/admin/users`: phân trang, mới nhất trước (`date_joined`).
  - `?role=customer|admin`, `?is_active=true|false`.
  - `?search=`: email, họ tên (không dấu), số điện thoại.
  - Mỗi dòng: `id, email, full_name, phone, role, is_active, date_joined`.
- `PATCH /api/admin/users/{id}` `{ "is_active": bool }`: trả dòng người dùng như trên.
  - Tự khóa chính mình → 400 `CANNOT_LOCK_SELF`; mở khóa chính mình không có gì thay đổi (200).
  - Quản trị viên khóa được quản trị viên khác.
  - Khóa: blacklist mọi refresh token trong cùng transaction. Access token còn hạn bị chặn ngay (403 `ACCOUNT_LOCKED`); `/api/auth/refresh` với token đã bị blacklist của tài khoản bị khóa cũng trả 403 `ACCOUNT_LOCKED` (mục 1.2).
  - Mở khóa không khôi phục token cũ: người dùng phải đăng nhập lại.
  - Không tồn tại → 404.

**Đánh giá:**
- `GET /api/admin/reviews`: phân trang, mới nhất trước, gồm cả đánh giá của sách bị ẩn.
  - `?is_visible=true|false`, `?book=<id sách>`.
  - Mỗi dòng: `id, rating, comment, is_visible, created_at, updated_at, user { id, email, full_name }, book { id, title, slug }`.
- `PATCH /api/admin/reviews/{id}` `{ "is_visible": bool }`: trả dòng đánh giá như trên.
  - Một transaction: **khóa dòng `books` trước** (cùng thứ tự với khách sửa đánh giá ở mục 8, tránh deadlock), đổi `is_visible`, tính lại `avg_rating`, `rating_count`.
  - Không đổi dòng `rating` trong `user_interactions`, không xóa bộ nhớ đệm gợi ý.
  - Áp dụng cả với sách bị ẩn. Không tồn tại → 404.

### 10.3. Mô hình gợi ý

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/recommender/status` | Trạng thái hiện tại: mô hình đang dùng, lần huấn luyện gần nhất của TF-IDF và SVD, số người dùng/sách/tương tác, có lần nào đang chạy không | UC25 |
| GET | `/api/admin/recommender/runs` | Lịch sử huấn luyện (`model_training_runs`), lọc `?model_type=` | UC25 |
| POST | `/api/admin/recommender/train` | **"Huấn luyện lại ngay"** (`model_type`: `all` / `tfidf` / `svd`). Trả 202 kèm `run_ids: [..]` (mỗi loại mô hình một dòng `model_training_runs`; `all` tạo hai dòng). Trả 409 `TRAINING_RUNNING` nếu đang có lần chạy cùng loại | UC25 |

Không giới hạn tần suất bấm nút: khóa chạy trùng (409) đã chặn huấn luyện trùng.

**Một lần huấn luyện** (dòng `model_training_runs`, dùng trong `status` và `runs`):

```json
{
  "id": 12, "model_type": "svd", "status": "success", "trigger": "manual",
  "triggered_by": {"id": 1, "email": "admin@bookstore.local", "full_name": "Quản trị viên"},
  "num_users": 300, "num_books": 161, "num_interactions": 10136,
  "metrics": {"density": 0.2099, "rmse_train": 1.1448, "fit_seconds": 0.05, "build_seconds": 0.34},
  "artifact_path": "svd/20261214T112529254301.joblib", "error_message": "",
  "started_at": "...", "finished_at": "...", "duration_seconds": 0.36
}
```

`triggered_by` là `null` khi chạy định kỳ hoặc do sách thay đổi; `duration_seconds` là `null` khi đang chạy.

**`GET /api/admin/recommender/status`:**

```json
{
  "models": {
    "tfidf": {"current": {...}, "latest": {...}, "is_running": false},
    "svd": {"current": null, "latest": {...}, "is_running": true}
  },
  "data": {"num_customers": 301, "num_active_books": 161, "num_interactions": 52000},
  "is_running": true
}
```

- `current`: mô hình đang dùng (lần thành công mới nhất còn file); `null` thì gợi ý dùng phương án dự phòng.
- `latest`: lần chạy mới nhất của loại đó (bất kỳ trạng thái).
- `data`: số liệu hiện tại trong DB (khách hàng, sách đang bán, dòng `user_interactions`), không phải số liệu của mô hình.

**`GET /api/admin/recommender/runs`:** phân trang chuẩn (mục 1.4), mới nhất trước; `model_type` sai trả 400 `VALIDATION_ERROR`.

**`POST /api/admin/recommender/train`:** body `{"model_type": "all"}`. 409 `TRAINING_RUNNING` kèm `details.model_types` (các loại đang chạy), ví dụ `"message": "Đang có lần huấn luyện SVD chạy, vui lòng đợi hoàn tất."`. Không gửi được tác vụ Celery thì 503 `INTERNAL_ERROR`, các dòng vừa tạo chuyển `failed`.

Trang quản trị gọi lại `/api/admin/recommender/status` mỗi 3 giây khi đang có lần huấn luyện chạy, để cập nhật trạng thái.

Lần huấn luyện ở trạng thái `running` quá 30 phút (`settings.RECOMMENDER`) được coi là bị treo: đánh dấu `failed` (ghi `error_message`) và không còn chặn lần huấn luyện mới.

### 10.4. Thống kê

| Phương thức | Đường dẫn | Mô tả | UC |
|---|---|---|---|
| GET | `/api/admin/stats/overview` | Tổng doanh thu, số đơn, số khách hàng, số sách; so sánh với kỳ trước | UC26 |
| GET | `/api/admin/stats/revenue?from=&to=&group_by=` | Doanh thu theo `day` / `month` (chỉ tính đơn `completed`) | UC26 |
| GET | `/api/admin/stats/top-books?from=&to=&limit=` | Sách bán chạy trong khoảng thời gian | UC26 |
| GET | `/api/admin/stats/orders-by-status` | Số đơn theo từng trạng thái | UC26 |

**Quy tắc thống kê:**
- **Doanh thu** = tổng `subtotal` (không gồm phí vận chuyển) của các đơn `completed`, tính theo `completed_at`.
- **Sách bán chạy** (`top-books`): tổng `quantity` trong các đơn `completed`, tính theo `completed_at`.
- Không truyền `from`, `to` thì mặc định **30 ngày gần nhất** (theo múi giờ `Asia/Ho_Chi_Minh`).
- **Kỳ trước** (trong `overview`) = khoảng thời gian cùng độ dài, nằm ngay trước khoảng đang xem.
- Dữ liệu mô phỏng **được tính** vào thống kê.

**Tham số `from`, `to`:**
- Ngày `YYYY-MM-DD` theo giờ Việt Nam, tính cả hai đầu.
- Gửi cả hai hoặc không gửi. Không gửi thì `to` = hôm nay, `from` = hôm nay − 29 ngày.
- Thiếu một trong hai, sai định dạng, `from > to` → 400 `VALIDATION_ERROR`.

**`overview`:** kỳ trước = cùng số ngày, kết thúc ngay trước `from`. Trả về:
```json
{
  "period": { "from": "2026-12-01", "to": "2026-12-10" },
  "previous_period": { "from": "2026-11-21", "to": "2026-11-30" },
  "revenue": { "value": 150000, "previous": 100000, "change_percent": 50.0 },
  "orders": { "value": 12, "previous": 0, "change_percent": null },
  "new_customers": { "value": 3, "previous": 4, "change_percent": -25.0 },
  "books": 120
}
```
- `orders`: đơn **tạo** trong kỳ, mọi trạng thái. `new_customers`: tài khoản `customer` theo `date_joined`. `books`: số sách đang hiển thị hiện tại, không so sánh kỳ trước.
- `change_percent = (value − previous) / previous × 100`, làm tròn 1 chữ số thập phân. **Kỳ trước bằng 0 thì `change_percent = null`** (không chia cho 0); frontend hiển thị "—".

**`revenue`:** `group_by=day|month` (mặc định `day`). Trả về danh sách theo thời gian tăng dần, **điền 0** cho ngày hoặc tháng không có đơn:
```json
[{ "period": "2026-12-01", "revenue": 150000, "orders": 2 }]
```
- `period` dạng `YYYY-MM-DD` (theo ngày) hoặc `YYYY-MM` (theo tháng); `orders` là số đơn hoàn thành.
- Theo ngày tối đa 366 ngày, quá thì trả 400 (chọn theo tháng).

**`top-books`:** `limit` mặc định 10, từ 1 đến 50. Sắp theo tổng `quantity` giảm dần, bằng nhau thì theo `id` sách. Gồm cả sách đã ẩn (`is_active` cho biết):
```json
[{ "book": { "id": 1, "title": "...", "slug": "...", "cover_image": null, "is_active": true }, "quantity": 5, "revenue": 210000 }]
```
- `revenue` của sách = Σ `unit_price × quantity` (snapshot) trong các đơn được tính.

**`orders-by-status`:** toàn thời gian, luôn đủ 5 trạng thái theo thứ tự vòng đời:
```json
[{ "status": "pending", "count": 2 }, { "status": "confirmed", "count": 0 }, ...]
```
