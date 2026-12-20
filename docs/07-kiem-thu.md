# Tài liệu kiểm thử

Tài liệu kiểm thử của B22, dùng cho Chương 3 (mục 3.3, 3.4). Gồm kịch bản kiểm thử chức năng theo Use Case, kết quả kiểm thử tự động, kiểm thử đồng thời, bảo mật, hiệu năng, giao diện, kiểm thử gợi ý, và bảng đối chiếu 6 tiêu chí đánh giá ở mục 8 đề cương.

Quy ước trạng thái: **Đạt**, **Không đạt**, **Chờ kiểm tra** (kịch bản chạy tay trên trình duyệt, người thực hiện điền cột *Kết quả thực tế* và *Trạng thái*).

## 1. Môi trường và dữ liệu kiểm thử

| Hạng mục | Giá trị |
|---|---|
| Môi trường | Docker Compose phát triển (`docker-compose.yml`): `backend` (Django `runserver`), `frontend` (Vite), `db` (PostgreSQL 16), `redis`, `celery_worker`, `celery_beat` |
| Mã nguồn | Commit `07a3de8` (B21d) cộng thay đổi của B22 (không sửa mã ứng dụng) |
| Ngày đo | 18/12/2026 |
| Sách | 161 đầu sách, đều đang bán (`data/books.csv`) |
| Người dùng | 1 quản trị viên; 301 khách hàng (300 người dùng mô phỏng `sim001`–`sim300@sim.local`, sinh bằng `generate_simulated_data --users 300 --seed 42`) |
| Hành vi, đơn hàng | 25.601 dòng `user_interactions`; 1.248 đơn mô phỏng (đều `completed`) |
| Mô hình gợi ý đang dùng | TF-IDF run 25, SVD run 28 (`model_training_runs`, đều `success`) |
| Trình duyệt | Chrome hoặc Edge bản mới, DevTools; frontend tại `http://localhost:5173` |

### 1.1. Tài khoản dùng khi kiểm thử trên trình duyệt

Không ghi mật khẩu trong tài liệu; mật khẩu lấy từ file `.env`.

| Vai trò | Tài khoản | Mật khẩu | Cách có tài khoản |
|---|---|---|---|
| Khách vãng lai | (không đăng nhập) | | Cửa sổ ẩn danh, `localStorage` trống |
| Khách hàng mới | `khachthu@example.com` (giá trị `DEMO_CUSTOMER_EMAIL`) | Đặt khi đăng ký; nên dùng giá trị `DEMO_CUSTOMER_PASSWORD` để khớp B23 | Tự đăng ký ở kịch bản KB-UC07-01, dùng tiếp cho các kịch bản khách hàng |
| Khách hàng có lịch sử (Hybrid) | `sim001@sim.local` | `SIMULATED_USER_PASSWORD` | Người dùng mô phỏng, có trong mô hình SVD |
| Quản trị viên | Giá trị `ADMIN_EMAIL` (mặc định `admin@bookstore.local`) | `ADMIN_PASSWORD` | `python manage.py create_admin` |

**Thứ tự chạy gợi ý:** UC01–UC06 (khách vãng lai) → UC07, UC08 (đăng ký `khachthu`, gộp giỏ) → UC09–UC14 → quản trị viên chuyển đơn của `khachthu` sang `completed` (KB-UC22-01) → UC15 → UC16 → UC17–UC26 → UC27, UC28 → UC23 (khóa tài khoản, chạy cuối vì làm mất phiên của `khachthu`).

## 2. Kịch bản kiểm thử chức năng theo Use Case

Mỗi Use Case có ít nhất một kịch bản luồng chính và các kịch bản cho quy tắc nghiệp vụ (BR) quan trọng. Cột *Test tự động* ghi test cùng nội dung (mục 3.3). Cột *Kết quả thực tế* và *Trạng thái* để trống cho người thực hiện điền.

### 2.1. Khách vãng lai (UC01–UC08)

| Mã KB | UC | Vai trò | Tiền điều kiện | Các bước | Dữ liệu | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| KB-UC01-01 | UC01 | Khách vãng lai | Cửa sổ ẩn danh, lần đầu vào trang | 1. Mở `/`<br>2. Hộp chọn thể loại hiện ra, chọn 2 thể loại, bấm lưu | Trinh thám, Kinh tế | Hộp đóng; khối *"Dành cho bạn"* gồm sách thuộc 2 thể loại đã chọn (`source = preference`); `localStorage` có thể loại đã chọn | | |
| KB-UC01-02 | UC01 | Khách vãng lai | Cửa sổ ẩn danh mới | 1. Mở `/`<br>2. Bấm *Bỏ qua* | | Hộp đóng, không hiện lại khi tải lại trang; *"Dành cho bạn"* là sách bán chạy/đánh giá cao (`source = popularity`) (BR16) | | |
| KB-UC01-03 | UC01 | Khách vãng lai | Đã làm KB-UC01-02 | Từ khối *"Dành cho bạn"* bấm đổi thể loại, chọn 1 thể loại | Kỹ năng sống | Danh sách đổi theo thể loại mới ngay, không cần tải lại | | |
| KB-UC02-01 | UC02 | Khách vãng lai | | 1. Mở `/books`<br>2. Lọc thể loại, khoảng giá | Văn học nước ngoài; 50.000–150.000đ | Chỉ hiện sách đúng thể loại và giá nằm trong khoảng; có phân trang; bộ lọc giữ trên URL | | |
| KB-UC02-02 | UC02 | Khách vãng lai | | Lần lượt sắp xếp theo mới nhất, giá tăng, giá giảm, bán chạy | | Thứ tự đúng tiêu chí đã chọn | | |
| KB-UC02-03 | UC02 | Khách vãng lai | Một sách đã bị ẩn (KB-UC18-03) | Tìm sách đó trong `/books` | Sách vừa ẩn | Không thấy sách bị ẩn (BR12) | | |
| KB-UC03-01 | UC03 | Khách vãng lai | | Bấm vào ô tìm kiếm, chưa gõ (trạng thái 1) | | Hiện từ khóa phổ biến, lịch sử tìm kiếm trên trình duyệt, sách gợi ý | | |
| KB-UC03-02 | UC03 | Khách vãng lai | | Gõ từ khóa không dấu (trạng thái 2) | `nha gia kim` | Gợi ý hiện gần như tức thì, có *Nhà Giả Kim* (tìm không dấu) | | |
| KB-UC03-03 | UC03 | Khách vãng lai | | Gõ từ khóa, nhấn Enter (trạng thái 3) | `higashino` | Trang `/search` liệt kê sách của Higashino Keigo; từ khóa được thêm vào lịch sử trên trình duyệt (BR14) | | |
| KB-UC03-04 | UC03 | Khách vãng lai | | Tìm từ khóa không có kết quả (trạng thái 4) | `xyzxyz` | Báo không có kết quả và hiện sách gợi ý thay thế (danh sách không rỗng) | | |
| KB-UC04-01 | UC04 | Khách vãng lai | | Mở chi tiết một sách | *Phía Sau Nghi Can X* | Hiện thông tin sách, giá dạng `86.000đ`, đánh giá; khối *"Sách tương tự"* và *"Người đọc sách này cũng thích"* có sách, không gồm chính sách đang xem | | |
| KB-UC04-02 | UC04 | Khách vãng lai | Một sách đã bị ẩn | Mở trực tiếp URL `/books/{slug}` của sách đó | | Trang *Không tìm thấy trang* (404) (BR12) | | |
| KB-UC05-01 | UC05 | Khách vãng lai | | 1. Thêm 2 sách vào giỏ<br>2. Mở `/cart`, tăng số lượng một sách, xóa sách còn lại | | Huy hiệu giỏ cập nhật; tạm tính đúng; tải lại trang giỏ vẫn còn (lưu trên trình duyệt, BR03) | | |
| KB-UC05-02 | UC05 | Khách vãng lai | Sách có tồn kho nhỏ | Tăng số lượng vượt tồn kho | Số lượng = tồn kho + 1 | Không cho vượt tồn kho, có thông báo (BR04) | | |
| KB-UC05-03 | UC05 | Khách vãng lai | Sách hết hàng (đặt tồn kho = 0 ở KB-UC18-02) | Mở chi tiết sách hết hàng | | Nút thêm giỏ bị vô hiệu, hiện *Hết hàng* (BR04) | | |
| KB-UC06-01 | UC06 | Khách vãng lai | Giỏ có 2 sách | 1. Xem trang chủ: khối bán chạy, đánh giá cao<br>2. Mở `/cart`: khối *"Có thể bạn cần thêm"* | | Các khối gợi ý đều có sách; gợi ý ở giỏ không chứa sách đang có trong giỏ (BR15) | | |
| KB-UC07-01 | UC07 | Khách vãng lai | Đã chọn thể loại ở KB-UC01-01; giỏ có sách | Mở `/register`, nhập họ tên, email, mật khẩu, đăng ký | `khachthu@example.com` | Tạo tài khoản, tự đăng nhập; thể loại quan tâm được chuyển vào tài khoản (BR13); giỏ được gộp (BR03) | | |
| KB-UC07-02 | UC07 | Khách vãng lai | Đã có `khachthu@example.com` | Đăng ký lại cùng email, đổi chữ hoa | `KhachThu@Example.com` | Báo email đã được sử dụng (`EMAIL_EXISTS`, BR01) | | |
| KB-UC07-03 | UC07 | Khách vãng lai | | Đăng ký với mật khẩu ngắn | `123` | Báo lỗi mật khẩu bằng tiếng Việt, không tạo tài khoản | | |
| KB-UC08-01 | UC08 | Khách vãng lai | Có tài khoản `khachthu`; cửa sổ ẩn danh mới; giỏ khách có 1 sách | Đăng nhập | `khachthu@example.com` | Vào trang trước đó; sách trong giỏ khách được gộp vào giỏ tài khoản (BR03); tải lại trang vẫn đăng nhập | | |
| KB-UC08-02 | UC08 | Khách vãng lai | | Đăng nhập sai mật khẩu | | Báo sai email hoặc mật khẩu (`INVALID_CREDENTIALS`), không lộ email có tồn tại hay không | | |

### 2.2. Khách hàng (UC09–UC16)

| Mã KB | UC | Vai trò | Tiền điều kiện | Các bước | Dữ liệu | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| KB-UC09-01 | UC09 | Khách hàng | Đăng nhập `khachthu` | Bấm *Đăng xuất*, sau đó tải lại trang | | Về trạng thái khách vãng lai; tải lại không khôi phục phiên; cookie refresh bị xóa | | |
| KB-UC10-01 | UC10 | Khách hàng | Đăng nhập `khachthu` | Mở `/account`, sửa họ tên, số điện thoại, địa chỉ, lưu | SĐT `0912345678`, địa chỉ bất kỳ | Báo lưu thành công; tải lại vẫn giữ; trang đặt hàng tự điền thông tin này | | |
| KB-UC10-02 | UC10 | Khách hàng | Đăng nhập `khachthu` | Đổi mật khẩu với mật khẩu hiện tại sai | | Báo mật khẩu hiện tại không đúng (`WRONG_PASSWORD`) | | |
| KB-UC10-03 | UC10 | Khách hàng | Đăng nhập `khachthu` | Đổi mật khẩu đúng, đăng xuất, đăng nhập bằng mật khẩu mới | | Đổi thành công; mật khẩu cũ không đăng nhập được | | |
| KB-UC11-01 | UC11 | Khách hàng | Đăng nhập `khachthu`, chưa có tương tác | Đổi thể loại quan tâm ở `/account` (hoặc khối *"Dành cho bạn"*) | Thêm *Tâm lý học* | Lưu vào tài khoản; *"Dành cho bạn"* đổi theo thể loại mới | | |
| KB-UC12-01 | UC12 | Khách hàng | Đăng nhập `khachthu` | 1. Bấm *Yêu thích* ở 2 sách<br>2. Mở `/wishlist`, bỏ yêu thích 1 sách | | Danh sách yêu thích có đúng các sách; bỏ yêu thích thì sách biến mất | | |
| KB-UC12-02 | UC12 | Khách vãng lai | Chưa đăng nhập | Bấm *Yêu thích* ở trang chi tiết sách | | Chuyển đến trang đăng nhập; đăng nhập xong quay lại sách (BR10) | | |
| KB-UC13-01 | UC13 | Khách vãng lai | Giỏ có sách | Ở `/cart` bấm *Đặt hàng* | | Chuyển đến trang đăng nhập (BR05) | | |
| KB-UC13-02 | UC13 | Khách hàng | Đăng nhập `khachthu`, giỏ có 2 sách; ghi lại tồn kho 2 sách ở trang quản trị | 1. `/checkout`: kiểm tra thông tin nhận hàng, phí vận chuyển<br>2. Bấm *Đặt hàng* | | Chỉ có phương thức COD (BR06); phí vận chuyển theo cấu hình; đặt thành công, có mã đơn; giỏ trống; tồn kho mỗi sách giảm đúng số lượng (BR07) | | |
| KB-UC13-03 | UC13 | Khách hàng | Đã đặt đơn ở KB-UC13-02 | Quản trị viên đổi giá một sách trong đơn; khách hàng mở lại chi tiết đơn | Giá mới khác giá cũ | Đơn vẫn hiện giá lúc đặt (BR08) | | |
| KB-UC13-04 | UC13 | Khách hàng | Giỏ có sách; quản trị viên giảm tồn kho sách đó xuống dưới số lượng trong giỏ | Bấm *Đặt hàng* | | Báo không đủ hàng (`OUT_OF_STOCK`), không tạo đơn | | |
| KB-UC14-01 | UC14 | Khách hàng | Có đơn `pending` | Mở `/orders`, mở chi tiết đơn | | Danh sách đơn, trạng thái *Chờ xác nhận*, chi tiết đúng sách, số lượng, tổng tiền | | |
| KB-UC14-02 | UC14 | Khách hàng | Đơn `pending`; ghi lại tồn kho | Bấm *Hủy đơn*, xác nhận | | Đơn chuyển *Đã hủy*; tồn kho được hoàn lại (BR07) | | |
| KB-UC14-03 | UC14 | Khách hàng | Đơn đã được quản trị viên xác nhận (`confirmed`) | Mở chi tiết đơn | | Không có nút *Hủy đơn* (BR09) | | |
| KB-UC15-01 | UC15 | Khách hàng | Đơn của `khachthu` đã `completed` (KB-UC22-01) | Ở chi tiết đơn bấm *Đánh giá*, chấm 4 sao, nhập nhận xét, gửi | | Đánh giá hiện ở trang sách; điểm trung bình cập nhật | | |
| KB-UC15-02 | UC15 | Khách hàng | Đã đánh giá ở KB-UC15-01 | Sửa đánh giá thành 5 sao | | Cập nhật, không tạo đánh giá thứ hai (BR11) | | |
| KB-UC15-03 | UC15 | Khách hàng | Sách chưa từng mua | Mở trang sách | | Không có ô đánh giá (hoặc báo chỉ đánh giá sách đã mua) (BR11) | | |
| KB-UC16-01 | UC16 | Khách hàng | Đăng nhập `sim001` | Mở trang chủ | | *"Dành cho bạn"* có 12 sách, không gồm sách đã mua; `source = hybrid` (xem ở tab Network) | | |
| KB-UC16-02 | UC16 | Khách hàng | Đăng nhập `khachthu` | Thực hiện kịch bản KB-GY-01 (mục 8.2) | | Gợi ý thay đổi theo hành vi | | |

### 2.3. Quản trị viên (UC17–UC26)

| Mã KB | UC | Vai trò | Tiền điều kiện | Các bước | Dữ liệu | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| KB-UC17-01 | UC17 | Quản trị viên | | Đăng nhập bằng tài khoản quản trị | `ADMIN_EMAIL` | Vào `/admin`, thấy trang tổng quan | | |
| KB-UC17-02 | UC17 | Khách hàng | Đăng nhập `khachthu` | Mở trực tiếp `/admin` | | Không vào được trang quản trị (403 ở API, giao diện báo không có quyền hoặc chuyển trang) | | |
| KB-UC18-01 | UC18 | Quản trị viên | | `/admin/books/new`: nhập thông tin, chọn tác giả, thể loại, tải ảnh bìa, lưu | Sách thử, ảnh JPG | Sách hiện ở `/books` phía khách hàng, có ảnh bìa | | |
| KB-UC18-02 | UC18 | Quản trị viên | Có sách thử | Sửa giá, tồn kho = 0 | | Phía khách: giá mới; sách hiện *Hết hàng* | | |
| KB-UC18-03 | UC18 | Quản trị viên | Có sách thử | Ẩn sách | | Không thấy ở phía khách hàng, không xuất hiện trong gợi ý; không có nút xóa sách (BR12) | | |
| KB-UC18-04 | UC18 | Quản trị viên | | Tải ảnh bìa không phải ảnh | File `.txt` đổi đuôi `.jpg` | Báo lỗi file không hợp lệ (`INVALID_FILE`) | | |
| KB-UC19-01 | UC19 | Quản trị viên | | `/admin/categories`: thêm, sửa tên, xóa một thể loại chưa dùng | Thể loại thử | Thêm, sửa, xóa thành công | | |
| KB-UC19-02 | UC19 | Quản trị viên | | Xóa thể loại đang có sách | Trinh thám | Báo không xóa được (`IN_USE`) | | |
| KB-UC20-01 | UC20 | Quản trị viên | | `/admin/authors`: thêm, sửa, xóa tác giả chưa dùng; xóa tác giả đang có sách | | Như UC19 | | |
| KB-UC21-01 | UC21 | Quản trị viên | | `/admin/publishers`: thêm, sửa, xóa nhà xuất bản chưa dùng; xóa nhà xuất bản đang có sách | | Như UC19 | | |
| KB-UC22-01 | UC22 | Quản trị viên | Có đơn `pending` của `khachthu` | Chuyển lần lượt *Đã xác nhận* → *Đang giao* → *Hoàn thành* | | Mỗi lần chuyển cập nhật trạng thái; khách hàng thấy trạng thái mới | | |
| KB-UC22-02 | UC22 | Quản trị viên | Có đơn `confirmed`; ghi lại tồn kho | Hủy đơn | | Đơn *Đã hủy*, tồn kho hoàn lại | | |
| KB-UC22-03 | UC22 | Quản trị viên | Đơn `shipping` | Tìm cách hủy hoặc quay lại *Chờ xác nhận* | | Không có thao tác đó (API trả `INVALID_STATUS_TRANSITION`) | | |
| KB-UC23-01 | UC23 | Quản trị viên | `khachthu` đang đăng nhập ở cửa sổ khác | Khóa `khachthu`; ở cửa sổ khách hàng thao tác tiếp | | Cửa sổ khách hàng bị đăng xuất, báo tài khoản bị khóa; đăng nhập lại bị từ chối (BR02) | | |
| KB-UC23-02 | UC23 | Quản trị viên | `khachthu` đang bị khóa | Mở khóa, khách hàng đăng nhập lại | | Đăng nhập được | | |
| KB-UC23-03 | UC23 | Quản trị viên | | Tìm cách khóa chính mình | | Không cho phép (`CANNOT_LOCK_SELF`) | | |
| KB-UC24-01 | UC24 | Quản trị viên | Có đánh giá ở KB-UC15-01 | `/admin/reviews`: ẩn đánh giá | | Đánh giá không còn ở trang sách; điểm trung bình, số đánh giá tính lại | | |
| KB-UC25-01 | UC25 | Quản trị viên | | `/admin/recommender`: xem trạng thái, bấm *Huấn luyện lại ngay* (tất cả) | | Có 2 lần chạy mới (TF-IDF, SVD) chuyển *Đang chạy* → *Thành công*; mô hình đang dùng đổi sang lần mới | | |
| KB-UC25-02 | UC25 | Quản trị viên | Một lần huấn luyện đang chạy | Bấm huấn luyện lại lần nữa | | Báo đang huấn luyện (`TRAINING_RUNNING`), không tạo lần chạy trùng | | |
| KB-UC26-01 | UC26 | Quản trị viên | Có đơn mô phỏng | `/admin`: đổi khoảng thời gian, đổi nhóm theo ngày/tháng | 30 ngày gần nhất; 12 tháng | Biểu đồ doanh thu (chỉ đơn hoàn thành), sách bán chạy, số đơn theo 5 trạng thái hiển thị đúng | | |

### 2.4. Hệ thống (UC27, UC28)

Tác nhân *Hệ thống* không có giao diện riêng. Kiểm tra bằng test tự động (đã đạt, mục 3) và quan sát bằng trang quản trị *Mô hình gợi ý* (`/admin/recommender`) hoặc `psql` qua `docker compose exec`:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

| Mã KB | UC | Vai trò | Tiền điều kiện | Các bước | Dữ liệu | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| KB-UC27-01 | UC27 | Hệ thống | Đăng nhập `khachthu` | 1. Xem một sách, yêu thích, thêm giỏ<br>2. `SELECT interaction_type, score FROM user_interactions WHERE user_id = <id> ORDER BY id DESC LIMIT 5;` | | Có các dòng `view` (1), `wishlist` (3), `cart` (3); xem lại sách trong 30 phút không thêm dòng `view` | | |
| KB-UC27-02 | UC27 | Hệ thống | Đăng nhập quản trị viên | Xem một sách ở phía khách hàng, kiểm tra như trên với id quản trị viên | | Không có dòng nào (BR14) | | |
| KB-UC28-01 | UC28 | Hệ thống | Quản trị viên | Sửa mô tả một sách, chờ khoảng 5 phút, xem `/admin/recommender` | | Có lần chạy TF-IDF mới với nguồn *Sách thay đổi* (`data_change`), thành công | | |
| KB-UC28-02 | UC28 | Hệ thống | | Xem lịch Celery Beat: `docker compose logs celery_beat`; xem `/admin/recommender` sáng hôm sau | | Lịch chạy 02:00 hằng ngày; có lần chạy nguồn *Định kỳ* (`schedule`) | | |

Kết quả từ test tự động cho UC27, UC28: **Đạt** (`interactions/tests/test_services.py`, `catalog/tests/test_book_detail_api.py::test_admin_view_not_recorded`, `recommendations/tests/test_training.py`: gộp thay đổi sách trong 5 phút, lịch 02:00, giữ mô hình cũ khi huấn luyện lỗi).

## 3. Kiểm thử tự động

### 3.1. Cách chạy

```bash
docker compose exec backend pytest                                                  # toàn bộ test backend
docker compose exec backend pytest --cov --cov-report=term-missing:skip-covered     # kèm độ bao phủ
docker compose exec frontend npm run test                                           # toàn bộ test frontend
docker compose exec frontend npm run test:coverage                                  # kèm độ bao phủ
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
```

Độ bao phủ backend đo theo câu lệnh bằng `pytest-cov`, không tính `migrations/`, `tests/`, `conftest.py`, `manage.py`, `config/asgi.py`, `config/wsgi.py` (`backend/pyproject.toml`). Độ bao phủ frontend đo bằng `@vitest/coverage-v8` trên `src/**`, không tính `src/test/` (tiện ích test).

### 3.2. Kết quả

**Backend:** **1.461 test đạt**, 0 lỗi, 0 bỏ qua, 0 `xfail` (7 phút 20 giây khi bật đo bao phủ; đo lại ở B23, B22 là 1.438 test). Độ bao phủ câu lệnh **97,91%** (5.886 câu lệnh, 123 chưa chạy), vượt ngưỡng 90% của đề cương. B23 thêm 23 test: nhập sách không ghi đè, lệnh `setup_demo`, tài khoản khách demo, `X-Forwarded-For` sau Nginx, cấu hình chạy thật. Sau B23, chức năng *Nhập ảnh bìa hàng loạt* thêm 25 test (lệnh `import_covers`, bước ảnh bìa của `setup_demo`, script `prepare_covers.py`), tổng **1.486 test đạt**, 0 bỏ qua (chưa đo lại độ bao phủ).

| App | Số test | Câu lệnh | Chưa chạy | Bao phủ |
|---|---:|---:|---:|---:|
| `accounts` (tài khoản, xác thực) | 144 | 485 | 6 | 98,76% |
| `catalog` (sách, danh mục, nhập dữ liệu) | 316 | 1.022 | 37 | 96,38% |
| `config` (cấu hình, lỗi chung, phân quyền) | 131 | 217 | 8 | 96,31% |
| `interactions` (ghi hành vi) | 25 | 67 | 1 | 98,51% |
| `orders` (đặt hàng, đơn hàng) | 156 | 372 | 4 | 98,92% |
| `recommendations` (gợi ý, huấn luyện, đánh giá) | 352 | 2.893 | 60 | 97,93% |
| `reviews` (đánh giá) | 115 | 194 | 3 | 98,45% |
| `search` (tìm kiếm) | 89 | 269 | 2 | 99,26% |
| `shopping` (giỏ hàng, yêu thích) | 98 | 238 | 2 | 99,16% |
| `stats` (thống kê) | 35 | 129 | 0 | 100,00% |
| **Tổng** | **1.461** | **5.886** | **123** | **97,91%** |

Số test là số mục `pytest --collect-only` (mỗi bộ tham số của test `parametrize` tính một test). Các dòng chưa chạy chủ yếu là `__str__` của model, nhánh bắt lỗi ghi đồng thời khó tái hiện (`IntegrityError`, `DatabaseError`), nhánh phòng thủ và in thông báo của lệnh quản lý; không có quy tắc nghiệp vụ nào nằm trong các dòng chưa chạy (phân loại chi tiết lần đo trước: `docs/nhat-ky/tong-ket-backend.md`).

**Frontend:** 36 file, **364 test đạt** (khoảng 27 giây); `lint` và `typecheck` không lỗi.

| Nhóm | File test | Số test | Nội dung chính |
|---|---:|---:|---|
| `pages/` (trang khách hàng) | 11 | 138 | Trang chủ, danh sách, chi tiết sách, tìm kiếm, giỏ hàng, đặt hàng, đơn hàng, yêu thích, tài khoản, đăng ký |
| `admin/` (trang quản trị) | 10 | 96 | Tổng quan và thống kê, sách, thể loại/tác giả/NXB, đơn hàng, người dùng, đánh giá, mô hình gợi ý |
| `api/`, `auth/` | 4 | 39 | Axios interceptor (gắn token, làm mới một lần, hết phiên, tài khoản bị khóa), khôi phục phiên, việc sau đăng nhập (gộp giỏ, chuyển thể loại) |
| `components/` | 3 | 30 | Ô tìm kiếm (4 trạng thái), hộp chọn thể loại, khối gợi ý |
| `lib/` | 4 | 33 | Lưu trữ khách vãng lai, định dạng tiền và ngày, đường dẫn tìm kiếm |
| `recommendations/` | 2 | 9 | Bộ nhớ đệm gợi ý phía trình duyệt, làm mới khi có hành vi |
| `cart/` | 1 | 4 | Giỏ hàng khách vãng lai và khách hàng |
| `router` | 1 | 15 | Chặn trang cần đăng nhập, trang quản trị |
| **Tổng** | **36** | **364** | |

Độ bao phủ frontend: câu lệnh **89,98%** (2.804/3.116), nhánh 86,34%, hàm 90,39%, dòng 91,44%. Theo thư mục (câu lệnh): `auth/` 100%, `recommendations/` 100%, `lib/` 98,6%, `components/` 94,5%, `admin/` 93,6%, `pages/` 91,7%, `hooks/` 91,8%, `cart/` 89,3%, `api/` 42,9%. `api/` thấp vì các hàm gọi API được giả lập (mock) trong test trang; phần logic quan trọng của `api/` (interceptor trong `client.ts`) có test riêng. Phạm vi test frontend là *có chọn lọc* theo `05-ke-hoach.md` mục 2.2; đề cương chỉ đặt ngưỡng 90% cho backend.

### 3.3. Truy vết Use Case, quy tắc nghiệp vụ → test tự động

Đường dẫn backend tính từ `backend/`, frontend từ `frontend/src/`. Mỗi ô ghi file và một số test tiêu biểu.

| UC | Test backend | Test frontend |
|---|---|---|
| UC01, UC11 | `accounts/tests/test_me_api.py` (thể loại quan tâm), `recommendations/tests/test_recommendation_api.py::test_guest_with_categories_gets_preference_then_popularity` | `components/CategoryChooser.test.tsx`, `pages/HomePage.test.tsx`, `pages/AccountPage.test.tsx` |
| UC02 | `catalog/tests/test_book_list_api.py`, `test_taxonomy_api.py` | `pages/BooksPage.test.tsx` |
| UC03 | `search/tests/test_search_api.py`, `test_suggestions_api.py`, `test_services.py`, `recommendations/tests/test_search_lists.py` | `components/SearchBox.test.tsx`, `pages/SearchPage.test.tsx`, `lib/searchPath.test.ts` |
| UC04 | `catalog/tests/test_book_detail_api.py`, `test_book_reviews_api.py`, `test_book_similar_api.py`, `test_book_also_liked_api.py` | `pages/BookDetailPage.test.tsx` |
| UC05 | `shopping/tests/test_cart_api.py`, `test_cart_merge_api.py` | `cart/CartProvider.test.tsx`, `pages/CartPage.test.tsx`, `lib/guestStorage.test.ts` |
| UC06, UC16 | `recommendations/tests/test_recommendation_api.py`, `test_hybrid.py`, `test_popularity.py`, `test_content_based.py`, `test_collaborative.py` | `components/recommendations/RecommendationSection.test.tsx`, `recommendations/*.test.ts(x)` |
| UC07, UC08, UC09, UC17 | `accounts/tests/test_auth_api.py`, `test_authentication.py`, `test_cookies.py`, `test_throttle.py` | `pages/RegisterPage.test.tsx`, `auth/AuthProvider.test.tsx`, `auth/afterLogin.test.ts`, `api/client.test.ts`, `router.test.tsx` |
| UC10 | `accounts/tests/test_me_api.py`, `test_validators.py` | `pages/AccountPage.test.tsx` |
| UC12 | `shopping/tests/test_wishlist_api.py` | `pages/WishlistPage.test.tsx`, `pages/BookDetailPage.test.tsx` |
| UC13 | `orders/tests/test_place_order_api.py`, `test_checkout_summary_api.py`, `test_concurrency.py` | `pages/CheckoutPage.test.tsx` |
| UC14 | `orders/tests/test_order_history_api.py`, `test_cancel_order.py` | `pages/OrdersPage.test.tsx` |
| UC15 | `reviews/tests/test_create_review_api.py`, `test_update_review_api.py`, `test_recalculate.py` | `pages/BookDetailPage.test.tsx`, `pages/OrdersPage.test.tsx` |
| UC18 | `catalog/tests/test_admin_books_api.py`, `test_admin_cover_api.py`, `test_import_books.py` | `admin/AdminBooksPage.test.tsx`, `admin/AdminBookFormPage.test.tsx`, `admin/bookForm.test.ts` |
| UC19–UC21 | `catalog/tests/test_admin_taxonomy_api.py`, `test_admin_concurrency.py` | `admin/TaxonomyAdminPage.test.tsx` |
| UC22 | `orders/tests/test_admin_orders_api.py` (mọi cặp chuyển trạng thái), `test_admin_concurrency.py` | `admin/AdminOrdersPage.test.tsx`, `admin/AdminOrderDetailPage.test.tsx` |
| UC23 | `accounts/tests/test_admin_users_api.py` | `admin/AdminUsersPage.test.tsx` |
| UC24 | `reviews/tests/test_admin_reviews_api.py`, `test_admin_concurrency.py` | `admin/AdminReviewsPage.test.tsx` |
| UC25 | `recommendations/tests/test_admin_recommender_api.py`, `test_train_command.py` | `admin/AdminRecommenderPage.test.tsx` |
| UC26 | `stats/tests/test_stats_api.py` | `admin/AdminHomePage.test.tsx`, `lib/dateRange.test.ts` |
| UC27 | `interactions/tests/test_services.py`, `test_models.py`; ghi hành vi trong API nghiệp vụ: `recommendations/tests/test_hybrid.py`, `search/tests/test_search_api.py` | |
| UC28 | `recommendations/tests/test_training.py`, `test_content_based.py`, `test_collaborative.py` | |

| BR | Test tiêu biểu |
|---|---|
| BR01 | `accounts/tests/test_auth_api.py::test_register_duplicate_email_case_insensitive`, `test_login_email_case_insensitive` |
| BR02 | `accounts/tests/test_admin_users_api.py::test_lock_blocks_refresh_and_old_access_token`, `test_locked_user_cannot_login_until_unlocked`; `accounts/tests/test_authentication.py::test_locked_user_with_valid_access_token_gets_403`; frontend `api/client.test.ts` (tài khoản bị khóa) |
| BR03 | `shopping/tests/test_cart_merge_api.py`, `test_concurrency.py::test_concurrent_merge_and_add`; frontend `auth/afterLogin.test.ts`, `cart/CartProvider.test.tsx` |
| BR04 | `shopping/tests/test_cart_api.py::test_add_exceeding_stock_rejected`, `test_update_exceeding_stock`, `test_add_hidden_book` |
| BR05 | `orders/tests/test_place_order_api.py::test_requires_login`; frontend `router.test.tsx`, `pages/CartPage.test.tsx` |
| BR06 | `orders/tests/test_place_order_api.py::test_place_order_success` (`payment_method = "COD"`), `orders/tests/test_models.py` |
| BR07 | `orders/tests/test_place_order_api.py::test_place_order_success`, `test_order_exactly_all_stock`; `orders/tests/test_cancel_order.py::test_cancel_pending_order`, `test_cancel_twice_restores_stock_once`; kiểm thử đồng thời (mục 4) |
| BR08 | `orders/tests/test_place_order_api.py::test_snapshot_not_changed_after_order`; `orders/tests/test_models.py::test_snapshot_fields_are_independent_of_book`; `orders/tests/test_admin_orders_api.py::test_detail_uses_snapshot_and_owner` |
| BR09 | `orders/tests/test_cancel_order.py::test_customer_cannot_cancel_non_pending`, `test_service_allows_confirmed_for_admin_statuses` |
| BR10 | `shopping/tests/test_wishlist_api.py::test_requires_login`; frontend `pages/BookDetailPage.test.tsx` |
| BR11 | `reviews/tests/test_create_review_api.py::test_not_completed_order_cannot_review`, `test_never_bought_cannot_review`, `test_second_review_of_same_book_rejected` |
| BR12 | `catalog/tests/test_admin_books_api.py::test_hide_and_show_book`, `test_no_delete_or_put`; `catalog/tests/test_book_detail_api.py`, `test_book_list_api.py` (sách ẩn) |
| BR13 | `accounts/tests/test_auth_api.py::test_register_with_preferred_categories`; frontend `auth/afterLogin.test.ts` (chuyển thể loại khi đăng nhập nếu tài khoản chưa có) |
| BR14 | `interactions/tests/test_services.py::test_skips_guest`, `test_skips_admin`; `catalog/tests/test_book_detail_api.py::test_admin_view_not_recorded`; `search/tests/test_search_api.py::test_admin_search_not_logged`; frontend `lib/guestStorage.test.ts` (lịch sử tìm kiếm khách vãng lai) |
| BR15 | `recommendations/tests/test_filters.py::test_removes_hidden_out_of_stock_and_excluded`, `test_removes_purchased_books_for_customer_only`; `recommendations/tests/test_hybrid.py::test_excludes_purchased_wishlisted_and_cart_books`, `test_cart_guest_merges_similar_books_by_max_score` |
| BR16 | `recommendations/tests/test_recommendation_api.py::test_guest_without_categories_gets_popularity`, `test_category_with_only_unavailable_books_falls_back_to_popularity`, `test_home_never_empty_with_few_books` |

Rà soát ở B22: mọi Use Case và mọi BR đều đã có test tự động, nên **không bổ sung test** và không có test nào phải đánh dấu `xfail`.

## 4. Kiểm thử đồng thời

Các test chạy trên PostgreSQL thật với `transaction=True`; mỗi thao tác chạy ở **một luồng riêng với kết nối DB riêng**, các luồng xuất phát cùng lúc (`shopping/tests/test_concurrency.py::run_concurrently`, dùng `threading.Barrier`). Đặt hàng khóa các dòng sách bằng `select_for_update` theo thứ tự `id` tăng dần; hủy đơn khóa dòng đơn hàng (`select_for_update`) trước khi kiểm tra trạng thái, rồi khóa các dòng sách theo cùng thứ tự.

| Test | Tình huống | Bất biến được kiểm tra | Kết quả |
|---|---|---|---|
| `orders/tests/test_concurrency.py::test_two_customers_cannot_oversell` | 2 khách cùng đặt 2 cuốn, tồn kho 3 | Chỉ 1 đơn thành công, đơn kia nhận `OUT_OF_STOCK`; tồn kho còn 1 | Đạt |
| `…::test_many_customers_many_books_no_deadlock_no_negative_stock` | 6 khách, 3 sách, giỏ xếp sách theo thứ tự khác nhau | Không deadlock; tồn kho = ban đầu − đã bán, không âm | Đạt |
| `…::test_same_customer_double_submit_creates_one_order` | Một khách bấm *Đặt hàng* hai lần | 1 đơn; lần kia `CART_EMPTY`; tồn kho trừ một lần | Đạt |
| `…::test_concurrent_cancel_restores_stock_once` | Khách và quản trị viên cùng hủy một đơn | 1 lần hủy thành công, lần kia `CANNOT_CANCEL`; tồn kho hoàn **đúng một lần** | Đạt |
| `…::test_add_to_cart_during_order_is_consistent` | Thêm giỏ trong lúc đặt hàng | Sách mới nằm trọn trong đơn hoặc trọn trong giỏ, không mất, không trùng | Đạt |
| `…::test_place_and_cancel_other_order_no_deadlock` | Đặt đơn mới trong lúc hủy đơn khác có cùng sách | Không deadlock, tồn kho đúng | Đạt |
| `orders/tests/test_admin_concurrency.py` (4 test) | Quản trị viên và khách cùng hủy; xác nhận trong lúc khách hủy; hoàn thành đơn trong lúc có đơn mới; hủy và hoàn thành hai đơn của cùng khách | Tồn kho hoàn một lần; trạng thái cuối hợp lệ; không deadlock | Đạt |
| `shopping/tests/test_concurrency.py` (4 test) | Cùng thêm một sách; thêm vượt tồn kho; gộp giỏ trong lúc thêm; cùng yêu thích | Số lượng cộng đủ, không vượt tồn kho, không tạo dòng trùng | Đạt |
| `catalog/tests/test_admin_concurrency.py` (4 test) | Xóa tác giả/thể loại trong lúc thêm, sửa sách; trùng tên sách; sửa sách trong lúc đặt hàng | Không mất tồn kho do sửa sách ghi đè; slug không trùng | Đạt |
| `reviews/tests/test_concurrency.py`, `test_admin_concurrency.py` (7 test) | Nhiều khách đánh giá cùng lúc; gửi trùng; ẩn trong lúc sửa; đánh giá trong lúc đặt hàng | Điểm trung bình đúng, mỗi khách một đánh giá, không deadlock | Đạt |

Kết luận cho tiêu chí 2: các thao tác đồng thời (đặt hàng, hủy đơn) **không làm sai tồn kho**.

## 5. Kiểm thử bảo mật

| Nội dung | Cách kiểm tra | Bằng chứng | Kết quả |
|---|---|---|---|
| Phân quyền theo vai trò | Test tham số hóa trên **mọi** endpoint quản trị: chưa đăng nhập → 401, khách hàng → 403, quản trị viên bị khóa → 403 | `config/tests/test_admin_permissions.py`; API khách hàng từ chối quản trị viên: `*_admin_forbidden` trong `shopping`, `orders`, `reviews` | Đạt |
| Refresh token chỉ trong cookie `httpOnly` | Đăng nhập: cookie có `HttpOnly`, `SameSite=Strict`, `Path=/api/auth/`; body không có refresh token; `Secure` khi chạy thật | `accounts/tests/test_auth_api.py::test_login_sets_httponly_cookie_and_no_refresh_in_body`, `accounts/tests/test_cookies.py` | Đạt |
| Access token chỉ trong bộ nhớ | Không ghi token vào `localStorage` | `api/client.test.ts` (*không ghi token vào localStorage*) | Đạt |
| Xoay vòng và thu hồi token | Refresh cấp token mới, token cũ bị từ chối; đăng xuất đưa token vào danh sách đen; khóa tài khoản thu hồi mọi phiên | `test_auth_api.py::test_refresh_rotates_token_and_old_one_is_rejected`, `test_logout_blacklists_token_and_clears_cookie`; `test_authentication.py::test_blacklist_all_refresh_tokens_revokes_every_session` | Đạt |
| Chống CSRF cho refresh/logout | Thiếu header `X-Requested-With` → từ chối, cookie giữ nguyên | `test_auth_api.py::test_refresh_without_header_is_rejected_and_cookie_kept`, `test_logout_without_header_is_rejected_and_cookie_kept`; `accounts/tests/test_permissions.py` | Đạt |
| Chống XSS | Frontend không dùng `dangerouslySetInnerHTML` (đã rà `frontend/src`); React tự escape. Test đưa chuỗi `<img src=x onerror=alert(1)>` vào mô tả sách, nhận xét, ghi chú đơn hàng: hiển thị nguyên văn, không tạo thẻ `img` | `pages/BookDetailPage.test.tsx` (*mô tả và bình luận chứa HTML hiển thị nguyên văn*), `pages/OrdersPage.test.tsx`, `admin/AdminReviewsPage.test.tsx` | Đạt |
| Giới hạn tần suất | Đăng nhập 10 lần/phút, đăng ký 5 lần/phút theo IP; vượt → 429 `TOO_MANY_REQUESTS`; tìm kiếm 60, gợi ý khi gõ 120 lần/phút | `accounts/tests/test_throttle.py`, `search/tests/test_throttle.py` | Đạt |
| IP người dùng sau Nginx (B23) | Nginx ghi đè `X-Forwarded-For` bằng `$remote_addr`, backend `DRF_NUM_PROXIES=1`: khách khác sau cùng Nginx không bị chặn chung; client tự chèn IP giả phía trước không lách được; khi phát triển (`NUM_PROXIES=0`) header bị bỏ qua. Chạy thật qua Nginx: 10 lần đăng nhập sai, mỗi lần gửi `X-Forwarded-For` giả khác nhau → lần 11 vẫn 429 | `accounts/tests/test_throttle.py` (`test_behind_nginx_*`, `test_without_proxy_forwarded_header_is_ignored`); curl qua `http://localhost` (nhật ký `B23.md`) | Đạt |
| Cấu hình chạy thật (B23) | Cookie refresh `Secure` **mặc định bật** khi thiếu `REFRESH_COOKIE_SECURE`; `DEBUG=False` thì `DJANGO_SECRET_KEY` dưới 50 ký tự bị từ chối; lỗi 404 trả JSON, không lộ traceback | `config/tests/test_settings.py` (đọc settings trong tiến trình con), `accounts/tests/test_cookies.py`; curl `/api/khong-co` qua Nginx → 404 JSON | Đạt |
| Mật khẩu | Băm (Django PBKDF2), kiểm tra độ mạnh; đăng nhập sai không lộ tài khoản bị khóa | `accounts/tests/test_models.py`, `test_validators.py`, `test_auth_api.py::test_login_locked_account_wrong_password_does_not_reveal_lock` | Đạt |

Kiểm tra trên trình duyệt (đăng nhập `khachthu`, mở DevTools):

| Mã KB | Các bước | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|
| KB-BM-01 | Application → Cookies → `localhost` | Có cookie refresh, cột *HttpOnly* được đánh dấu; `document.cookie` ở Console không chứa cookie này | | |
| KB-BM-02 | Application → Local Storage | Chỉ có giỏ hàng/thể loại/lịch sử tìm kiếm của khách vãng lai; không có token | | |
| KB-BM-03 | Network → `POST /api/auth/login` → Response | Body có `access`, không có refresh token | | |
| KB-BM-04 | Đăng nhập sai 11 lần liên tiếp trong 1 phút | Lần thứ 11 báo thao tác quá nhiều (429) | | |
| KB-BM-05 | Đánh giá sách với nhận xét `<script>alert(1)</script>` | Nhận xét hiện nguyên văn, không có hộp thoại | | |

## 6. Kiểm thử hiệu năng

Tiêu chí: API gợi ý trả kết quả **dưới 1 giây khi đã có bộ nhớ đệm**.

### 6.1. Đo bằng script

Script `backend/scripts/measure_recommendation_latency.py` gửi request HTTP thật tới backend (`runserver`) từ trong container. Mỗi API gọi 1 lần làm nóng (tạo bộ nhớ đệm), rồi gọi 20 lần và lấy trung vị, p95, lớn nhất. Script chỉ đọc: chỉ gọi API GET không ghi hành vi, không gọi `/api/books/{slug}` (ghi lượt xem); khách hàng dùng access token tạo trong bộ nhớ, không gọi đăng nhập.

```bash
docker compose exec -T backend python manage.py shell < backend/scripts/measure_recommendation_latency.py
# Đổi số lần đo: docker compose exec -T -e LATENCY_REPEAT=50 backend python manage.py shell < ...
```

Kết quả đo ngày 18/12/2026 (20 lần mỗi API sau 1 lần làm nóng; sách mẫu *Nhà Đầu Tư Thông Minh*):

| Đối tượng | API | HTTP | `source` | Số sách | Lần đầu (ms) | Trung vị (ms) | p95 (ms) | Lớn nhất (ms) |
|---|---|---|---|---|---|---|---|---|
| Khách vãng lai, chưa chọn thể loại | `/api/recommendations/home` | 200 | popularity | 12 | 308 | 23 | 26 | 26 |
| Khách vãng lai, đã chọn thể loại | `/api/recommendations/home?category_ids=1,2` | 200 | preference | 12 | 25 | 24 | 34 | 85 |
| Khách vãng lai | `/api/recommendations/popular?type=bestseller` | 200 | popularity | 12 | 26 | 24 | 27 | 418 |
| Khách vãng lai | `/api/recommendations/popular?type=top_rated` | 200 | popularity | 12 | 30 | 24 | 35 | 36 |
| Khách vãng lai | `/api/books/{slug}/similar` | 200 | cb | 8 | 83 | 27 | 35 | 35 |
| Khách vãng lai | `/api/books/{slug}/also-liked` | 200 | cf | 8 | 33 | 26 | 31 | 32 |
| Khách vãng lai (3 sách trong giỏ) | `/api/recommendations/cart?book_ids=...` | 200 | cb | 6 | 25 | 26 | 29 | 29 |
| Khách vãng lai, ô tìm kiếm trống | `/api/search/suggestions?q=` | 200 | popularity | | 40 | 24 | 26 | 28 |
| Khách vãng lai, đang gõ | `/api/search/suggestions?q=nha` | 200 | | | 34 | 29 | 33 | 34 |
| Khách hàng `sim001` (có lịch sử) | `/api/recommendations/home` | 200 | hybrid | 12 | 77 | 35 | 38 | 39 |
| Khách hàng `sim001` | `/api/recommendations/cart` | 200 | hybrid | 6 | 57 | 45 | 50 | 54 |
| Khách hàng `sim001` | `/api/books/{slug}/similar` | 200 | cb | 8 | 30 | 30 | 33 | 35 |
| Khách hàng mới (0 tương tác) | `/api/recommendations/home` | 200 | popularity | 12 | 31 | 31 | 36 | 36 |

- Khi đã có bộ nhớ đệm, trung vị 23–45 ms, p95 không quá 50 ms; lần chậm nhất 418 ms (một lần lẻ, có thể do `runserver` hoặc dọn bộ nhớ của Python). Mọi lần đo đều **dưới 1 giây**.
- Lần gọi đầu (chưa có đệm) chậm nhất 308 ms, vì phải tính và lưu xếp hạng phổ biến.
- Ô tìm kiếm trả nhiều nhóm (từ khóa, sách) nên không có cột số sách; trạng thái 2 không có `source` chung.
- Đo trên `runserver` (một tiến trình, `DEBUG`), số đo khi chạy thật bằng Gunicorn thường thấp hơn. Số đo B17 (16–36 ms) cùng mức.

**Đo lại trên môi trường chạy thật (B23, 18/12/2026):** Gunicorn 3 tiến trình, `DEBUG=False`, DB mới tạo bằng `setup_demo` (seed 42). Lệnh:

```bash
docker compose -f docker-compose.prod.yml exec -T -e LATENCY_BASE_URL=http://127.0.0.1:8000 backend python manage.py shell < backend/scripts/measure_recommendation_latency.py
```

| Đối tượng | API | `source` | Lần đầu (ms) | Trung vị (ms) | p95 (ms) | Lớn nhất (ms) |
|---|---|---|---:|---:|---:|---:|
| Khách vãng lai, chưa chọn thể loại | `/api/recommendations/home` | popularity | 34 | 22 | 23 | 25 |
| Khách vãng lai, đã chọn thể loại | `/api/recommendations/home?category_ids=1,2` | preference | 24 | 24 | 26 | 28 |
| Khách vãng lai | `/api/recommendations/popular?type=bestseller` | popularity | 28 | 22 | 30 | 31 |
| Khách vãng lai | `/api/recommendations/popular?type=top_rated` | popularity | 24 | 21 | 24 | 25 |
| Khách vãng lai | `/api/books/{slug}/similar` | cb | 55 | 24 | 28 | 28 |
| Khách vãng lai | `/api/books/{slug}/also-liked` | cf | 26 | 24 | 28 | 31 |
| Khách vãng lai (3 sách trong giỏ) | `/api/recommendations/cart?book_ids=...` | cb | 27 | 25 | 28 | 28 |
| Khách vãng lai, ô tìm kiếm trống | `/api/search/suggestions?q=` | popularity | 29 | 22 | 26 | 27 |
| Khách vãng lai, đang gõ | `/api/search/suggestions?q=nha` | | 30 | 25 | 29 | 31 |
| Khách hàng `sim001` (có lịch sử) | `/api/recommendations/home` | hybrid | 31 | 30 | 34 | 74 |
| Khách hàng `sim001` | `/api/recommendations/cart` | hybrid | 68 | 42 | 45 | 52 |
| Khách hàng `sim001` | `/api/books/{slug}/similar` | cb | 27 | 27 | 28 | 31 |
| Khách hàng mới (0 tương tác) | `/api/recommendations/home` | popularity | 29 | 31 | 35 | 38 |

Trung vị 21–42 ms, lần chậm nhất 74 ms; không còn lần lẻ vài trăm ms như khi đo trên `runserver`. Script gọi thẳng Gunicorn từ trong container (Host `127.0.0.1` có trong `DJANGO_ALLOWED_HOSTS`), không qua Nginx.

### 6.2. Đo bằng công cụ của trình duyệt

Theo đề cương, đo bằng DevTools: mở tab **Network**, lọc `Fetch/XHR`, tải trang lần đầu (tạo đệm), tải lại trang, đọc cột **Time** của request gợi ý ở lần tải thứ hai. Có thể bật *Disable cache* (chỉ tắt bộ nhớ đệm HTTP của trình duyệt, không ảnh hưởng bộ nhớ đệm Redis).

| Mã KB | Trang, tài khoản | Request | Thời gian (ms) | Trạng thái (< 1.000 ms) |
|---|---|---|---|---|
| KB-HN-01 | `/`, khách vãng lai | `GET /api/recommendations/home` | | |
| KB-HN-02 | `/`, `sim001` | `GET /api/recommendations/home` | | |
| KB-HN-03 | `/books/{slug}`, khách vãng lai | `GET /api/books/{slug}/similar`, `/also-liked` | | |
| KB-HN-04 | `/cart`, `sim001` | `GET /api/recommendations/cart` | | |
| KB-HN-05 | Ô tìm kiếm, gõ `nha` | `GET /api/search/suggestions?q=nha` | | |

## 7. Kiểm thử giao diện

Mở DevTools → *Toggle device toolbar*, chọn kích thước **375 × 667** (iPhone SE), sau đó **1280 × 800**. Với mỗi trang kiểm tra: không có thanh cuộn ngang; chữ, giá, nút đọc và bấm được; menu (thanh điều hướng, menu quản trị) mở được; bảng dài cuộn được trong khung của nó; hộp thoại không tràn màn hình.

| Mã KB | Trang | Đường dẫn | Tài khoản | 375px | 1280px | Ghi chú |
|---|---|---|---|---|---|---|
| KB-GD-01 | Trang chủ (kèm hộp chọn thể loại) | `/` | Khách vãng lai | | | |
| KB-GD-02 | Danh sách sách (bộ lọc) | `/books` | Khách vãng lai | | | |
| KB-GD-03 | Chi tiết sách | `/books/{slug}` | Khách vãng lai | | | |
| KB-GD-04 | Ô tìm kiếm mở gợi ý, kết quả tìm kiếm | `/search?q=...` | Khách vãng lai | | | |
| KB-GD-05 | Giỏ hàng | `/cart` | Khách vãng lai | | | |
| KB-GD-06 | Đăng nhập, đăng ký | `/login`, `/register` | Khách vãng lai | | | |
| KB-GD-07 | Đặt hàng | `/checkout` | `khachthu` | | | |
| KB-GD-08 | Đơn hàng, chi tiết đơn | `/orders`, `/orders/{code}` | `khachthu` | | | |
| KB-GD-09 | Yêu thích | `/wishlist` | `khachthu` | | | |
| KB-GD-10 | Tài khoản | `/account` | `khachthu` | | | |
| KB-GD-11 | Trang không tìm thấy | `/khong-co` | Bất kỳ | | | |
| KB-GD-12 | Tổng quan, thống kê | `/admin` | Quản trị viên | | | |
| KB-GD-13 | Quản lý sách, thêm/sửa sách | `/admin/books`, `/admin/books/new` | Quản trị viên | | | |
| KB-GD-14 | Thể loại, tác giả, nhà xuất bản | `/admin/categories`, `/admin/authors`, `/admin/publishers` | Quản trị viên | | | |
| KB-GD-15 | Đơn hàng, chi tiết đơn | `/admin/orders`, `/admin/orders/{code}` | Quản trị viên | | | |
| KB-GD-16 | Người dùng | `/admin/users` | Quản trị viên | | | |
| KB-GD-17 | Đánh giá | `/admin/reviews` | Quản trị viên | | | |
| KB-GD-18 | Mô hình gợi ý | `/admin/recommender` | Quản trị viên | | | |

## 8. Kiểm thử gợi ý

### 8.1. Đánh giá offline (B21–B21d)

Kết quả lấy từ `backend/reports/` (lệnh `evaluate_recommender`, `evaluate_topn`; chi tiết ở `04-goi-y.md` mục 11 và nhật ký `B21.md`, `B21b.md`, `B21c.md`, `B21d.md`).

**Dữ liệu và cách chia:** 300 người dùng mô phỏng, 161 sách; 25.601 dòng hành vi sắp theo thời gian, 80% cũ hơn (20.480 dòng, 8.481 cặp người dùng – sách) làm tập huấn luyện, 20% mới nhất (5.121 dòng) làm tập kiểm tra. Tập kiểm tra chỉ gồm **cặp mới** (2.037 cặp; bỏ 782 cặp đã có ở tập huấn luyện). Mốc chia `T` = 08/12/2026 17:38 UTC. Ma trận huấn luyện: 300 × 161, mật độ 17,6%. Tinh chỉnh tham số chỉ trên tập huấn luyện.

**RMSE trên điểm quan tâm 1–5** (`reports/evaluation_rmse.csv`, `evaluation_rmse.png`; 2.037 cặp kiểm tra):

| Mô hình | Tham số | RMSE kiểm tra | RMSE huấn luyện | Số cặp kiểm tra |
|---|---|---:|---:|---:|
| Trung bình toàn cục | | 1,2110 | 1,4880 | 2.037 |
| Chỉ có độ lệch (baseline) | Mặc định | 1,2291 | 1,4114 | 2.037 |
| SVD (Surprise) | Mặc định (`n_factors` 50, `reg_all` 0,02, `n_epochs` 20, `lr_all` 0,005) | 1,2390 | 1,1556 | 2.037 |
| Chỉ có độ lệch (baseline) | Đã chỉnh | 1,1965 | 1,4290 | 2.037 |
| SVD (Surprise) | Đã chỉnh bằng `GridSearchCV` 3 phần, 160 tổ hợp (`n_factors` 20, `reg_all` 0,1, `n_epochs` 20, `lr_all` 0,001) | **1,1962** | 1,4202 | 2.037 |

SVD đã chỉnh có RMSE kiểm tra thấp nhất nhưng chỉ hơn trung bình toàn cục 0,015 và gần bằng mô hình chỉ có độ lệch: trên dữ liệu mô phỏng, điểm quan tâm chủ yếu do mức của hành vi quyết định nên phần nhân tố ẩn cải thiện ít. SVD mặc định quá khớp (RMSE huấn luyện 1,16, kiểm tra 1,24). Vì vậy hệ thống dùng RMSE để đánh giá riêng SVD, còn chỉ số chính để so sánh phương pháp là Precision@10, Recall@10 (đúng như đề cương mục 5.1).

**Precision@10, Recall@10 của 4 phương pháp** (`reports/evaluation_metrics.csv`, `evaluation_precision_recall.png`; cấu hình hệ thống sau B21d: CF là PureSVD nhị phân 10 nhân tố, Hybrid α = 1 / 0,5 / 0,2):

| Phương pháp | Liên quan = mọi sách tương tác ở tập kiểm tra (293 người) | | Liên quan = điểm ≥ 3 (264 người) | | Độ phủ danh mục |
|---|---:|---:|---:|---:|---:|
| | **P@10** | **R@10** | P@10 | R@10 | |
| Popularity (mốc cơ sở) | 0,0751 | 0,1039 | 0,0405 | 0,1369 | 14,3% |
| Content-based (TF-IDF) | 0,1829 | 0,2681 | 0,0830 | 0,2631 | 90,7% |
| Collaborative (PureSVD) | 0,2956 | 0,4348 | **0,1538** | **0,5026** | 86,3% |
| **Hybrid** | **0,2983** | **0,4475** | 0,1443 | 0,4734 | 88,8% |

- **So với Popularity:** Hybrid có Precision@10 gấp 4,0 lần (0,2983 so với 0,0751) và Recall@10 gấp 4,3 lần (0,4475 so với 0,1039).
- Với định nghĩa chính (mọi tương tác), Hybrid tốt nhất. Với định nghĩa phụ (điểm ≥ 3), CF nhỉnh hơn Hybrid (P@10 0,1538 so với 0,1443); ghi nhận trung thực, không chỉnh lại để Hybrid đứng đầu.
- **Quá trình cải thiện (`reports/topn_test.csv`, `topn_test.png`):** cấu hình ban đầu của B21 (CF dùng điểm dự đoán `r̂` của SVD, α 0,7 / 0,4) chỉ đạt CF P@10 0,0594 (kém cả Popularity) và Hybrid 0,1403. B21b sửa thiên lệch thời gian của dữ liệu mô phỏng; B21c thử biến thể CF và lưới α, **chọn trên tập kiểm định** tách từ phần huấn luyện, rồi đánh giá tập kiểm tra đúng một lần; B21d áp dụng cấu hình đã chọn vào hệ thống (CF P@10 0,0594 → 0,2956; Hybrid 0,1403 → 0,2983).
- Dữ liệu là mô phỏng nên kết quả dùng để **so sánh tương đối** giữa các phương pháp (đề cương mục 4.2, 5.1).

**Tái lập trên máy mới (B23):** trên môi trường chạy thật với DB **mới tạo** (`docker compose -f docker-compose.prod.yml up -d --build`, rồi `setup_demo`: 161 sách, 300 người dùng mô phỏng seed 42, 25.601 dòng hành vi), chạy `evaluate_recommender --output-dir /tmp/eval-b23` (thư mục tạm trong container, không ghi đè `backend/reports/`) rồi so từng giá trị của `evaluation.json` với bản đã commit: **210/211 giá trị trùng khớp tuyệt đối**, gồm mọi RMSE (SVD đã chỉnh 1,1962), mọi P@10, R@10, độ phủ của 4 phương pháp ở cả hai định nghĩa sách liên quan, tham số chọn bởi `GridSearchCV`, số dòng và số cặp của tập huấn luyện/kiểm tra. Giá trị duy nhất khác là `split.cutoff`, mốc chia dạng thời gian tuyệt đối (08/12/2026 22:55 UTC so với 17:38 UTC), vì mốc thời gian của dữ liệu mô phỏng tính tương đối theo lúc sinh. Kết quả đánh giá vì vậy tái lập được từ mã nguồn, `data/books.csv` và seed.

### 8.2. Gợi ý thay đổi theo hành vi (kịch bản trình diễn B17)

Kịch bản đã chạy bằng API ở B17 (`docs/nhat-ky/B17.md`, mục *Kịch bản trình diễn*); dưới đây viết lại để chạy trên trình duyệt. Xem trường `source` ở tab Network, request `GET /api/recommendations/home`.

| Mã KB | Bước | Thao tác | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|
| KB-GY-01 | 1 | Đăng ký tài khoản mới, **bỏ qua** chọn thể loại, mở `/` | *"Dành cho bạn"* có 12 sách bán chạy/đánh giá cao, `source = popularity` (B17: *Số Đỏ*, *Cô Gái Có Hình Xăm Rồng*...) | | |
| | 2 | Xem chi tiết 5 sách Trinh thám (*Phía Sau Nghi Can X*, *Bạch Dạ Hành*, *Ác Ý*, *Án Mạng Trên Chuyến Tàu Tốc Hành Phương Đông*, *Và Rồi Chẳng Còn Ai*), quay lại `/` | Danh sách đổi **ngay**: chủ yếu sách Trinh thám khác (Agatha Christie, Dan Brown...), `source = cb`; không chứa 5 sách đã xem; tối đa 3 sách mỗi tác giả | | |
| | 3 | Thêm 2 sách Kinh tế (*Tư Duy Nhanh Và Chậm*, *Freakonomics*) vào giỏ, quay lại `/`; mở `/cart` | `/`: xuất hiện sách Kinh tế/Tâm lý học (vd. *Phi Lý Trí*), vẫn `source = cb`; `/cart`: *"Có thể bạn cần thêm"* không chứa sách trong giỏ | | |
| | 4 | Quản trị viên bấm *Huấn luyện lại ngay* (SVD) ở `/admin/recommender`; khách hàng tải lại `/` | `source = hybrid` (tài khoản có 7 sách, 5 ≤ n < 20 nên α = 0,5) | | |

Test tự động cùng nội dung: `recommendations/tests/test_hybrid.py` (xóa bộ nhớ đệm khi xem sách lần đầu, thêm sách mới vào giỏ: `test_new_cart_book_clears_cache_increment_does_not`, ...; α theo số sách: `test_alpha_by_number_of_books`), `test_recommendation_api.py`; frontend `recommendations/invalidation.test.tsx` (làm mới gợi ý sau hành vi).

### 8.3. Khách vãng lai và khách hàng mới luôn có gợi ý

| Mã KB | Đối tượng | Thao tác | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|
| KB-GY-02 | Khách vãng lai, bỏ qua chọn thể loại | Mở `/`, `/books/{slug}`, `/cart` (giỏ rỗng và có sách) | Mọi khối gợi ý có sách; `source = popularity` ở trang chủ | | |
| KB-GY-03 | Khách vãng lai, chọn thể loại | Chọn 1 thể loại ít sách | `source = preference`; thiếu thì bổ sung sách bán chạy, đủ 12 sách | | |
| KB-GY-04 | Khách hàng mới (0 tương tác), có thể loại quan tâm | Đăng ký kèm thể loại, mở `/` | `source = preference`, 12 sách | | |
| KB-GY-05 | Khách hàng mới, không có thể loại | Đăng ký, bỏ qua thể loại, mở `/` | `source = popularity`, 12 sách | | |
| KB-GY-06 | Khách vãng lai | Tìm từ khóa không có kết quả | Vẫn có sách gợi ý thay thế | | |

Test tự động: `recommendations/tests/test_recommendation_api.py::test_guest_without_categories_gets_popularity`, `test_guest_with_categories_gets_preference_then_popularity`, `test_category_with_only_unavailable_books_falls_back_to_popularity`, `test_customer_without_saved_categories_gets_popularity`, `test_home_never_empty_with_few_books`; `catalog/tests/test_book_similar_api.py`, `test_book_also_liked_api.py` (dự phòng khi chưa có mô hình); `search/tests/test_search_api.py` (trạng thái 4). Số đo ở mục 6.1 cũng cho thấy mọi API gợi ý của khách vãng lai và khách hàng mới trả danh sách không rỗng.

## 9. Bảng tổng hợp theo tiêu chí đánh giá của đề cương

| # | Tiêu chí (đề cương mục 8) | Bằng chứng | Trạng thái |
|---|---|---|---|
| 1 | **Đáp ứng chức năng:** đủ Use Case của 3 nhóm người dùng, có kịch bản kiểm thử chức năng cho từng Use Case | 28/28 Use Case có kịch bản (mục 2, 64 kịch bản); mọi UC, BR có test tự động (mục 3.3) | Test tự động: **Đạt**. Kịch bản trình duyệt: **Chờ kiểm tra** |
| 2 | **Độ tin cậy:** toàn bộ test tự động đạt; bao phủ backend ≥ 90%; thao tác đồng thời không làm sai tồn kho | 1.438 test backend, 364 test frontend đều đạt (mục 3.2); bao phủ backend **97,92%**, frontend 89,98%; 25 test đồng thời trên PostgreSQL thật, trong đó 10 test đặt hàng/hủy đơn (mục 4) | **Đạt** |
| 3 | **Hiệu quả gợi ý:** RMSE của SVD; Precision@10, Recall@10 của 4 phương pháp trên 20% dữ liệu mới nhất; so sánh Hybrid với Popularity | RMSE SVD đã chỉnh 1,1962 (5 mô hình, 2.037 cặp); Hybrid P@10 0,2983, R@10 0,4475, gấp 4,0 và 4,3 lần Popularity (mục 8.1; `backend/reports/`) | **Đạt** |
| 4 | **Xử lý thiếu dữ liệu:** khách vãng lai, khách mới luôn có gợi ý; gợi ý thay đổi theo hành vi | Test chuỗi dự phòng (mục 8.3); số đo mục 6.1: mọi API trả danh sách không rỗng cho khách vãng lai và khách mới; kịch bản B17 (`popularity` → `cb` → `hybrid`) đã chạy bằng API ở B17 (mục 8.2) | Test và API: **Đạt**. Kịch bản KB-GY trên trình duyệt: **Chờ kiểm tra** |
| 5 | **Hiệu năng:** API gợi ý < 1 giây khi có bộ nhớ đệm, đo bằng công cụ trình duyệt | Script đo: trung vị 23–45 ms, lớn nhất 418 ms (mục 6.1); bảng đo DevTools KB-HN (mục 6.2) | Script: **Đạt**. DevTools: **Chờ kiểm tra** |
| 6 | **Bảo mật và khả năng sử dụng:** phân quyền, JWT (refresh token trong cookie `httpOnly`), chống XSS; giao diện tốt ở 375px và máy tính; triển khai bằng một lệnh Docker Compose | Test phân quyền, cookie, token, XSS, giới hạn tần suất (mục 5); danh sách 18 nhóm trang cần xem ở 375px/1280px (mục 7) | Bảo mật: **Đạt**. Giao diện 375px, KB-BM: **Chờ kiểm tra**. Một lệnh Docker Compose chạy thật: **Đạt** (B23: `docker compose -f docker-compose.prod.yml up -d --build` rồi `setup_demo` trên DB mới; mọi dịch vụ healthy; đăng nhập, làm mới phiên qua Nginx đạt; hướng dẫn `docs/08-trien-khai.md`). Kiểm tra F5 giữ phiên trên trình duyệt bản chạy thật: **Chờ kiểm tra** |
