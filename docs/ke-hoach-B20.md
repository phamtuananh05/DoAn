# Kế hoạch B20 — Tích hợp gợi ý vào giao diện

> Sau khi duyệt: chép nguyên nội dung này vào `docs/ke-hoach-B20.md` (commit cùng B20a), xóa file đó ở bước con cuối (B20e).
> Thực hiện B20a; **xong B20a dừng lại báo cáo** trước khi sang B20b.

## Bối cảnh

Backend gợi ý đã đủ (B13–B19): `/api/recommendations/{home,popular,cart}`, `/api/books/{slug}/{similar,also-liked}`, `/api/search/suggestions`, `/api/search`. Frontend chưa dùng API nào trong số này: trang chủ chỉ có "Sách mới" (tạm từ B11), ô tìm kiếm là form đơn giản chuyển `/books?q=`. B20 đưa gợi ý lên giao diện để đạt tiêu chí: *đăng nhập bằng tài khoản mô phỏng thấy gợi ý khác khách vãng lai*.

Tài liệu: `05-ke-hoach.md` B20; `03-api.md` mục 4, 9 (và 1.6); `04-goi-y.md` mục 7, 8, 9.2; `06-giao-dien.md`; đề cương mục 4.2.

## 1. Đối chiếu đề cương mục 4.2 (khách vãng lai)

**(a) Chọn thể loại quan tâm để nhận gợi ý**
- Đã có (B10/B11): hộp `CategoryChooser` (modal lần truy cập đầu, `CustomerLayout`), lưu `localStorage` khóa `bookstore.preferredCategories` (`lib/guestStorage.ts::getGuestPreferences/setGuestPreferences`); chuyển vào tài khoản khi đăng ký (`preferred_category_ids`) và đăng nhập (`auth/afterLogin.ts::transferGuestPreferences`, BR13).
- Còn thiếu → B20:
  - Gửi `category_ids` từ `localStorage` tới `/api/recommendations/home` và `/api/search/suggestions` (q rỗng) — **chỉ khi `status === 'guest'`**; khách hàng không gửi (server bỏ qua), quản trị viên không gửi (`localStorage` là dữ liệu khách vãng lai) → nhận Popularity.
  - **Đã chốt:** thêm lối chọn lại. Khối "Dành cho bạn" của khách vãng lai có nút "Chọn thể loại" (chưa chọn) / "Đổi thể loại" (đã chọn), mở lại `CategoryChooser` với lựa chọn cũ đánh dấu sẵn. Hộp vẫn không tự hiện lại. Lưu xong thì khối "Dành cho bạn" tải lại. Cập nhật UC01 trong `01-yeu-cau.md`.

**(b) Thêm sách vào giỏ hàng** — **đã có đầy đủ**, không cần bước con riêng:
- Giỏ tạm `localStorage` `bookstore.guestCart` (`guestStorage.ts::addGuestCartItem...`), `CartProvider.addToCart` tự chọn giỏ khách/giỏ server, trang giỏ `GuestCart` đọc `GET /api/books?ids=`.
- Gộp khi đăng nhập: `afterLogin.ts::mergeGuestCart` → `POST /api/cart/merge`.
- B20 chỉ thêm khối gợi ý ở giỏ (B20c) dùng `book_ids` từ giỏ tạm.

## 2. Quyết định đã chốt với người dùng

1. Khách vãng lai mở lại được hộp chọn thể loại (mục 1a).
2. "Người đọc sách này cũng thích": **chỉ hiện khi `source = 'cf'`**; `cb`/`popularity` thì ẩn (tránh lặp khối "Sách tương tự").
3. Trang kết quả tìm kiếm mới **`/search?q=&category=&page=`**; `/books?q=…` tự chuyển sang `/search?q=…` (giữ `category`).
4. Khối gợi ý ở giỏ có nút **"Thêm vào giỏ"** (1 cuốn) trên từng thẻ.

Các lựa chọn tự quyết (ghi vào nhật ký):
- Trang chủ bỏ khối "Sách mới" tạm của B11, thay bằng 3 khối gợi ý (giữ lối tắt thể loại).
- Khối gợi ý dạng **kệ cuộn ngang** (`BookShelf`, scroll-snap, không thư viện); lưới kết quả tìm kiếm dùng `BookGrid` có sẵn.

## 3. Thiết kế dùng chung (B20a)

**Kiểu và API**
- `types/recommendation.ts`: `RecommendationSource = 'hybrid'|'cb'|'cf'|'preference'|'popularity'`, `RecommendationList { source; results: BookSummary[] }`.
- `types/search.ts`: `SearchEmptySuggestions`, `SearchTypingSuggestions`, `SearchResponse` (`Paginated<BookSummary>` + `did_you_mean`, `fallback`, `recommendations_source`, `recommendations`).
- `api/recommendations.ts`: `getHomeRecommendations(categoryIds?)`, `getPopular(type)`, `getSimilar(slug)`, `getAlsoLiked(slug)`, `getCartRecommendations(bookIds?)`.
- `api/search.ts`: `getSearchSuggestions(q, categoryIds, signal)`, `searchBooks({q, category, page}, signal?)` — nhận `AbortSignal` (Axios hỗ trợ sẵn; `apiClient` không cần sửa).

**Bộ nhớ đệm phía client** (`src/recommendations/cache.ts`)
- `Map` trong bộ nhớ (không `localStorage`), khóa = `userKey` (`user.id` hoặc `guest`) + endpoint + tham số; TTL 60 giây (hằng số trong file, không phải tham số thuật toán).
- Mỗi khóa có **nhóm**: `user` (phụ thuộc hành vi người dùng: `home`, `cart`, `suggestions` ô trống) hoặc `shared` (`popular`, `similar`, `also-liked`). Gợi ý khi đang gõ và `/api/search` không lưu cache.
- `invalidateRecommendations(scope: 'user' | 'all')`: `user` chỉ xóa khóa nhóm `user`; `all` xóa toàn bộ. Mỗi nhóm có `version` riêng; component đăng ký qua `useSyncExternalStore` theo nhóm của khóa nên **chỉ khối bị xóa** tự tải lại.
- Hook `useRecommendations(key, group, loader, { enabled })` bọc `useAsync` (giữ dữ liệu cũ khi tải lại, bỏ kết quả về muộn), đọc cache trước; `enabled: status !== 'loading'`.
- Gọi sau hành vi làm đổi gợi ý (khớp bảng xóa đệm `04-goi-y.md` 9.2):
  - **`'user'`**: xem chi tiết sách (sau khi `getBook` thành công — client không biết lượt xem đầu, xóa mỗi lần là an toàn), thêm giỏ thành công (`CartProvider.addToCart`), xóa dòng giỏ, yêu thích/bỏ yêu thích, tạo/sửa đánh giá (`ReviewSection` → `onReviewSaved`), đổi thể loại quan tâm (`AccountPage`, `CategoryChooser`).
  - **`'all'`** (sách đã mua bị loại ở mọi danh sách): đặt hàng thành công (`CheckoutPage`), hủy đơn (`OrdersPage`/`OrderDetailPage`), đổi người dùng (đăng nhập/đăng xuất/hết phiên: `AuthProvider`).

**Thành phần**
- `components/recommendations/BookShelf.tsx`: tiêu đề + mô tả nguồn, kệ cuộn ngang (thẻ `BookCard`, rộng ~40% ở 375px), skeleton `BookCardSkeleton`, lỗi gọn kèm "Thử lại", rỗng → ẩn khối hoặc `EmptyState` gọn; prop `renderAction` (nút "Thêm vào giỏ").
- `components/recommendations/RecommendationSection.tsx`: tự gọi loader qua `useRecommendations`, bọc **ErrorBoundary** riêng (`components/ui/ErrorBoundary.tsx`) → lỗi API hay lỗi render của một khối không làm hỏng trang.
- `lib/recommendationSource.ts`: ánh xạ `source` → mô tả tiếng Việt, ví dụ
  - `hybrid` "Dựa trên sách bạn đã xem, mua và đánh giá"; `cb` "Dựa trên nội dung những sách bạn quan tâm"; `cf` "Từ những độc giả có cùng sở thích"; `preference` "Theo thể loại bạn quan tâm"; `popularity` "Sách bán chạy và được đánh giá cao".
- Chỉ dùng token màu/bo góc; không `dangerouslySetInnerHTML`.

## 4. Các bước con (mỗi bước: test → toàn bộ test đạt → nhật ký `docs/nhat-ky/B20x.md` → commit `B20x: …`)

### B20a — Nền tảng gợi ý ✅ (nhật ký `nhat-ky/B20a.md`)
Kiểu, API, cache + `useRecommendations`, `BookShelf`, `RecommendationSection`, `ErrorBoundary`, `recommendationSource`, nối `invalidateRecommendations` vào các hành vi ở mục 3. Lưu `docs/ke-hoach-B20.md`.
*Test:* cache trả dữ liệu đã có trong TTL; khóa khác nhau theo người dùng; `invalidate('user')` làm khối nhóm `user` đang hiển thị gọi lại API nhưng khối "Bán chạy"/"Sách tương tự" (nhóm `shared`) **không** gọi lại; `invalidate('all')` (đặt hàng) thì cả hai nhóm gọi lại; `RecommendationSection` đủ 3 trạng thái tải/lỗi (nút Thử lại)/rỗng; lỗi một khối không làm mất nội dung trang.

### B20b — Trang chủ ✅ (nhật ký `nhat-ky/B20b.md`)
- "Dành cho bạn" (`/home`, 12 sách, mô tả theo `source`; khách vãng lai gửi `category_ids`), "Bán chạy" (`popular?type=bestseller`), "Đánh giá cao" (`popular?type=top_rated`). Bỏ "Sách mới".
- Liên kết "Chọn/Đổi thể loại quan tâm" cho khách vãng lai: tách `CategoryChooser` thành phần hộp dùng lại được + trạng thái mở (context nhỏ hoặc prop), đánh dấu sẵn lựa chọn cũ; lưu → `invalidateRecommendations('user')` (theo mục 3).
- Cập nhật UC01 (`01-yeu-cau.md`).
*Test:* khách vãng lai gửi `category_ids` từ `localStorage`, khách hàng không gửi; tiêu đề/mô tả đúng `source`; một khối lỗi thì hai khối còn lại vẫn hiện; đổi thể loại thì "Dành cho bạn" gọi lại API với id mới.

### B20c — Chi tiết sách và giỏ hàng ✅ (nhật ký `nhat-ky/B20c.md`)
- Chi tiết sách: hai khối tách biệt dưới "Giới thiệu sách"/trên đánh giá: "Sách tương tự" (`/similar`; `source = popularity` thì tiêu đề "Sách bán chạy"), "Người đọc sách này cũng thích" (`/also-liked`, **chỉ hiện khi `source = 'cf'`**). Chỉ gắn khi chi tiết sách tải xong (sách 404 không gọi); hai khối tải song song với nhau, không chặn phần chi tiết.
- Giỏ hàng: "Có thể bạn cần thêm" (`/recommendations/cart`, 6 sách) dưới giỏ, cả khi giỏ rỗng (Popularity). Khách vãng lai gửi `book_ids` từ giỏ tạm; khách hàng không gửi. Khóa cache gồm tập id trong giỏ → đổi giỏ thì tải lại. Nút "Thêm vào giỏ" (1 cuốn) qua `useCart().addToCart`, thành công thì tải lại giỏ + khối gợi ý; quản trị viên không thấy khối (`AdminShoppingNotice`).
*Test:* hai khối gọi đúng API; also-liked `cb` thì ẩn; khách vãng lai gửi `book_ids` đúng giỏ; bấm "Thêm vào giỏ" thì sách vào giỏ và gợi ý được tải lại; khối gợi ý lỗi trang giỏ vẫn dùng được.

### B20d — Ô tìm kiếm 4 trạng thái ✅ (nhật ký `nhat-ky/B20d.md`)
*Chốt khi làm:* đường dẫn tìm kiếm đi qua `lib/searchPath.ts::searchPath` (tạm `/books?q=` vì `/search` chưa có); khách hàng gửi tìm kiếm thì xóa riêng khóa gợi ý ô rỗng (`forgetCachedRecommendations`); bỏ qua Enter/↑/↓/Esc khi bộ gõ đang ghép chữ; từ khóa chuẩn hóa NFC (cả lịch sử khách vãng lai).
Viết lại `components/SearchBox.tsx` (hai bản desktop/mobile trong `CustomerLayout` giữ nguyên vị trí) + hook `hooks/useSearchSuggestions.ts`.
- **Trạng thái 1** (focus, ô rỗng): gọi `suggestions?q=` ngay (khách vãng lai kèm `category_ids`). Hiện "Tìm kiếm gần đây" (khách vãng lai: `getSearchHistory()` 5 mục đầu + nút "Xóa lịch sử"; khách hàng: `recent_keywords`; quản trị viên: không có), "Từ khóa phổ biến" (8), "Gợi ý cho bạn" (4 sách + mô tả theo `recommended_source`).
- **1 ký tự:** không gọi API, gợi ý "Nhập thêm để tìm".
- **Trạng thái 2** (≥ 2 ký tự): chờ **300 ms** sau lần gõ cuối; **AbortController hủy request cũ** khi gõ tiếp hoặc đóng; kết quả về muộn bị bỏ. Hiện tối đa 5 sách (→ trang chi tiết), 3 tác giả (→ `/books?author=id`), 3 thể loại (→ `/books?category=slug`), dòng "Tìm “…”" (→ `/search`).
- Gửi form/Enter/chọn từ khóa → `/search?q=…`; khách vãng lai `addSearchHistory()` (khách hàng, quản trị viên không ghi `localStorage`). `q` chuẩn hóa (trim, gộp khoảng trắng), `maxLength=100`.
- ARIA combobox (`role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`), phím ↑ ↓ Enter Esc, đóng khi click ngoài; 429/lỗi mạng → ẩn phần gợi ý, ô vẫn gửi được. Hộp thả xuống full-width trên 375px.
*Test (tiêu chí 05-ke-hoach):* không gọi API trước 300 ms, gọi đúng 1 lần sau 300 ms (fake timers); gõ tiếp thì request trước có `signal.aborted`; đúng trạng thái theo độ dài (0 → suggestions rỗng, 1 → không gọi, ≥ 2 → gọi với q); khách vãng lai lưu lịch sử khi tìm, khách hàng không lưu và hiện `recent_keywords` từ server; khách vãng lai gửi `category_ids`.

### B20e — Trang kết quả tìm kiếm, hoàn thiện
- `pages/SearchPage.tsx` tại `/search`: đọc `q`, `category`, `page` từ URL; thiếu `q` → chuyển `/books`. Tiêu đề "Kết quả tìm kiếm cho “…”", số kết quả, `Select` lọc thể loại, `BookGrid` + `Pagination` (20/trang).
  - `did_you_mean` (cả khi có và không có kết quả): "Có phải bạn muốn tìm: **X**" là liên kết `/search?q=X` (giữ `category`).
  - **Trạng thái 4**: `EmptyState` "Không tìm thấy sách phù hợp" + khối `fallback` (`cb` → "Sách có nội dung gần với từ khóa", `popularity` → "Sách bán chạy").
  - **Trạng thái 3**: khối "Có thể bạn cũng thích" (`recommendations`, mô tả theo `recommendations_source`), rỗng thì ẩn.
  - 400 `VALIDATION_ERROR`/429 hiện `ErrorState` với `message` server.
- Đổi `lib/searchPath.ts` (`searchPath`, `keywordFromLocation`) sang `/search` (ô tìm kiếm B20d đã dùng hai hàm này).
- Router thêm `search`; `BooksPage` có `q` thì `<Navigate replace>` sang `/search` (giữ `q`, `category`). Sửa chú thích B11 ở `SearchBox`/`BooksPage`.
- Cập nhật tài liệu: `06-giao-dien.md` (BookShelf, RecommendationSection, ErrorBoundary, ô tìm kiếm), `03-api.md` dòng `q` (giao diện không còn dùng `/books?q=`), `CLAUDE.md` nếu cần; đánh dấu `[x]` B20 trong `05-ke-hoach.md` (ghi chú chia B20a–e); xóa `docs/ke-hoach-B20.md`.
*Test:* `did_you_mean` bấm được và gọi lại `/api/search` với từ khóa mới; trạng thái 4 hiện fallback đúng tiêu đề; trạng thái 3 có "Có thể bạn cũng thích"; `/books?q=x` chuyển `/search?q=x`.

## 5. Kiểm tra (mỗi bước con và cuối B20)

```bash
docker compose exec frontend npm run test
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
docker compose exec backend pytest          # backend không đổi, chạy để chắc chắn
# Kiểm tra giao diện (06-giao-dien.md): các lệnh grep phải rỗng
grep -rn "dangerouslySetInnerHTML" frontend/src
grep -rnE "(emerald|stone|slate|red|amber|sky|green|gray)-[0-9]" frontend/src --include=*.tsx
grep -rnE "rounded-(xl|lg|md)\b" frontend/src --include=*.tsx
grep -rnE "#[0-9a-fA-F]{3,6}\b" frontend/src --include=*.ts --include=*.tsx
grep -rn "localStorage" frontend/src --include=*.ts --include=*.tsx | grep -v guestStorage   # chỉ guestStorage dùng localStorage, không có token
```

Kiểm tra thủ công (B20e): chỉ chạy `generate_simulated_data` nếu chưa có dữ liệu mô phỏng (hiện **đã có**); chạy `train_recommender --model all`; so sánh trang chủ khách vãng lai (`source` preference/popularity) với tài khoản mô phỏng (`hybrid`/`cb`); xem vài sách rồi quay lại trang chủ thấy "Dành cho bạn" đổi; thêm giỏ thì gợi ý giỏ đổi; gõ "dac nhan tam", "harri poter" (did_you_mean), từ khóa vô nghĩa (fallback); xem mọi trang ở khung 375px.

## 6. File chính

- Mới: `src/types/{recommendation,search}.ts`, `src/api/{recommendations,search}.ts`, `src/recommendations/cache.ts`, `src/hooks/{useRecommendations,useSearchSuggestions}.ts`, `src/components/recommendations/{BookShelf,RecommendationSection}.tsx`, `src/components/ui/ErrorBoundary.tsx`, `src/lib/recommendationSource.ts`, `src/pages/SearchPage.tsx` + test tương ứng.
- Sửa: `HomePage.tsx`, `BookDetailPage.tsx`, `CartPage.tsx`, `SearchBox.tsx`, `CategoryChooser.tsx`, `CustomerLayout.tsx`, `BooksPage.tsx`, `router.tsx`, `CartProvider.tsx`, `AuthProvider.tsx`, `CheckoutPage.tsx`, `OrdersPage.tsx`/`OrderDetailPage.tsx`, `AccountPage.tsx`, `ReviewSection.tsx`; tài liệu `01`, `03`, `05`, `06`.
- Dùng lại: `useAsync`, `BookCard`/`BookCardSkeleton`, `BookGrid`, `EmptyState`/`ErrorState`/`Skeleton`, `Pagination`, `guestStorage` (lịch sử, thể loại, giỏ), `useCart().addToCart`, `test/utils.tsx` (`renderApp`, `makeBook`, `paginated`).
