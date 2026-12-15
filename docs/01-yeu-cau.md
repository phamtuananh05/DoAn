# Tài liệu yêu cầu hệ thống

## 1. Giới thiệu

Website bán sách trực tuyến có cơ chế gợi ý sách cá nhân hóa, kết hợp Content-based Filtering (TF-IDF) và Collaborative Filtering (SVD) theo hướng Hybrid.

## 2. Tác nhân

| Tác nhân | Mô tả |
|---|---|
| Khách vãng lai | Người dùng chưa đăng nhập |
| Khách hàng | Người dùng đã đăng ký và đăng nhập. Có toàn bộ quyền của khách vãng lai |
| Quản trị viên | Quản lý dữ liệu, đơn hàng, người dùng và mô hình gợi ý |
| Hệ thống | Tác nhân phụ: ghi nhận hành vi, huấn luyện lại mô hình định kỳ |

## 3. Danh sách Use Case

### 3.1. Khách vãng lai

| Mã | Use Case | Mô tả ngắn |
|---|---|---|
| UC01 | Chọn thể loại quan tâm | Lần đầu truy cập, chọn thể loại yêu thích hoặc bỏ qua; sau đó đổi lại được từ khối *"Dành cho bạn"* ở trang chủ |
| UC02 | Xem danh sách sách | Lọc theo thể loại, tác giả, nhà xuất bản, khoảng giá; sắp xếp theo mới nhất, giá, bán chạy |
| UC03 | Tìm kiếm sách | Tìm theo từ khóa, có gợi ý ở 4 trạng thái: chưa nhập, đang nhập, có kết quả, không có kết quả |
| UC04 | Xem chi tiết sách | Thông tin sách, đánh giá, sách gợi ý liên quan |
| UC05 | Quản lý giỏ hàng | Thêm, sửa số lượng, xóa sách trong giỏ |
| UC06 | Xem gợi ý sách | Gợi ý theo thể loại đã chọn, bán chạy, đánh giá cao, sách tương tự |
| UC07 | Đăng ký | Tạo tài khoản bằng email và mật khẩu |
| UC08 | Đăng nhập | Đăng nhập bằng email và mật khẩu |

### 3.2. Khách hàng (kế thừa UC01 – UC06)

| Mã | Use Case | Mô tả ngắn |
|---|---|---|
| UC09 | Đăng xuất | |
| UC10 | Quản lý tài khoản cá nhân | Cập nhật thông tin, địa chỉ nhận hàng, đổi mật khẩu |
| UC11 | Cập nhật thể loại quan tâm | Thay đổi thể loại đã chọn |
| UC12 | Quản lý sách yêu thích | Thêm, xóa, xem danh sách yêu thích |
| UC13 | Đặt hàng | Xác nhận giỏ hàng, nhập thông tin nhận hàng, đặt hàng (thanh toán COD) |
| UC14 | Quản lý đơn hàng | Xem lịch sử, chi tiết, trạng thái đơn; hủy đơn |
| UC15 | Đánh giá sách | Chấm sao (1–5) và nhận xét sách đã mua; vào từ trang chi tiết sách hoặc nút "Đánh giá" ở đơn đã hoàn thành |
| UC16 | Xem gợi ý cá nhân hóa | Gợi ý dựa trên sở thích và hành vi |

### 3.3. Quản trị viên

| Mã | Use Case | Mô tả ngắn |
|---|---|---|
| UC17 | Đăng nhập quản trị | |
| UC18 | Quản lý sách | Thêm, sửa, ẩn sách; cập nhật ảnh bìa, giá, tồn kho |
| UC19 | Quản lý thể loại | Thêm, sửa, xóa |
| UC20 | Quản lý tác giả | Thêm, sửa, xóa |
| UC21 | Quản lý nhà xuất bản | Thêm, sửa, xóa |
| UC22 | Quản lý đơn hàng | Xem, cập nhật trạng thái đơn |
| UC23 | Quản lý người dùng | Xem, khóa và mở khóa tài khoản |
| UC24 | Quản lý đánh giá | Xem, ẩn đánh giá vi phạm |
| UC25 | Quản lý mô hình gợi ý | Xem trạng thái và lần huấn luyện gần nhất; huấn luyện lại thủ công |
| UC26 | Thống kê | Doanh thu theo thời gian, sách bán chạy, số đơn theo trạng thái |

### 3.4. Hệ thống

| Mã | Use Case | Mô tả ngắn |
|---|---|---|
| UC27 | Ghi nhận hành vi | Lưu hành vi xem, tìm kiếm, yêu thích, thêm giỏ, mua, đánh giá |
| UC28 | Cập nhật mô hình gợi ý | Tính lại TF-IDF khi sách thay đổi; huấn luyện lại SVD định kỳ |

## 4. Trạng thái đơn hàng

`Chờ xác nhận` → `Đã xác nhận` → `Đang giao` → `Hoàn thành`

Đơn có thể chuyển sang `Đã hủy`:
- Khách hàng hủy được khi đơn đang `Chờ xác nhận`.
- Quản trị viên hủy được khi đơn đang `Chờ xác nhận` hoặc `Đã xác nhận`.

Chi tiết chuyển trạng thái: `03-api.md` mục 10.2.

## 5. Quy tắc nghiệp vụ

### Tài khoản
- **BR01:** Email là duy nhất, dùng để đăng nhập.
- **BR02:** Tài khoản bị khóa không thể đăng nhập; các phiên đang mở bị vô hiệu hóa ngay (`03-api.md` mục 1.2).

### Giỏ hàng và đặt hàng
- **BR03:** Giỏ hàng của khách vãng lai lưu trên trình duyệt. Khi đăng nhập, giỏ được gộp vào giỏ của tài khoản.
- **BR04:** Số lượng trong giỏ không vượt quá tồn kho. Sách hết hàng hoặc bị ẩn không thể thêm vào giỏ.
- **BR05:** Phải đăng nhập mới đặt được hàng. Khách vãng lai bấm "Đặt hàng" thì được chuyển đến trang đăng nhập.
- **BR06:** Chỉ hỗ trợ thanh toán khi nhận hàng (COD).
- **BR07:** Đặt hàng thì trừ tồn kho; hủy đơn thì hoàn lại tồn kho.
- **BR08:** Giá sách được lưu vào đơn tại thời điểm đặt, không đổi khi giá sách thay đổi sau đó.
- **BR09:** Khách hàng chỉ hủy được đơn ở trạng thái `Chờ xác nhận`.

### Yêu thích và đánh giá
- **BR10:** Phải đăng nhập mới thêm được sách yêu thích. Khách vãng lai bấm "Yêu thích" thì được chuyển đến trang đăng nhập.
- **BR11:** Chỉ đánh giá được sách nằm trong đơn hàng `Hoàn thành`. Mỗi khách hàng đánh giá mỗi sách một lần, có thể sửa.

### Sách
- **BR12:** Không xóa sách, chỉ ẩn (`is_active = FALSE`). Sách bị ẩn không hiển thị và không được gợi ý.

### Gợi ý
- **BR13:** Thể loại quan tâm của khách vãng lai lưu trên trình duyệt và được chuyển vào tài khoản khi đăng ký. Khi đăng nhập, nếu tài khoản khách hàng chưa có thể loại quan tâm thì thể loại đang lưu trên trình duyệt cũng được chuyển vào tài khoản.
- **BR14:** Hành vi được ghi nhận vào CSDL đối với khách hàng đã đăng nhập (không ghi hành vi của tài khoản quản trị). Lịch sử tìm kiếm của khách vãng lai lưu trên trình duyệt.
- **BR15:** Không gợi ý sách đã mua, sách bị ẩn hoặc hết hàng. Ở trang giỏ hàng, không gợi ý sách đã có trong giỏ.
- **BR16:** Khi không đủ dữ liệu để gợi ý, hệ thống hiển thị sách bán chạy và sách được đánh giá cao.

## 6. Yêu cầu phi chức năng

- **Bảo mật:** mật khẩu được mã hóa; xác thực bằng JWT; phân quyền theo vai trò; giới hạn tần suất theo IP để chống dò mật khẩu và tạo tài khoản hàng loạt (đăng nhập 10 lần/phút, đăng ký 5 lần/phút, vượt quá trả 429 `TOO_MANY_REQUESTS`).
- **Hiệu năng:** kết quả gợi ý được lưu sẵn (cache) để trả về nhanh; gợi ý khi đang nhập phản hồi gần như tức thời.
- **Giao diện:** tiếng Việt, hiển thị tốt trên máy tính và điện thoại (responsive).
- **Triển khai:** chạy toàn bộ hệ thống bằng một lệnh `docker compose up`.

## 7. Ngoài phạm vi

- Quên mật khẩu, khôi phục mật khẩu qua email.
- Đăng nhập bằng tài khoản mạng xã hội (Google, Facebook).
- Thanh toán trực tuyến, kết nối đơn vị vận chuyển.
- Mã giảm giá, khuyến mãi.
- Ứng dụng di động.

## 8. Hướng mở rộng (nếu còn thời gian)

- Tích hợp thanh toán VNPay ở môi trường thử nghiệm (sandbox).
