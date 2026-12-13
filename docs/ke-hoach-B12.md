# Kế hoạch B12: Giao diện quản trị

## Context

B09 đã có đủ API quản trị (`03-api.md` mục 10.1, 10.2, 10.4); B10–B11 đã có nền frontend, token giao diện (`src/index.css`), thành phần `src/components/ui/`, `AdminLayout` (thanh bên `sidebar*`) và `RequireAdmin`. Khu `/admin` hiện chỉ có trang "Tổng quan" tạm. B12 làm toàn bộ giao diện quản trị cho UC18–UC24, UC26 (UC17 đăng nhập quản trị đã có: đăng nhập xong admin về `/admin`; UC25 mô hình gợi ý thuộc giai đoạn gợi ý, không làm ở đây).

**Đã thống nhất với người dùng:**
- Biểu đồ dùng **Recharts** (thêm một gói); màu lấy từ token qua `var(--color-...)`, không ghi mã màu trực tiếp.
- **Các trang `/admin/*` tải riêng** bằng `React.lazy` + `Suspense`, để khách hàng không phải tải Recharts và code quản trị.
- **Mỗi biểu đồ có bảng số liệu** đi kèm (nút chuyển "Biểu đồ / Bảng"), dễ đọc và dễ kiểm thử.
- Thêm/sửa sách là **trang riêng** (`/admin/books/new`, `/admin/books/:id`), không dùng hộp thoại; **cảnh báo khi rời trang mà chưa lưu thay đổi**.

**Đánh số tài liệu** (người dùng yêu cầu khi duyệt): file định hướng giao diện là `docs/06-giao-dien.md`; tài liệu kiểm thử của B22 đổi từ `docs/06-kiem-thu.md` thành **`docs/07-kiem-thu.md`** (sửa `05-ke-hoach.md` dòng B22; `CLAUDE.md` hiện chưa nhắc tới, kiểm tra lại khi sửa). Đổi tên này làm ngay trong commit `Lưu kế hoạch B12`.

**Thứ tự ngay khi được duyệt:** (1) chép kế hoạch này ra `docs/ke-hoach-B12.md`, ghi chia B12a–B12d vào `05-ke-hoach.md`, đổi `06-kiem-thu.md` → `07-kiem-thu.md` trong `05-ke-hoach.md`, commit `Lưu kế hoạch B12`; (2) làm B12a, test/lint/typecheck/build, nhật ký `docs/nhat-ky/B12a.md`, commit; **dừng lại báo cáo** trước mỗi phần tiếp theo. B12 chỉ đánh dấu `[x]` sau B12d.

---

## 1. Giao diện chung khu quản trị

- **Dùng chung token và `ui/` của B11** (`docs/ke-hoach-B11.md` mục 1): `Button`, `TextField`, `TextArea`, `Select`, `Checkbox`, `Alert`, `Toast`, `Modal`, `ConfirmDialog`, `Pagination`, `Skeleton`, `EmptyState`, `ErrorState`, `OrderStatusBadge`, `BookCover`, `useAsync`, `errorMessage`/`fieldErrors`, `formatPrice`/`formatDateTime`. Không dùng tên bảng màu, `rounded-xl/lg/md`, không `dangerouslySetInnerHTML`.
- **Thanh bên** (`AdminLayout`): Tổng quan, Sách, Thể loại, Tác giả, Nhà xuất bản, Đơn hàng, Người dùng, Đánh giá; phía dưới: Tài khoản (`/account`, đổi mật khẩu/hồ sơ), Về cửa hàng, Đăng xuất. Điện thoại: thanh trên cùng cuộn ngang (như hiện tại).
- **Thành phần quản trị mới** (`src/components/admin/`):
  - `DataTable<T>`: cột khai báo `{ header, cell(row), className }`, `rowKey`; bọc `overflow-x-auto` để điện thoại cuộn ngang; trạng thái tải (dòng `Skeleton`), rỗng (`EmptyState`), lỗi (`ErrorState` + "Thử lại"); `aria-busy` khi tải lại.
  - `AdminPageHeader`: tiêu đề + nút hành động (ví dụ "Thêm sách").
  - `FilterBar`: ô tìm kiếm dạng form (Enter hoặc nút "Tìm", không gọi API mỗi lần gõ), các `Select` lọc, nút "Xóa bộ lọc".
  - `EntityPicker`: ô tìm có gợi ý (`?search=`, chờ 300 ms) cho tác giả (nhiều, **có thứ tự**, nút ↑/↓/×) và nhà xuất bản (một).
- **Tải riêng (code splitting):** trong `router.tsx`, mọi trang quản trị khai báo bằng `lazy(() => import('./admin/...').then(m => ({ default: m.XxxPage })))`; `AdminLayout` bọc `<Outlet />` trong `<Suspense fallback={<LoadingScreen />}>` (thanh bên vẫn hiện khi chuyển trang). `AdminLayout`, `RequireAdmin` giữ tải thường (nhẹ). Module khu khách hàng **không được import** gì từ `src/admin/`, `src/components/admin/`, `recharts`. Kiểm tra sau `vite build`: Recharts nằm trong chunk riêng, chunk vào (`index-*.js`) không chứa `recharts` (mục 4). Test router dùng `findBy…` để chờ trang lazy.
- **Hook** `src/hooks/useListParams.ts`: đọc/ghi `page`, `search` và bộ lọc trên URL (`useSearchParams`), đổi bộ lọc thì về trang 1; dùng chung cho mọi trang danh sách. Kích thước trang 20 (mặc định API), `Pagination` có sẵn.
- **Lớp API** `src/api/admin/` (`books.ts`, `taxonomy.ts`, `orders.ts`, `users.ts`, `reviews.ts`, `stats.ts`) và kiểu trong `src/types/admin.ts`. Tham số rỗng/`undefined` bị bỏ trước khi gửi (như `api/orders.ts`).
- **Trạng thái tải/rỗng/lỗi** như B11: danh sách → skeleton dòng; rỗng có bộ lọc → "Không có kết quả phù hợp" + "Xóa bộ lọc"; 404 chi tiết → `EmptyState` + quay lại danh sách.

## 2. Các trang

| Đường dẫn | Trang | UC |
|---|---|---|
| `/admin` | Bảng điều khiển thống kê | UC26 |
| `/admin/books` | Danh sách sách: tìm (tên, tác giả), lọc Đang bán/Đã ẩn, "Sắp hết hàng" (`low_stock`); cột ảnh, tên, tác giả, giá, tồn kho (đỏ khi thấp), đã bán, trạng thái; nút Sửa, Ẩn/Hiện, Đánh giá (→ `/admin/reviews?book=<id>`) | UC18 |
| `/admin/books/new`, `/admin/books/:id` | Form thêm/sửa sách + ảnh bìa | UC18 |
| `/admin/categories`, `/admin/authors`, `/admin/publishers` | Danh sách + thêm/sửa (Modal) + xóa | UC19–21 |
| `/admin/orders`, `/admin/orders/:code` | Danh sách đơn (lọc trạng thái, tìm, từ ngày/đến ngày) và chi tiết, đổi trạng thái | UC22 |
| `/admin/users` | Người dùng: lọc vai trò, trạng thái, tìm; khóa/mở khóa | UC23 |
| `/admin/reviews` | Đánh giá: lọc hiện/ẩn, theo sách; ẩn/hiện | UC24 |

### Quy tắc từng trang (theo ghi chú B09a, B09b, `05-ke-hoach.md`)

- **Form sửa sách:** trang `/admin/books/:id` luôn gọi `GET /api/admin/books/{id}` khi mở (không dùng dữ liệu của dòng trong danh sách). Hiển thị rõ **"Tồn kho hiện tại: N"** cạnh ô "Tồn kho mới" (ô điền sẵn N, ghi chú "Ghi đè giá trị tuyệt đối"). Khi lưu chỉ gửi `PATCH` các trường đã đổi so với dữ liệu vừa tải; **ô tồn kho không đổi thì không gửi `stock`**. Lưu xong cập nhật form bằng dữ liệu trả về. Tác giả gửi `author_ids` theo thứ tự hiển thị trong `EntityPicker`; thể loại là danh sách ô chọn (tải hết bằng `page_size=100`, nhiều trang thì tải tiếp). `VALIDATION_ERROR` → lỗi dưới từng ô (`fieldErrors`); lỗi "vừa bị xóa" (non_field) → `Alert`. Ô `is_active` ("Đang bán").
- **Cảnh báo rời trang khi chưa lưu** (`src/hooks/useUnsavedChangesWarning.ts`, dùng cho form sách): "đã sửa" = giá trị form khác dữ liệu vừa tải (hoặc khác form trống khi thêm), hoặc đã chọn ảnh bìa mà chưa tải lên. Điều hướng trong ứng dụng → `useBlocker` của React Router (router dạng data, đã có) → `ConfirmDialog` "Rời trang mà không lưu?" (Ở lại / Rời trang). Đóng tab, tải lại trang → sự kiện `beforeunload` (hộp mặc định của trình duyệt). Không chặn khi vừa lưu thành công (kể cả chuyển từ "thêm" sang trang sửa) và khi đang gửi.
- **Thêm sách:** gửi `POST`, thành công → chuyển `/admin/books/:id` (toast "Đã thêm sách") để tải ảnh bìa.
- **Ảnh bìa** (chỉ ở trang sửa, tức sau khi sách đã lưu): chọn file → **xem trước** bằng `URL.createObjectURL` (thu hồi khi đổi/rời trang), kiểm tra sơ bộ phía trình duyệt (JPG/PNG/WebP theo `type`, ≤ 2 MB) chỉ để báo sớm, server vẫn là nơi quyết định; nút "Tải ảnh lên" gửi `FormData` (`file`) tới `POST .../cover`. Lỗi **`INVALID_FILE`** → hiện `details.file` dưới ô chọn ảnh; thành công → ảnh mới, toast.
- **Ẩn/hiện sách** ở danh sách: `PATCH {is_active}` (không gửi trường khác), cập nhật dòng, toast.
- **Thể loại, tác giả, NXB:** một trang dùng chung `TaxonomyAdminPage` cấu hình theo loại (cột: tên, slug/mô tả/tiểu sử rút gọn, số sách `book_count`). Thêm/sửa trong `Modal` (tên; mô tả cho thể loại, tiểu sử cho tác giả); tên trùng → lỗi ở ô tên. **Xóa qua `ConfirmDialog`**; nhận **`IN_USE`** → hộp hiện `Alert` "Không thể xóa: còn N sách liên kết (kể cả sách đã ẩn)." với N = `details.book_count`, và cập nhật `book_count` của dòng.
- **Đơn hàng:** danh sách (mã, khách, người nhận, SĐT, ngày đặt, tổng, `OrderStatusBadge`), lọc trạng thái, tìm, `from`/`to` (ô ngày, gửi riêng từng đầu được). Chi tiết hiển thị snapshot như trang khách (dùng lại dòng sách/khối thanh toán của `OrderDetailPage`, tách thành thành phần dùng chung `components/orders/`), thêm khách đặt (`user`). **Chỉ hiện nút chuyển trạng thái hợp lệ** theo bảng `ADMIN_TRANSITIONS` phía frontend (`pending` → Xác nhận / Hủy; `confirmed` → Giao hàng / Hủy; `shipping` → Hoàn thành; `completed`, `cancelled` → không nút). **Hủy qua `ConfirmDialog`** (ghi rõ tồn kho được hoàn lại). Nhận **`INVALID_STATUS_TRANSITION`** → `Alert` "Đơn vừa được chuyển sang <nhãn của `details.from`>" + tải lại chi tiết.
- **Người dùng:** cột email, họ tên, SĐT, vai trò, trạng thái, ngày tạo. **Khóa qua `ConfirmDialog`** (nói rõ người đó bị đăng xuất ngay); mở khóa bấm trực tiếp. **Dòng của chính mình (`user.id === useAuth().user.id`) không có nút khóa** (ghi "Bạn"). Nhận `CANNOT_LOCK_SELF` vẫn hiện `message` (phòng hờ).
- **Đánh giá:** cột sách (liên kết tới trang sửa sách), người viết, sao, bình luận (văn bản thường, `whitespace-pre-line`, rút gọn có "Xem thêm"), ngày, trạng thái; nút Ẩn/Hiện (không cần xác nhận, đảo được). Lọc `?book=` hiện chip "Sách: <tên>" + bỏ lọc (tên lấy từ `GET /api/admin/books/{id}`).

### Bảng điều khiển thống kê (`/admin`)

- **Chọn khoảng:** nút có sẵn 7 ngày / 30 ngày (mặc định) / 90 ngày / 12 tháng + hai ô ngày tự chọn; khoảng nằm trên URL (`from`, `to`). Gửi cả hai hoặc không gửi (đúng `03-api.md` 10.4).
- **Ô số liệu (`StatCard`)**: Doanh thu, Đơn hàng, Khách hàng mới (giá trị, kỳ trước, % thay đổi), Sách đang bán. `change_percent` hiển thị `+50,0%` (`text-success`) / `−25,0%` (`text-danger`) / `0,0%`; **`null` → "—"** (kèm `title` "Kỳ trước bằng 0"), không hiện 0% hay ∞.
- **Doanh thu theo thời gian:** Recharts `BarChart` (cột doanh thu, tooltip có số đơn, trục tiền rút gọn "1,5tr"). **Khoảng > 366 ngày tự chuyển `group_by=month`** và tắt lựa chọn "Theo ngày"; ≤ 366 ngày cho chọn Theo ngày / Theo tháng.
- **Sách bán chạy:** `top-books?limit=10` theo cùng khoảng: bảng xếp hạng (ảnh, tên, số lượng, doanh thu; sách đã ẩn có nhãn "Đã ẩn") kèm thanh ngang Recharts.
- **Đơn theo trạng thái** (toàn thời gian): `BarChart` ngang 5 trạng thái theo thứ tự API, màu theo trạng thái giống `OrderStatusBadge`.
- **Màu biểu đồ từ token:** `src/lib/chartTheme.ts` chỉ chứa chuỗi `var(--color-primary)`, `var(--color-border)`, `var(--color-text-muted)`, `var(--color-warning)`, `var(--color-info)`, `var(--color-success)`, `var(--color-danger)` (không có mã hex); mọi `fill`/`stroke` của Recharts lấy từ đây. Kiểm tra trên trình duyệt rằng các biến có trong CSS đã build; nếu Tailwind bỏ biến không dùng thì đổi khối thành `@theme static`.
- **Bảng số liệu cho mỗi biểu đồ:** thành phần `ChartPanel` (tiêu đề, nút chuyển "Biểu đồ / Bảng" dạng hai nút `aria-pressed`, khối tải/rỗng/lỗi riêng) nhận `chart` và `table`. Bảng: doanh thu (kỳ, doanh thu `86.000đ`, số đơn); sách bán chạy (hạng, sách, số lượng, doanh thu); đơn theo trạng thái (trạng thái, số đơn). Mặc định xem biểu đồ; lựa chọn giữ trong state của khối. Một khối lỗi không làm hỏng cả trang.
- **Test:** giả `ResizeObserver` trong `src/test/setup.ts` cho `ResponsiveContainer`; test chuyển sang chế độ **Bảng** rồi kiểm tra số liệu, tham số gửi đi và "—", không kiểm tra hình SVG.

---

## 3. Các phần

### B12a: Hạ tầng quản trị; thể loại, tác giả, nhà xuất bản (UC19–21)
- `AdminLayout` (liên kết đầy đủ, `Suspense`), chuyển route quản trị sang `React.lazy`, `components/admin/*` (`DataTable`, `AdminPageHeader`, `FilterBar`), `useListParams`, `api/admin/taxonomy.ts`, `types/admin.ts`, `TaxonomyAdminPage` + 3 route.
- *Test:* danh sách gửi đúng `search`/`page`; thêm, sửa gửi đúng dữ liệu, tên trùng hiện lỗi ở ô; xóa qua hộp xác nhận gọi `DELETE`; **`IN_USE` hiện số sách** và không xóa dòng; thanh bên có đủ liên kết; trang lazy hiện sau khi tải (`findBy…`); khách hàng vào `/admin/categories` → trang cấm.

### B12b: Sách và ảnh bìa (UC18)
- `api/admin/books.ts`, `/admin/books`, `/admin/books/new`, `/admin/books/:id`, `EntityPicker`, `CoverUploader`.
- *Test:* trang sửa **gọi `GET /api/admin/books/{id}` khi mở** và hiện "Tồn kho hiện tại"; đổi tên không đổi tồn kho → `PATCH` **không có `stock`**; đổi tồn kho → có `stock`; `author_ids` đúng thứ tự sau khi đổi ↑/↓; thêm sách thành công → chuyển trang sửa; xem trước ảnh; **`INVALID_FILE` hiện `details.file`**; ẩn/hiện ở danh sách gửi đúng `{is_active}`; lọc `low_stock=true`; **sửa ô rồi bấm liên kết thanh bên → hộp "Rời trang mà không lưu?"** ("Ở lại" giữ dữ liệu, "Rời trang" chuyển đi); chưa sửa hoặc vừa lưu xong thì chuyển trang không hỏi; có thay đổi thì `beforeunload` bị chặn (`defaultPrevented`).

### B12c: Đơn hàng, người dùng, đánh giá (UC22–24)
- Tách phần hiển thị chi tiết đơn của `OrderDetailPage` thành thành phần dùng chung (không đổi hành vi trang khách; test B11c vẫn đạt). `api/admin/{orders,users,reviews}.ts`, 4 trang.
- *Test:* **mỗi trạng thái chỉ có đúng các nút hợp lệ** (5 trường hợp); hủy phải qua hộp xác nhận; `INVALID_STATUS_TRANSITION` → thông báo + tải lại; lọc ngày gửi `from`/`to`; **khóa qua hộp xác nhận**, **không có nút khóa ở dòng của mình**; mở khóa gửi `{is_active: true}`; ẩn đánh giá gửi `{is_visible: false}`; bình luận `<img onerror>` hiển thị nguyên văn.

### B12d: Bảng điều khiển thống kê (UC26); hoàn tất B12
- `npm install recharts` (trong container), `api/admin/stats.ts`, `chartTheme.ts`, `StatCard`, các khối biểu đồ, thay `AdminHomePage`.
- `ChartPanel` (biểu đồ / bảng) cho ba khối biểu đồ.
- *Test:* chế độ Bảng hiện đúng số liệu từng khối (doanh thu `150.000đ`, số đơn; sách bán chạy theo hạng; 5 trạng thái); `change_percent = null` → "—", số âm/dương đúng định dạng; khoảng 400 ngày → gọi `revenue` với `group_by=month`; mặc định không gửi `from`/`to`; một khối lỗi thì khối khác vẫn hiện.
- Kiểm tra tiêu chí B12 trên trình duyệt (mục 4) nếu có công cụ; không có thì ghi rõ trong nhật ký để người dùng tự xem.
- Hoàn tất: `[x]` B12 trong `05-ke-hoach.md`; nhật ký `B12d.md`.
- **Xóa `docs/ke-hoach-B11.md`** (theo yêu cầu). Vì `CLAUDE.md` và chú thích trong `src/index.css` đang trỏ tới mục 1 của file này, **chuyển mục 1 (định hướng giao diện, bảng token) sang `docs/06-giao-dien.md`** và sửa hai chỗ trỏ đó (cùng commit). `docs/ke-hoach-B12.md` cũng xóa khi xong B12 (giống `ke-hoach-B09b.md`).

---

## 4. Kiểm tra (mỗi phần)

```bash
docker compose exec frontend npm install recharts   # chỉ B12d
docker compose exec frontend npm run test
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
docker compose exec frontend npx vite build
docker compose exec backend pytest                  # backend không đổi, chạy lại cho chắc
grep -rn "dangerouslySetInnerHTML" frontend/src                                                 # rỗng
grep -rnE "(emerald|stone|slate|red|amber|sky|green|gray)-[0-9]" frontend/src --include=*.tsx   # rỗng
grep -rnE "rounded-(xl|lg|md)\b" frontend/src --include=*.tsx                                   # rỗng
grep -rnE "#[0-9a-fA-F]{3,6}\b" frontend/src --include=*.ts --include=*.tsx                     # rỗng: màu biểu đồ chỉ qua var(--color-*)
grep -rlE "from '(\.\./)*(admin|components/admin)/|from 'recharts'" frontend/src/pages frontend/src/components --include=*.tsx | grep -v components/admin   # rỗng: khu khách hàng không import code quản trị
grep -l "recharts" frontend/dist/assets/index-*.js   # rỗng (B12d, sau vite build): Recharts ở chunk riêng
```

**Tiêu chí B12 (trên `http://localhost:5173`, tài khoản admin từ `create_admin`, dữ liệu `books.sample.csv`):** thêm sách → tải ảnh bìa (thử cả file sai) → sửa giá, ẩn rồi hiện; thêm/sửa/xóa thể loại, tác giả, NXB (xóa mục còn sách → báo số sách); khách đặt đơn → admin xác nhận → giao → hoàn thành (chỉ thấy nút hợp lệ), hủy đơn khác qua hộp xác nhận; khóa rồi mở khóa khách (không có nút khóa chính mình); ẩn một đánh giá; bảng điều khiển hiện số liệu, "—" khi kỳ trước bằng 0. Xem từng trang ở khung 375px.

## File chính

- Sửa: `frontend/src/router.tsx`, `components/AdminLayout.tsx`, `admin/AdminHomePage.tsx`, `pages/OrderDetailPage.tsx` (tách thành phần), `test/setup.ts` (`ResizeObserver`), `package.json` (recharts), `src/index.css` (chỉ chú thích, có thể `@theme static`).
- Mới: `src/components/admin/*`, `src/admin/*Page.tsx` (sách, form sách, phân loại, đơn, chi tiết đơn, người dùng, đánh giá, bảng điều khiển), `src/api/admin/*.ts`, `src/types/admin.ts`, `src/hooks/{useListParams,useUnsavedChangesWarning}.ts`, `src/lib/chartTheme.ts`, test cạnh từng file.
- Tài liệu: `docs/ke-hoach-B12.md` (tạo rồi xóa cuối B12), `docs/05-ke-hoach.md`, `docs/nhat-ky/B12a.md`…`B12d.md`, `docs/06-giao-dien.md` (mới, từ mục 1 B11), `CLAUDE.md` (đường dẫn định hướng giao diện; bảng tài liệu thiết kế), xóa `docs/ke-hoach-B11.md`.
