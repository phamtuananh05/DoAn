# Kế hoạch B10: Nền tảng frontend

## Context

Backend (B01–B09b) đã xong, 969 test đạt. Frontend hiện chỉ có trang kiểm tra kết nối (`App.tsx`) và `apiClient` trống (`frontend/src/api/client.ts`, ghi chú "Interceptor xác thực bổ sung ở B10"). B10 dựng nền cho B11/B12: router, layout, xác thực theo `03-api.md` mục 1.2 (access token trong bộ nhớ, refresh qua cookie `httpOnly`), dữ liệu khách vãng lai trong `localStorage`, luồng sau đăng nhập, kiểu TypeScript dùng chung, Vitest.

**Đã thống nhất với người dùng:**
- Chia **B10a** / **B10b** (hai commit, hai nhật ký `docs/nhat-ky/B10a.md`, `B10b.md`). Việc đầu tiên: chép kế hoạch này ra `docs/ke-hoach-B10.md`, commit `Lưu kế hoạch B10`.
- **Thể loại quan tâm khi đăng nhập:** nếu tài khoản (khách hàng) chưa có thể loại quan tâm thì chuyển thể loại trong `localStorage` vào tài khoản. Đây là **đổi thiết kế** → cập nhật BR13 (`01-yeu-cau.md`), `03-api.md` (mục 1.2 hoặc mục 2, ghi luồng sau đăng nhập), `05-ke-hoach.md` (B10).
- **Trang đăng nhập tối giản ở B10** (để kiểm tra tiêu chí); B11 hoàn thiện giao diện và làm đăng ký. Ghi rõ vào `05-ke-hoach.md` B10/B11.

Dữ kiện backend đã kiểm tra:
- `POST /api/auth/login` trả `{access, user}`; `POST /api/auth/refresh` chỉ trả `{access}` → khôi phục phiên = refresh rồi `GET /api/me` (`backend/accounts/views.py`).
- Refresh lỗi (trừ `CSRF_HEADER_MISSING`) thì server xóa cookie. Refresh token xoay vòng + blacklist → **hai lần refresh song song với cùng cookie sẽ làm lần sau bị từ chối và cookie bị xóa** (đăng xuất). Vì vậy dedupe refresh là bắt buộc, kể cả lúc khởi động dưới `StrictMode` (effect chạy 2 lần).
- `PUT /api/me/preferred-categories` trả 400 nếu có id không tồn tại (`CategoryIdsField`) → lọc id theo `GET /api/categories` trước khi gửi.
- `/api/cart/merge`, preferred-categories là 👤: admin nhận 403 → bỏ qua cho admin.
- **429 đã có `details.retry_after`** (`backend/config/exceptions.py`, nhánh `Throttled`; test `backend/accounts/tests/test_throttle.py` kiểm tra cả `retry_after > 0` và header `Retry-After`; đã ghi ở `03-api.md` mục 1.5) → **giữ nguyên backend**. Lưu ý `retry_after` có thể là `null` (khi `exc.wait` là `None`) → kiểu `number | null`, frontend hiện thông báo chung khi `null`.
- **Ghi chú bổ sung (người dùng yêu cầu):** các trang có dữ liệu cá nhân hóa (trang chủ, chi tiết sách, gợi ý) chỉ gọi API khi `status` của `AuthProvider` khác `'loading'`, để request có token ngay lần đầu. Ghi vào B11 trong `05-ke-hoach.md` và mục "Vấn đề còn lại" của nhật ký `B10b.md`.

**Thứ tự thực hiện ngay:** (1) chép kế hoạch ra `docs/ke-hoach-B10.md`, commit `Lưu kế hoạch B10`; (2) làm B10a, chạy test/lint/typecheck, nhật ký `B10a.md`, commit `B10a: ...`; dừng lại báo cáo trước B10b.

---

## B10a: Hạ tầng (không giao diện)

### 1. Gói và cấu hình
- Thêm devDependencies: `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/dom`, `@testing-library/jest-dom`, `@testing-library/user-event` (kiểm tra bản tương thích Vite 8 bằng `npm view vitest peerDependencies` trước khi cài). Cài trong container: `docker compose exec frontend npm install -D ...` (cập nhật `package-lock.json`).
- `vite.config.ts`: dùng `defineConfig` từ `vitest/config`, khối `test: { environment: 'jsdom', setupFiles: ['./src/test/setup.ts'], restoreMocks: true }`.
- `src/test/setup.ts`: `import '@testing-library/jest-dom/vitest'`, `afterEach(() => { cleanup(); localStorage.clear() })`.
- `package.json`: `"test": "vitest run"` (lệnh `npm run test` đã có trong CLAUDE.md).
- Không dùng thư viện mock HTTP: test interceptor bằng `adapter` giả gán vào `apiClient` (hàm nhận config, trả/ném theo kịch bản, đếm số lần gọi).

### 2. Kiểu TypeScript (`src/types/`)
- `api.ts`: `ApiErrorCode` (union đủ mã ở `03-api.md` mục 1.5), `ApiErrorBody { code; message; details: Record<string, unknown> }`, `Paginated<T>`.
- `auth.ts`: `Role = 'customer' | 'admin'`, `User {id, email, full_name, phone, address, role, date_joined}`, `LoginResponse {access, user}`, `RefreshResponse {access}`.
- `catalog.ts`: `AuthorBrief`, `CategoryBrief {id, name, slug}`, `PublisherBrief`, `BookSummary` (định dạng sách chung mục 3), `BookDetail`, `MyReview`.
- `cart.ts`: `CartLine {book, quantity, line_total, is_available, stock}`, `Cart {items, subtotal}`, `CartMergeItem {book_id, quantity}`, `GuestCartItem`.
- `order.ts`: `OrderStatus` (5 trạng thái), `OrderItem`, `OrderDetail`, `OrderListItem`, `CheckoutSummary`, `PlaceOrderPayload`.
- `src/api/errors.ts`: `getApiError(err: unknown): (ApiErrorBody & {status}) | null` — type guard, không dùng `any`; dùng ở interceptor và mọi form sau này.

### 3. Token trong bộ nhớ và Interceptor (`src/api/`)
- `tokenStore.ts`: biến module `accessToken: string | null`; `getAccessToken`, `setAccessToken`, `clearAccessToken`. **Không** đụng `localStorage`.
- `authEvents.ts`: bộ phát sự kiện nhỏ, hai sự kiện `sessionExpired` và `accountLocked`; interceptor (ngoài React) phát, `AuthProvider` (B10b) nghe.
- `client.ts`:
  - `withCredentials: true`; header mặc định `X-Requested-With: XMLHttpRequest` (cùng nguồn, gắn cho mọi request là đơn giản và đáp ứng yêu cầu ở refresh/logout).
  - **Request interceptor:** có token thì gắn `Authorization: Bearer`.
  - `refreshAccessToken()`: **một promise dùng chung** khi đang refresh (nhiều request 401 cùng lúc, hoặc khởi động 2 lần dưới StrictMode, chỉ có 1 lần gọi `POST /auth/refresh`). Thành công → `setAccessToken`. Bọc trong `navigator.locks.request('auth-refresh', ...)` nếu trình duyệt hỗ trợ, để hai tab không refresh song song với cùng cookie (tab sau sẽ đọc cookie mới) — có fallback khi không có `navigator.locks`.
  - **Response interceptor:**
    - 401 và `code === 'TOKEN_INVALID'`, request **không phải** `/auth/refresh`, chưa retry (`config._retry`): nếu token hiện tại khác token request đã gửi (đã có người refresh xong) thì gửi lại ngay; ngược lại `await refreshAccessToken()` rồi gửi lại một lần với token mới.
    - Refresh thất bại → `clearAccessToken()`, phát `sessionExpired` (trừ khi lỗi là `ACCOUNT_LOCKED`, xem dưới), request gốc bị reject.
    - 401 `NOT_AUTHENTICATED` hoặc lỗi khác: trả lỗi nguyên vẹn, không refresh.
    - 403 `ACCOUNT_LOCKED` ở bất kỳ request nào (kể cả refresh), **trừ `/auth/login`** (form đăng nhập tự hiện thông báo, người dùng chưa có phiên): `clearAccessToken()`, phát `accountLocked`.
  - Khai báo kiểu `_retry` bằng module augmentation `InternalAxiosRequestConfig`, không `any`.
- `src/api/auth.ts`: `login`, `refreshSession` (gọi `refreshAccessToken`), `logout` (`POST /auth/logout`, luôn xóa token kể cả lỗi), `getMe`, `getPreferredCategories`, `putPreferredCategories`.
- `src/api/cart.ts`: `mergeCart(items)`. `src/api/catalog.ts`: `getCategories`, `getBooksByIds(ids)` (`?ids=...&page_size=100`).

### 4. localStorage khách vãng lai (`src/lib/guestStorage.ts`)
- Hàm nền `readJson(key, parse)` / `writeJson(key, value)` / `removeKey(key)`: mọi truy cập `localStorage` và `JSON.parse` bọc `try/catch` (storage bị tắt, hết dung lượng, JSON hỏng) → trả giá trị mặc định, dữ liệu hỏng thì xóa khóa.
- Ba khóa duy nhất, tiền tố `bookstore.`:
  - `guestCart`: `[{book_id, quantity}]`. Đọc thì lọc từng phần tử: `book_id` nguyên dương, `quantity` nguyên ≥ 1; trùng `book_id` lấy max; tối đa **100** dòng (khớp giới hạn `ids` và `cart/merge`). API: `getGuestCart`, `addGuestCartItem(bookId, qty, stock)` (cộng dồn; vượt tồn kho trả kết quả lỗi `{ok:false, available, inCart}` giống `OUT_OF_STOCK`, không tự cắt — BR04), `setGuestCartQuantity`, `removeGuestCartItem`, `pruneGuestCart(returnedIds)` (bỏ sách không còn được `GET /api/books?ids=` trả về), `clearGuestCart`.
  - `preferredCategories`: `{category_ids: number[], answered: boolean}` (`answered` để B11 không hiện lại hộp chọn khi đã "Bỏ qua"). API: `getGuestPreferences`, `setGuestPreferences`.
  - `searchHistory`: `string[]` mới nhất trước, bỏ trùng, cắt khoảng trắng, tối đa 10 (hằng số đặt tên `SEARCH_HISTORY_LIMIT`; tài liệu chưa có con số → ghi vào nhật ký). API: `getSearchHistory`, `addSearchHistory`, `clearSearchHistory`.

### 5. Test B10a
- `src/api/client.test.ts`: gắn `Authorization` khi có token; 401 `TOKEN_INVALID` → refresh rồi gửi lại với token mới; **3 request cùng 401 → đúng 1 lần refresh**, cả 3 thành công; 401 `NOT_AUTHENTICATED` không refresh; lỗi ở chính `/auth/refresh` không gọi refresh lồng; request gửi lại vẫn 401 thì không lặp; refresh lỗi → token bị xóa, phát `sessionExpired`, các request gốc reject; 403 `ACCOUNT_LOCKED` → token bị xóa, phát `accountLocked`; refresh gửi header `X-Requested-With`; hai lần gọi `refreshSession()` đồng thời chỉ gọi 1 request.
- `src/lib/guestStorage.test.ts`: thêm/cộng dồn/đặt số lượng/xóa; vượt tồn kho bị từ chối; JSON hỏng, sai kiểu, phần tử sai bị bỏ qua; `localStorage` ném lỗi (mock `getItem`/`setItem`) không làm hỏng ứng dụng; giới hạn 100; `pruneGuestCart`; lịch sử tìm kiếm bỏ trùng và giới hạn.
- `npm run test`, `npm run lint`, `npm run typecheck` đều đạt.

---

## B10b: Router, phiên đăng nhập, luồng sau đăng nhập

### 1. Router và layout
- Thêm `react-router` (v7, chế độ khai báo `createBrowserRouter`).
- `src/router.tsx`:
  - Khu khách hàng dưới `CustomerLayout` (header: logo, liên kết Đăng nhập / tên người dùng + Đăng xuất; với admin có liên kết "Quản trị"): `/` (trang chủ tạm), `/login`, và chỗ trống cho B11.
  - `/admin/*` dưới `RequireAdmin` + `AdminLayout` (thanh bên tối giản, trang `/admin` tạm).
  - Trang 404.
- `RequireAuth` (B11 dùng cho giỏ/đơn): chưa đăng nhập → `/login?next=<đường dẫn hiện tại>`. `RequireAdmin`: chưa đăng nhập → `/login?next=...`; khách hàng → trang "Không có quyền truy cập". Khi `status === 'loading'` hiện màn hình chờ, **không** chuyển hướng.
- `App.tsx` thay bằng `AuthProvider` + `RouterProvider`; bỏ trang health tạm (giữ `src/api/health.ts`).
- Giao diện Tailwind đơn giản, responsive (header thu gọn trên điện thoại).

### 2. `AuthProvider` (`src/auth/AuthProvider.tsx`, hook `useAuth` ở `src/hooks/useAuth.ts`)
- State: `status: 'loading' | 'authenticated' | 'guest'`, `user: User | null`, `notice` (lý do bị đăng xuất).
- **Khôi phục phiên khi khởi động:** gọi `bootstrapSession()` — promise ở cấp module, chỉ chạy một lần: `refreshAccessToken()` → `getMe()`; lỗi thì là khách vãng lai (không phát `sessionExpired`, không chuyển trang).
- Nghe `authEvents`: `sessionExpired` → `user = null`, chuyển `/login` với thông báo "Phiên đăng nhập đã hết hạn"; `accountLocked` → như trên, thông báo "Tài khoản của bạn đã bị khóa". Điều hướng bằng một component con bên trong router (`AuthEventsListener`) dùng `useNavigate`.
- `login(email, password)`: gọi API, `setAccessToken`, `user`, chạy **luồng sau đăng nhập**, trả `user` để trang login chuyển hướng.
- `logout()`: `POST /auth/logout` (bỏ qua lỗi), xóa token, `user = null`, về `/`.

### 3. Luồng sau đăng nhập (`src/auth/afterLogin.ts`)
Chỉ với `role = customer`; admin bỏ qua (API là 👤). Hai việc chạy độc lập, lỗi không chặn đăng nhập:
1. **Gộp giỏ:** giỏ khách không rỗng → `POST /api/cart/merge` → thành công thì `clearGuestCart()`; lỗi thì giữ giỏ khách.
2. **Thể loại quan tâm:** có `category_ids` trong `localStorage` → `GET /api/me/preferred-categories`; nếu rỗng → lọc id theo `GET /api/categories` → còn id thì `PUT`. Giữ nguyên dữ liệu `localStorage`.
- B11 dùng lại cho đăng ký (đăng ký gửi `preferred_category_ids` rồi tự gọi login → chạy luồng này; bước 2 sẽ thấy tài khoản đã có nên không PUT).

### 4. Trang đăng nhập tối giản (`src/pages/LoginPage.tsx`)
- Email, mật khẩu, nút tắt khi đang gửi. Hiển thị `message` từ API cho `INVALID_CREDENTIALS`, `ACCOUNT_LOCKED`, `VALIDATION_ERROR`; 429 hiển thị "Vui lòng thử lại sau N giây" theo `details.retry_after`; hiện `notice` (hết phiên / bị khóa).
- Thành công: `next` hợp lệ (bắt đầu bằng `/`, không phải `//`) thì về `next`; không có thì admin → `/admin`, khách hàng → `/`. Đã đăng nhập mà vào `/login` thì chuyển đi.

### 5. Test B10b
- `src/auth/AuthProvider.test.tsx`: khởi động refresh thành công → gọi `/me`, thành `authenticated`; refresh lỗi → `guest`; bọc `StrictMode` vẫn chỉ 1 lần refresh; sau đăng nhập `localStorage` không chứa token (duyệt mọi khóa, không giá trị nào chứa access token, chỉ có khóa `bookstore.*` cho phép); `accountLocked` → đăng xuất, hiện thông báo.
- `src/auth/afterLogin.test.ts`: giỏ khách được gửi merge và xóa khi thành công; merge lỗi thì giữ; giỏ rỗng không gọi; admin không gọi; thể loại: tài khoản rỗng → PUT với id đã lọc, tài khoản đã có → không PUT, id không tồn tại bị loại.
- `src/router.test.tsx` (hoặc test guard): khách vãng lai vào `/admin` → trang đăng nhập; khách hàng vào `/admin` → không có quyền; admin vào được; đang `loading` không chuyển hướng.
- Test mock module `src/api/*` bằng `vi.mock`, interceptor đã test riêng ở B10a.

### 6. Tài liệu
- Thêm vào B11 (`05-ke-hoach.md`): trang có dữ liệu cá nhân hóa chỉ gọi API khi `status !== 'loading'`.
- Cập nhật BR13 (`01-yeu-cau.md`), `03-api.md` (luồng sau đăng nhập: gộp giỏ, chuyển thể loại khi tài khoản chưa có; `403 ACCOUNT_LOCKED` ở `/auth/login` không phát sự kiện toàn cục), `05-ke-hoach.md` (B10 chia a/b, login tối giản; B11 hoàn thiện login + đăng ký), CLAUDE.md nếu có lệnh mới.
- Đánh dấu `[x]` B10 sau B10b; nhật ký `B10a.md`, `B10b.md` theo mẫu 6 mục; commit `B10a: ...`, `B10b: ...` (không có dòng Co-Authored-By theo memory).

---

## Kiểm tra (end-to-end)

1. `docker compose exec frontend npm run test` / `npm run lint` / `npm run typecheck` đạt; `docker compose exec backend pytest` vẫn đạt (không đổi backend).
2. Thủ công trên `http://localhost:5173` (cả khung điện thoại trong DevTools):
   - Đăng nhập khách hàng → tải lại trang vẫn đăng nhập; DevTools → Application → Local Storage không có token; cookie `refresh_token` là HttpOnly.
   - Tạm đặt `ACCESS_TOKEN_LIFETIME` ngắn (hoặc sửa token trong bộ nhớ qua test) để thấy request tự refresh không hiện lỗi; Network chỉ có 1 lần `/auth/refresh`.
   - Xóa cookie rồi gọi API cần đăng nhập → về `/login` với thông báo hết phiên.
   - Admin khóa tài khoản đang đăng nhập (qua API B09b) → phía khách bị đăng xuất, thấy thông báo bị khóa.
   - Thêm giỏ khách bằng tay vào `localStorage` (hoặc trong console bằng hàm của `guestStorage`) → đăng nhập → `GET /api/cart` có sách, giỏ khách bị xóa; thể loại quan tâm được chuyển khi tài khoản chưa có.
   - Khách hàng vào `/admin` bị chặn; admin đăng nhập vào `/admin`.
