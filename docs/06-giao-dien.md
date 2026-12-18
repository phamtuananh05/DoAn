# Định hướng giao diện

Định hướng giao diện chung cho khu khách hàng và khu quản trị (lập ở B11, dùng tiếp ở B12 và các bước sau). Token khai báo **duy nhất** trong `frontend/src/index.css`; file này giải thích ý nghĩa và cách dùng. Đổi giao diện thì sửa `index.css` và bảng token dưới đây cùng lúc.

## Phong cách và token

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

Ngoài màu: `--font-sans` (phông chữ), `--radius-card` (12px, thẻ và hộp), `--radius-control` (8px, nút và ô nhập). Các lệnh kiểm tra ở mục "Kiểm tra" cuối file bảo đảm `src/` (trừ `index.css`) không dùng tên bảng màu Tailwind, mã màu hay bo góc ngoài token.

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

## Gợi ý và tìm kiếm (B20)

**Khối gợi ý** (`src/components/recommendations/`):
- `BookShelf`: tiêu đề, câu mô tả nguồn, **kệ cuộn ngang** (scroll-snap, không thư viện; điện thoại thấy khoảng 2,5 thẻ, vuốt để xem tiếp; nút cuộn trái/phải từ `sm`); trạng thái tải (`BookCardSkeleton`), lỗi (`ErrorState` + "Thử lại"), rỗng (ẩn cả khối hoặc nội dung `empty`); prop `renderAction` đặt nút dưới từng thẻ (ví dụ "Thêm vào giỏ" ở giỏ hàng).
- `RecommendationSection`: tự tải qua bộ nhớ đệm phía client (`useRecommendations`), đủ ba trạng thái tải/lỗi/rỗng; `hideWhen` ẩn khối theo dữ liệu (ví dụ "Người đọc sách này cũng thích" chỉ hiện khi `source = 'cf'`); mỗi khối bọc `ErrorBoundary` riêng (`src/components/ui/ErrorBoundary.tsx`) nên lỗi API hay lỗi hiển thị của một khối không làm hỏng trang.
- Câu mô tả nguồn lấy từ `src/lib/recommendationSource.ts::describeSource` (`hybrid` "Dựa trên những sách bạn đã xem, mua và đánh giá", `cb`, `cf`, `preference`, `popularity`), không viết lại trong component.
- Bộ nhớ đệm phía client (`src/recommendations/cache.ts`): chỉ trong bộ nhớ (không `localStorage`), khóa theo người dùng + endpoint + tham số, giữ 60 giây; hai nhóm `user` (trang chủ, giỏ hàng, gợi ý ô tìm kiếm rỗng) và `shared` (bán chạy, đánh giá cao, sách tương tự, also-liked). Hành vi làm đổi gợi ý gọi `invalidateRecommendations('user')`; đặt hàng, hủy đơn, đổi người dùng gọi `invalidateRecommendations('all')` (khớp bảng xóa đệm `04-goi-y.md` mục 9.2). Chỉ khối thuộc nhóm bị xóa tự tải lại.

**Ô tìm kiếm** (`src/components/SearchBox.tsx`, hook `src/hooks/useSearchSuggestions.ts`; hai vị trí trong header máy tính và điện thoại):
- Bốn trạng thái theo `04-goi-y.md` mục 8: ô rỗng (tìm kiếm gần đây, từ khóa phổ biến, sách gợi ý), 1 ký tự ("Nhập thêm để tìm", không gọi API), từ 2 ký tự (sách, tác giả, thể loại; chờ **300 ms** sau lần gõ cuối, `AbortController` hủy request cũ), gửi tìm kiếm → trang `/search`.
- Combobox theo ARIA (`role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`), phím ↑ ↓ Enter Esc, đóng khi bấm ra ngoài. Bộ gõ đang ghép chữ (bộ gõ tiếng Việt, bàn phím điện thoại) thì bỏ qua Enter/↑/↓/Esc. Từ khóa chuẩn hóa NFC, bỏ và gộp khoảng trắng (`src/lib/searchPath.ts`), tối đa 100 ký tự.
- Hộp gợi ý toàn chiều ngang dưới header trên điện thoại, cuộn được khi dài; 429/lỗi mạng thì ẩn phần gợi ý, ô vẫn gửi được.

**Trang kết quả tìm kiếm** (`src/pages/SearchPage.tsx`, `/search?q=&category=&page=`):
- Tiêu đề "Kết quả tìm kiếm cho “…”", số kết quả, bộ lọc thể loại (`Select`), "Có phải bạn muốn tìm: **X**" (`Alert` loại `info`, liên kết giữ thể loại) khi server trả `did_you_mean`.
- Có kết quả: `BookGrid` + `Pagination` (20/trang), dưới là kệ "Có thể bạn cũng thích". Không có kết quả: `EmptyState` "Không tìm thấy sách phù hợp" rồi kệ dự phòng ("Sách có nội dung gần với từ khóa" hoặc "Sách bán chạy").
- Đường dẫn tới trang này luôn tạo bằng `searchPath`; `/books?q=` (liên kết cũ) tự chuyển sang `/search` (giữ `q`, `category`).

## Biểu đồ (khu quản trị)

- Dùng **Recharts**, chỉ trong khu quản trị (trang tải riêng bằng `React.lazy`, Recharts nằm trong chunk riêng, khu khách hàng không import).
- Màu biểu đồ lấy từ `src/lib/chartTheme.ts`, file này **chỉ chứa** chuỗi `var(--color-*)` (không có mã màu). Biểu đồ "Đơn theo trạng thái" dùng cùng màu với `OrderStatusBadge`.
- Mỗi biểu đồ nằm trong `ChartPanel` có nút chuyển **Biểu đồ / Bảng** (bảng số liệu đọc được bằng trình đọc màn hình); tiền trên trục rút gọn (`1,5tr`), trong bảng và tooltip dạng `86.000đ`.

## Thành phần khu quản trị

`src/components/admin/`: `DataTable` (bảng cuộn ngang trên điện thoại, trạng thái tải/rỗng/lỗi), `AdminPageHeader`, `FilterBar` (tìm dạng form, không gọi API mỗi lần gõ), `EntityPicker`, `CoverUploader`, `UnsavedChangesDialog`, `StatCard`, `ChartPanel`. Bộ lọc và trang nằm trên URL (`src/hooks/useListParams.ts`).

## Kiểm tra

Chạy sau mỗi bước có sửa giao diện, mọi lệnh phải cho kết quả rỗng:

```bash
grep -rn "dangerouslySetInnerHTML" frontend/src
grep -rnE "(emerald|stone|slate|red|amber|sky|green|gray)-[0-9]" frontend/src --include=*.tsx
grep -rnE "rounded-(xl|lg|md)\b" frontend/src --include=*.tsx
grep -rnE "#[0-9a-fA-F]{3,6}\b" frontend/src --include=*.ts --include=*.tsx
grep -rlE "from '(\.\./)*(admin|components/admin)/|from 'recharts'" frontend/src/pages frontend/src/components --include=*.tsx | grep -v components/admin
grep -l "recharts" frontend/dist/assets/index-*.js   # sau vite build: Recharts không nằm trong chunk vào
```

Xem từng trang ở khung 375px (điện thoại).
