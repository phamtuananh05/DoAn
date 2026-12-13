# Kế hoạch B11: Giao diện khách hàng

## Context

B10 đã xong nền frontend: router (`src/router.tsx`), `AuthProvider` (`status` loading/authenticated/guest), interceptor, `guestStorage` (giỏ, thể loại quan tâm, lịch sử tìm kiếm), luồng sau đăng nhập `runAfterLogin`, trang đăng nhập tối giản, `RequireAuth`/`RequireAdmin`. Backend B03–B09 đã có đủ API khách hàng (`03-api.md` mục 2, 3, 5–8). B11 làm toàn bộ giao diện khách hàng (UC01–UC15 trừ phần gợi ý/tìm kiếm 4 trạng thái của B20). B11 rất lớn nên chia 4 phần, mỗi phần một commit và một nhật ký.

**Đã thống nhất với người dùng:**
- **Trang giỏ hàng công khai** (BR03, UC05): khách vãng lai đọc `localStorage`, khách hàng dùng `/api/cart`. Chỉ thanh toán, đơn hàng, yêu thích, tài khoản đặt dưới `RequireAuth`. Đây là sửa mâu thuẫn ở `05-ke-hoach.md` dòng 170 → cập nhật dòng này.
- **Hộp chọn thể loại quan tâm chỉ cho khách vãng lai** (`answered = false`); khách hàng đổi thể loại ở trang tài khoản (UC11).
- **Bảng màu "lục đậm + nền giấy"**, dùng chung cho B11 và B12.

**Quy ước mới người dùng yêu cầu (ghi vào `CLAUDE.md` trong commit `Lưu kế hoạch B11`):**
- Mục *Quy ước code → Chung*: "Claude luôn trả lời và đặt câu hỏi cho người dùng bằng tiếng Việt." (Kèm một memory dạng feedback.)
- Mục *Frontend*: "Màu sắc, phông chữ, bo góc khai báo tập trung trong `src/index.css` (khối `@theme` của Tailwind v4) bằng tên theo vai trò (`primary`, `primary-hover`, `surface`, `text`, `text-muted`, `price`, `rating`, `border`, `danger`, `success`...). Component chỉ dùng các tên này (`bg-primary`, `text-price`...), không dùng trực tiếp tên bảng màu như `emerald-700`. Đổi giao diện chỉ cần sửa một chỗ."

**Thứ tự ngay khi được duyệt:** (1) chép kế hoạch này ra `docs/ke-hoach-B11.md`, ghi chia B11a–B11d và sửa dòng giỏ hàng trong `05-ke-hoach.md`, thêm hai quy ước trên vào `CLAUDE.md`, commit `Lưu kế hoạch B11`; (2) làm B11a, test/lint/typecheck/build, nhật ký `docs/nhat-ky/B11a.md`, commit; **dừng lại báo cáo** trước mỗi phần tiếp theo. B11 chỉ đánh dấu `[x]` sau B11d. `docs/ke-hoach-B11.md` **giữ lại đến hết B12** (B12 dùng mục 1 định hướng giao diện), xóa ở B12.

---

## 1. Định hướng giao diện chung (B11 và B12)

Phong cách nhà sách: sạch, nhiều khoảng trắng, chữ dễ đọc, ảnh bìa là điểm nhấn, không trang trí thừa.

**Token giao diện** (khai báo **duy nhất** trong `src/index.css`, khối `@theme` của Tailwind v4; component chỉ dùng tên vai trò như `bg-primary`, `text-price`, `border-border`, `rounded-card`, **không** dùng tên bảng màu như `emerald-700`, `stone-200`; mã hex chỉ xuất hiện trong `@theme`):

| Token (`--color-*`) | Giá trị | Dùng cho |
|---|---|---|
| `background` | `#fafaf9` | Nền trang |
| `surface` / `surface-muted` | `#ffffff` / `#f5f5f4` | Thẻ, hộp, form / hover, khung đang tải |
| `text` / `text-muted` | `#1c1917` / `#57534e` | Chữ chính / phụ |
| `border` / `border-strong` | `#e7e5e4` / `#d6d3d1` | Viền thẻ, đường kẻ / viền ô nhập, nút phụ |
| `overlay` | `rgb(28 25 23 / 0.5)` | Nền mờ sau hộp thoại |
| `primary` / `primary-hover` / `primary-soft` | `#047857` / `#065f46` / `#ecfdf5` | Nút chính, liên kết, trạng thái chọn / hover / nền nhạt |
| `on-primary` | `#ffffff` | Chữ trên nền `primary`, `danger` |
| `price` | `#dc2626` | Giá tiền |
| `rating` | `#fbbf24` | Sao đánh giá |
| `danger` (+ `danger-hover`) / `warning` / `success` / `info`, kèm `-soft` cho nền | `#b91c1c` / `#b45309` / `#047857` / `#0369a1` | Thông báo, nhãn trạng thái đơn (màu đậm để chữ trên nền `-soft` đủ tương phản) |
| `sidebar` / `sidebar-active` / `on-sidebar` / `on-sidebar-muted` | `#1c1917` / `#44403c` / `#fafaf9` / `#a8a29e` | Thanh bên khu quản trị (B12) |

Bảng màu mặc định của Tailwind bị tắt (`--color-*: initial` trong `@theme`), nên viết nhầm `emerald-700` cũng không có tác dụng. Thêm token mới thì sửa `src/index.css` và bảng này.

Ngoài màu: `--font-sans` (phông chữ), `--radius-card` (12px, thẻ và hộp), `--radius-control` (8px, nút và ô nhập). Test nhỏ hoặc bước kiểm tra `grep` trong mục 5 bảo đảm `src/` (trừ `index.css`) không còn tên bảng màu Tailwind (`(emerald|stone|slate|red|amber|sky)-[0-9]`).

**Kiểu chữ:** `Be Vietnam Pro` (thiết kế cho tiếng Việt), tự host bằng gói `@fontsource/be-vietnam-pro` (400, 500, 600, 700), **nạp cả subset `vietnamese`** (`@fontsource` tách subset theo `unicode-range`; thiếu subset này thì chữ có dấu rơi về phông dự phòng, nhìn lệch). Dự phòng `Inter`, `system-ui`, `sans-serif`. Kiểm tra trên trình duyệt chuỗi "Đắc Nhân Tâm – Nguyễn Nhật Ánh – Ưu đãi ỡ ặ ữ": mọi ký tự cùng một phông (DevTools → Computed → Rendered Fonts chỉ có Be Vietnam Pro), dấu không bị cắt ở dòng trên (`leading` ≥ 1.5 cho nội dung). Cỡ: nội dung 16px (`text-base`, ô nhập luôn ≥ 16px để iOS không phóng to), phụ 14px, tiêu đề trang 24px/600 (`text-2xl` trên máy tính, `text-xl` trên điện thoại), tên sách trong thẻ 15px/500 tối đa 2 dòng (`line-clamp-2`), giá 16px/700.

**Khoảng cách và khung:** khung `max-w-6xl px-4`; khoảng cách theo bậc 4/8/12/16/24/32px; thẻ và hộp `rounded-card border border-border bg-surface`, bóng nhẹ chỉ khi hover; nút và ô nhập `rounded-control`. Lưới sách: 2 cột (điện thoại) → 3 (sm) → 4 (md) → 5 (lg).

**Thành phần dùng chung** (`src/components/ui/`, mỗi thành phần một file):
- `Button`: biến thể `primary` (`bg-primary hover:bg-primary-hover text-on-primary`), `secondary` (viền), `ghost`, `danger`; cỡ `sm`/`md`; prop `loading` (vòng quay + chữ "Đang …", tự `disabled`); chiều cao tối thiểu 40px (chạm được trên điện thoại).
- `TextField`, `TextArea`, `Select`, `Checkbox`: luôn có `label`; lỗi hiển thị dưới ô bằng chữ đỏ 14px, ô viền đỏ, `aria-invalid` + `aria-describedby`; gợi ý (hint) chữ xám.
- `Alert` (`error`/`warning`/`success`/`info`, `role="alert"` cho lỗi, `role="status"` cho thông tin): dùng cho lỗi cả form, lỗi nghiệp vụ.
- `Toast` (provider + `useToast`): thông báo ngắn góc dưới ("Đã thêm vào giỏ hàng"), tự ẩn 3 giây.
- **Đang tải:** `Spinner`, `LoadingScreen` (đã có, đổi màu theo bảng mới), `Skeleton` và `BookCardSkeleton` (khung xám nhấp nháy đúng hình thẻ sách) cho danh sách; nút đang gửi dùng `loading`.
- **Rỗng:** `EmptyState` (biểu tượng, tiêu đề, một câu giải thích, một nút hành động, ví dụ "Giỏ hàng trống" → "Xem sách").
- **Lỗi:** `ErrorState` (thông báo + nút "Thử lại" gọi lại API); 404 dùng `NotFoundPage`.
- `Modal` (`role="dialog"`, `aria-modal`, Esc để đóng, khóa cuộn nền), `ConfirmDialog` (hủy đơn).
- `Pagination` (Trước / số trang / Sau; điện thoại chỉ Trước – "Trang 2/7" – Sau).
- Hiển thị sách: `BookCover` (ảnh `cover_image`, `null` thì khung `bg-primary-soft` có tên sách; tỉ lệ 2:3, `loading="lazy"`), `Price` (`86.000đ`), `RatingStars` (sao + `(35)`), `BookCard` (ảnh, tên, tác giả, sao, giá, nhãn "Hết hàng"; cả thẻ là liên kết tới chi tiết), `BookGrid` (lưới + trạng thái tải/rỗng/lỗi), `QuantityStepper` (− số +, chặn theo tồn kho), `OrderStatusBadge` (nhãn tiếng Việt, màu theo trạng thái).
- Biểu tượng: SVG nội tuyến trong `src/components/icons.tsx` (giỏ, tim, tìm kiếm, người dùng, menu, sao), không thêm thư viện.

**Nguyên tắc nội dung:**
- Mọi chữ tiếng Việt. Lỗi API hiển thị `message` từ server; lỗi mạng: "Không kết nối được máy chủ. Vui lòng thử lại."
- Nội dung người dùng nhập (bình luận, ghi chú, họ tên, địa chỉ, mô tả sách) hiển thị bằng `{text}` với `whitespace-pre-line`, **không** dùng `dangerouslySetInnerHTML` (thêm luật kiểm tra bằng `grep` trong phần kiểm tra).
- Tiền: `formatPrice` → `86.000đ`; ngày giờ: `formatDateTime` → `15/01/2027 14:30` theo `Asia/Ho_Chi_Minh` (`src/lib/format.ts`).

---

## 2. Hạ tầng dùng chung

- `src/lib/format.ts`: `formatPrice`, `formatDateTime`, `ORDER_STATUS_LABELS`.
- `src/lib/apiMessages.ts`: `errorMessage(err)` (gộp logic đang có trong `LoginPage.loginErrorMessage`, gồm 429 + `retry_after`), `fieldErrors(err)` (lấy `details` của `VALIDATION_ERROR` thành `{trường: thông báo}`).
- `src/hooks/useAsync.ts`: `useAsync(fn, deps, { enabled })` → `{ data, error, loading, reload }`, bỏ kết quả về muộn (cờ `ignore`). Trang cá nhân hóa truyền `enabled: status !== 'loading'`.
- `src/cart/CartProvider.tsx` + `useCart` (B11b): `count` cho huy hiệu ở header, `addToCart(book, qty)` gộp hai nhánh: khách vãng lai → `addGuestCartItem(book.id, qty, book.stock)` (xử lý `OUT_OF_STOCK`, `CART_FULL`, `STORAGE_ERROR`); khách hàng → `POST /api/cart/items`; `refreshCount()`. Tải lại `count` khi `status`/`user` đổi. Đặt trong `App.tsx` bên trong `AuthProvider`.
- **Tài khoản quản trị trong khu khách hàng:** API 👤 trả 403 → ẩn nút giỏ/yêu thích/đặt hàng, hiện dòng "Tài khoản quản trị không dùng chức năng mua hàng".
- **Lớp API mới** (`src/api/`): `auth.ts` thêm `register`, `updateMe`, `changePassword` (lưu `access` mới bằng `setAccessToken`); `catalog.ts` thêm `getBooks(params)`, `getBook(slug)`, `getBookReviews(slug, page)`, `getAuthors(search)`, `getPublishers`; `cart.ts` thêm `getCart`, `addCartItem`, `updateCartItem`, `removeCartItem`; `wishlist.ts`; `orders.ts` (`getCheckoutSummary`, `placeOrder`, `getOrders`, `getOrder`, `cancelOrder`); `reviews.ts` (`createReview`, `updateReview`). Kiểu mới trong `src/types/` (`Review`, `BookListParams`, `RegisterPayload`, `WishlistAddResponse`…).
- `AuthContext` thêm `updateUser(user)` (trang tài khoản sửa hồ sơ → tên ở header đổi ngay).

---

## 3. Danh sách trang và trạng thái

| Đường dẫn | Trang | Quyền | Đang tải | Rỗng | Lỗi |
|---|---|---|---|---|---|
| `/` | Trang chủ: khối "Sách mới" (`ordering=-created_at`, 10 cuốn), lối tắt thể loại, nút "Xem tất cả" | Công khai, chờ `status ≠ loading` | `BookCardSkeleton` | "Chưa có sách" | `ErrorState` |
| `/books` | Danh sách + bộ lọc (thể loại, tác giả, NXB, khoảng giá, còn hàng, sắp xếp, `q`), phân trang; mọi bộ lọc nằm trên URL | Công khai | Skeleton lưới | "Không tìm thấy sách phù hợp" + nút "Xóa bộ lọc" | `ErrorState`; tham số sai (400) → xóa bộ lọc sai |
| `/books/:slug` | Chi tiết: ảnh, thông tin, giá, tồn kho, chọn số lượng, thêm giỏ, yêu thích, mô tả, đánh giá (phân trang), đánh giá của tôi / form đánh giá | Công khai, chờ `status ≠ loading` | Skeleton chi tiết | Không có đánh giá: "Chưa có đánh giá nào" | 404 → `NotFoundPage`; khác → `ErrorState` |
| `/cart` | Giỏ hàng (khách vãng lai hoặc khách hàng), sửa số lượng, xóa, cảnh báo sách ngừng bán / vượt tồn kho, tạm tính, nút "Đặt hàng" | Công khai | Skeleton dòng | "Giỏ hàng trống" + "Xem sách" | `ErrorState` |
| `/checkout` | Thông tin nhận hàng (điền sẵn), ghi chú, danh sách sách, phí ship, tổng, COD, nút "Đặt hàng" | `RequireAuth` | `LoadingScreen` | Giỏ rỗng → `EmptyState` về giỏ | `ErrorState`; lỗi khi đặt → `Alert` |
| `/orders` | Lịch sử đơn, lọc theo trạng thái (tab cuộn ngang trên điện thoại), phân trang | `RequireAuth` | Skeleton | "Bạn chưa có đơn hàng nào" | `ErrorState` |
| `/orders/:code` | Chi tiết đơn (snapshot), nút "Hủy đơn" khi `pending` | `RequireAuth` | `LoadingScreen` | — | 404 → "Không tìm thấy đơn hàng" |
| `/wishlist` | Sách yêu thích, nút bỏ yêu thích, phân trang | `RequireAuth` | Skeleton lưới | "Chưa có sách yêu thích" | `ErrorState` |
| `/account` | Tab: Thông tin (họ tên, SĐT, địa chỉ), Đổi mật khẩu, Thể loại quan tâm | `RequireAuth` | `LoadingScreen` (thể loại) | Thể loại chưa chọn: gợi ý chọn | `Alert` trong từng form |
| `/login` | Đăng nhập hoàn thiện | Công khai | Nút `loading` | — | `Alert` |
| `/register` | Đăng ký | Công khai | Nút `loading` | — | `Alert` + lỗi từng trường |

**Header** (`CustomerLayout`): logo; ô tìm kiếm (máy tính: giữa header; điện thoại: hàng thứ hai, rộng hết); biểu tượng Yêu thích, Giỏ (huy hiệu `count`), menu tài khoản (Tài khoản, Đơn hàng, Quản trị nếu admin, Đăng xuất) hoặc nút Đăng nhập / Đăng ký. Footer đơn giản. Ô tìm kiếm gửi tới `/books?q=` (B20 thay thế).

---

## 4. Các phần

### B11a: Giao diện chung, đăng nhập, đăng ký, hộp chọn thể loại
- Font, `@theme`, thành phần `ui/` ở mục 1, `format.ts`, `apiMessages.ts`, `useAsync`, `icons.tsx`.
- `CustomerLayout` mới (header, menu điện thoại, footer); ô tìm kiếm điều hướng tới `/books?q=`.
- **Đăng nhập:** giao diện mới theo `ui/`, liên kết "Chưa có tài khoản? Đăng ký" giữ `next`. Giữ hành vi B10 (429, thông báo hết phiên, `safeNext`).
- **Đăng ký** (`src/pages/RegisterPage.tsx`): họ tên, email, mật khẩu, nhập lại mật khẩu (kiểm tra phía trình duyệt); gửi `preferred_category_ids` từ `getGuestPreferences()`; thành công → `useAuth().login({email, password})` (tự chạy gộp giỏ) → về `next` hoặc `/`. Đăng nhập tự động lỗi → chuyển `/login` kèm thông báo "Đăng ký thành công, vui lòng đăng nhập". `EMAIL_EXISTS` → lỗi ở trường email; `VALIDATION_ERROR` → lỗi từng trường; 429 → thông báo chờ `retry_after`.
- **Hộp chọn thể loại** (`src/components/CategoryChooser.tsx`, gắn trong `CustomerLayout`): hiện khi `status === 'guest'` và `answered === false`, không hiện ở `/login`, `/register`. Lấy `getCategories()`; chọn bằng nút chip; "Lưu" (tắt khi chưa chọn) → `setGuestPreferences({category_ids, answered: true})`; "Bỏ qua" / Esc → `{category_ids: [], answered: true}`. `STORAGE_ERROR` thì vẫn đóng trong phiên này. Lỗi tải thể loại → đóng hộp, không chặn trang.
- `NotFoundPage`, `ForbiddenPage`, `LoadingScreen`, `AdminLayout`, `HomePage` chuyển sang token (bỏ `emerald-*`, `slate-*` đang có từ B10; không thêm trang quản trị).
- *Test:* `CategoryChooser` (lưu ghi đúng `localStorage`; bỏ qua; dựng lại không hiện; không hiện khi đã đăng nhập hoặc ở `/login`); `RegisterPage` (gửi `preferred_category_ids`, gọi `/auth/login` rồi `/cart/merge`, chuyển trang; `EMAIL_EXISTS`; 429; mật khẩu nhập lại không khớp không gửi request); `format.ts` (`86000` → `86.000đ`). Sửa `router.test.tsx` nếu đổi chữ trên giao diện.

### B11b: Danh mục sách, chi tiết, đánh giá, giỏ (thêm), yêu thích (nút)
- `CartProvider`/`useCart`, API catalog/cart/wishlist/reviews.
- Trang chủ, `/books` (bộ lọc: thể loại `select` từ `/api/categories`; NXB `select` từ `/api/publishers`; tác giả: ô tìm có gợi ý `GET /api/authors?search=` chờ 300 ms, chọn xong thành chip có nút xóa; giá: các mốc có sẵn + ô tự nhập; còn hàng; sắp xếp 5 giá trị; trên điện thoại bộ lọc mở trong `Modal`), `/books/:slug`.
- Thêm giỏ: lỗi `OUT_OF_STOCK` hiện "Chỉ còn N cuốn (giỏ đã có M)"; `BOOK_UNAVAILABLE`; thành công → `Toast` + cập nhật huy hiệu.
- Yêu thích: khách vãng lai bấm → `/login?next=/books/<slug>` (BR10); khách hàng bật/tắt `POST`/`DELETE`, cập nhật ngay.
- Đánh giá: danh sách (tên người, sao, ngày, bình luận dạng văn bản); `can_review` → form (chọn sao 1–5, bình luận ≤ 2000 ký tự); `my_review` → hiển thị + "Sửa" (`PATCH`), `is_visible = false` thì ghi "Đánh giá của bạn đang bị ẩn".
- *Test:* chi tiết sách không gọi API khi `status = loading`, request đầu tiên có `Authorization`; khách vãng lai bấm Yêu thích → trang đăng nhập, không gọi `/api/wishlist`; bình luận `<img src=x onerror=...>` hiển thị đúng nguyên văn, không tạo thẻ `img`; thêm giỏ khách vãng lai ghi `localStorage`, vượt tồn kho hiện thông báo; `/books?category=...&ordering=price` gửi đúng tham số.

### B11c: Giỏ hàng, thanh toán, đơn hàng
- `/cart`: khách vãng lai `getGuestCart` → `getBooksByIds` → `pruneGuestCart` (báo "N sách không còn bán đã được bỏ khỏi giỏ"); khách hàng `GET /api/cart`, `PATCH`/`DELETE`. Dòng `is_available = false` hiện mờ + "Ngừng kinh doanh" + nút Xóa; `quantity > stock` cảnh báo đỏ. Nút "Đặt hàng": khách vãng lai → `/login?next=/checkout` (BR05); khách hàng → `/checkout`; tắt khi không còn dòng hợp lệ.
- `/checkout`: điền sẵn từ `/api/checkout/summary`; kiểm tra trường theo `03-api.md` mục 1.7 phía trình duyệt và hiện lỗi server từng trường; nút "Đặt hàng" tắt khi đang gửi; `CART_EMPTY` nhận sau một lần đặt thành công thì bỏ qua; `OUT_OF_STOCK`/`BOOK_UNAVAILABLE` → `Alert` + tải lại tóm tắt. Thành công → `/orders/<code>` kèm thông báo "Đặt hàng thành công", cập nhật huy hiệu giỏ.
- `/orders`, `/orders/:code`: `book_slug = null` → tên sách không liên kết; hủy đơn qua `ConfirmDialog`; `CANNOT_CANCEL` → thông báo + tải lại.
- Router: `checkout`, `orders`, `orders/:code` dưới `RequireAuth`.
- *Test:* khách vãng lai bấm "Đặt hàng" ở giỏ → `/login?next=%2Fcheckout`; giỏ khách vãng lai bỏ sách không còn được trả về; thanh toán điền sẵn; bấm "Đặt hàng" hai lần nhanh chỉ một request; `CART_EMPTY` sau thành công không hiện lỗi; đơn có `book_slug = null` không có thẻ `a`; hủy đơn `pending`.

### B11d: Yêu thích, tài khoản; hoàn tất B11
- `/wishlist`, `/account` (3 tab; đổi mật khẩu lưu token mới, xóa form; thể loại quan tâm `GET`/`PUT /api/me/preferred-categories`). `AuthContext.updateUser`.
- Router: `wishlist`, `account` dưới `RequireAuth`.
- Kiểm tra toàn luồng trên trình duyệt (mục 5), sửa lỗi giao diện điện thoại.
- Đánh dấu `[x]` B11 trong `05-ke-hoach.md`; nhật ký `B11d.md` ghi việc còn lại cho B12/B20.
- *Test:* bỏ yêu thích xóa khỏi danh sách; sửa hồ sơ → tên ở header đổi; đổi mật khẩu lưu token mới, không ghi `localStorage`, `WRONG_PASSWORD` hiện ở trường mật khẩu cũ; lưu thể loại quan tâm gửi `PUT` đúng id.

---

## 5. Kiểm tra (mỗi phần)

```bash
docker compose exec frontend npm install @fontsource/be-vietnam-pro   # B11a, một lần
docker compose exec frontend npm run test
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
docker compose exec frontend npx vite build
docker compose exec backend pytest            # backend không đổi, chạy lại cho chắc
grep -rn "dangerouslySetInnerHTML" frontend/src   # phải rỗng
grep -rnE "(emerald|stone|slate|red|amber|sky|green|gray)-[0-9]" frontend/src --include=*.tsx   # phải rỗng: chỉ dùng token màu
grep -rnE "rounded-(xl|lg|md)\b" frontend/src --include=*.tsx   # phải rỗng: chỉ dùng rounded-card, rounded-control (rounded-full cho hình tròn được phép)
```

Kiểm tra phông chữ tiếng Việt (B11a) trên trình duyệt: "Đắc", "Nguyễn", "Ưu" hiển thị cùng phông, không lẫn phông dự phòng.

**Tiêu chí B11 (kiểm tra ở B11d, trên `http://localhost:5173`):** khách vãng lai xem sách → thêm giỏ → bấm Đặt hàng → đăng nhập (giỏ được gộp) → thanh toán → xem đơn → hủy đơn (tồn kho hoàn lại). Thêm luồng đăng ký mới (tự đăng nhập, thể loại đã chọn được chuyển). Xem từng trang ở khung 375px (DevTools) không tràn ngang, nút đủ lớn. Dùng tài khoản thử `khachthu@example.com` (B10b) và dữ liệu `data/books.sample.csv` nếu CSDL trống.

## File chính

- Sửa: `frontend/src/index.css`, `src/main.tsx` (nạp font), `src/App.tsx` (`CartProvider`, `ToastProvider`), `src/router.tsx`, `src/components/CustomerLayout.tsx`, `src/pages/LoginPage.tsx`, `src/auth/AuthContext.ts`, `src/auth/AuthProvider.tsx`, `src/api/{auth,cart,catalog}.ts`, `src/types/*.ts`.
- Mới: `src/components/ui/*`, `src/components/{CategoryChooser,icons}.tsx`, `src/cart/*`, `src/hooks/useAsync.ts`, `src/lib/{format,apiMessages}.ts`, `src/api/{wishlist,orders,reviews}.ts`, `src/pages/{Register,Books,BookDetail,Cart,Checkout,Orders,OrderDetail,Wishlist,Account}Page.tsx`, test cạnh từng file.
- Tài liệu: `docs/ke-hoach-B11.md`, `docs/05-ke-hoach.md`, `docs/nhat-ky/B11a.md`…`B11d.md`; `CLAUDE.md` (hai quy ước mới: trả lời bằng tiếng Việt; token giao diện trong `@theme`).
