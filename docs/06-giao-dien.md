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
