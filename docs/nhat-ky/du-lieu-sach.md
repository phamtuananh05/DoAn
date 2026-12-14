# Dữ liệu sách `data/books.csv`

## Cách tạo

- File tạo bằng Claude, theo đúng định dạng ở B03 (`docs/05-ke-hoach.md`): UTF-8, có dòng tiêu đề, phân cách bằng dấu phẩy, nhiều tác giả hoặc thể loại ngăn cách bằng `;`.
- **161 đầu sách**, chỉ chọn sách kinh điển, sách bán chạy lâu năm và tác phẩm của các tác giả Việt Nam nổi tiếng. 20 sách đầu trùng với `data/books.sample.csv` và giữ nguyên mô tả của file mẫu (nhập lại thì sách cũ được cập nhật, không tạo bản trùng).
- **`publish_year`, `pages`: để trống toàn bộ.** Mỗi đầu sách có nhiều ấn bản tiếng Việt, năm in và số trang khác nhau, nên không điền được chính xác. Hai cột này không bắt buộc.
- **`description`**: tự viết, 70–95 từ, nói khái quát chủ đề và nội dung chính, không đi vào chi tiết cốt truyện.
- **`price`, `stock`**: giá trị giả định cho cửa hàng thử nghiệm (45.000đ–450.000đ; tồn kho 10–80).
- **`cover_image`**: để trống, frontend hiển thị ảnh giữ chỗ.
- **Tên tác giả nước ngoài** ghi theo dạng Latin phổ biến (ví dụ `Lev Tolstoy`, `Fyodor Dostoevsky`). Một số bản in cũ dùng phiên âm tiếng Việt (`L. Tôn-xtôi`...).

### Xác minh bằng tìm kiếm web

Đã dùng công cụ tìm kiếm web để kiểm tra khoảng 18 mục kém chắc chắn nhất. Công cụ này chạy từ máy chủ ở Mỹ, nên phần lớn kết quả chỉ ra bản tiếng Anh và hầu như **không xác minh được nhà xuất bản của bản tiếng Việt**. Kết quả:

| Mục | Kết quả | Xử lý |
|---|---|---|
| *Zero to One* (Peter Thiel) | Bản tiếng Việt tên **"Không Đến Một"**, NXB Trẻ (Goodreads) | Sửa từ tên dự kiến "Từ Không Đến Một" |
| *Atomic Habits* (James Clear) | Tên bản Việt **"Thay Đổi Tí Hon Hiệu Quả Bất Ngờ"** | Dùng tên này |
| *The Lost Symbol* (Dan Brown) | "Biểu Tượng Thất Truyền", NXB Hội Nhà Văn (Open Library) | Dùng NXB Hội Nhà Văn |
| *Cô Gái Có Hình Xăm Rồng* | Ảnh bìa ghi nguồn NXB Phụ Nữ (VnExpress) | Dùng NXB Phụ Nữ |
| *Chiến Lược Đại Dương Xanh* | Alpha Books và NXB Lao Động - Xã Hội | Dùng NXB Lao Động - Xã Hội |
| *Lược Sử Vạn Vật*, *Charlie Và Nhà Máy Sôcôla*, *7 Thói Quen Hiệu Quả* | Xác nhận có bản Việt với tên này; chưa xác nhận NXB | Giữ, đưa vào danh sách kiểm tra |
| *Physics of the Impossible* (Michio Kaku) | Tên bản Việt không thống nhất | **Loại** |
| *Influence* (Robert Cialdini) | Không tìm thấy tên bản Việt | **Loại** |
| *Silent Spring* (Rachel Carson) | Có hai tên "Mùa xuân vắng lặng" và "Mùa xuân im lặng" | **Loại** |
| *Xứ Đàng Trong* (Li Tana) | Không xác nhận được bản dịch | **Loại** |

## Phân bố

### Theo thể loại (79 sách thuộc 2 thể loại)

| Thể loại | Số sách |
|---|---|
| Văn học nước ngoài | 58 |
| Văn học Việt Nam | 47 |
| Kỹ năng sống | 27 |
| Thiếu nhi | 22 |
| Kinh tế | 19 |
| Tâm lý học | 14 |
| Tuổi mới lớn | 14 |
| Trinh thám | 14 |
| Lịch sử | 13 |
| Khoa học | 12 |

### Tác giả có từ 3 cuốn trở lên (15 tác giả)

Nguyễn Nhật Ánh (19); Higashino Keigo, Agatha Christie, Dan Brown (4); Paulo Coelho, Vũ Trọng Phụng, Ngô Tất Tố, Yuval Noah Harari, Stephen Hawking, Robin Sharma, Ernest Hemingway, J.K. Rowling, Haruki Murakami, Gabriel García Márquez, Thích Nhất Hạnh (3).

### Kết quả nhập

| Lệnh | Kết quả |
|---|---|
| `import_books data/books.csv` (lần 1, DB đã có 20 sách mẫu) | 141 sách mới, 20 cập nhật, 0 lỗi, 0 cảnh báo |
| `import_books data/books.csv` (lần 2) | 0 sách mới, 161 cập nhật, 0 lỗi, 0 cảnh báo |
| Đếm trong DB | 161 sách, 10 thể loại, 107 tác giả, 17 nhà xuất bản |

## DANH SÁCH CẦN NGƯỜI DÙNG KIỂM TRA LẠI

Tên sách và tác giả của các mục còn lại tôi khá chắc chắn. Phần kém chắc chắn nhất là **nhà xuất bản / đơn vị phát hành**, vì một đầu sách thường có nhiều ấn bản. Nên tra trên Fahasa, Tiki hoặc trang của nhà xuất bản.

### 1. Nhà xuất bản: còn chờ tra

**a) Còn ghi tên công ty sách thay vì NXB** (31 sách, vi phạm quy ước ở mục "Sửa nhà xuất bản" bên dưới):

| Đang ghi | Sách |
|---|---|
| Nhã Nam (24) | Totto-chan: Cô Bé Bên Cửa Sổ; Chuyện Con Mèo Dạy Hải Âu Bay; Rừng Na Uy; Kafka Bên Bờ Biển; Biên Niên Ký Chim Vặn Dây Cót; Trăm Năm Cô Đơn; Tình Yêu Thời Thổ Tả; Ký Sự Về Một Cái Chết Được Báo Trước; Giết Con Chim Nhại; 1984; Trại Súc Vật; Người Đua Diều; Ngàn Mặt Trời Rực Rỡ; Đại Gia Gatsby; Bắt Trẻ Đồng Xanh; Điều Kỳ Diệu Của Tiệm Tạp Hóa Namiya; Phía Sau Nghi Can X; Bạch Dạ Hành; Ác Ý; Sự Im Lặng Của Bầy Cừu; Tuổi Trẻ Đáng Giá Bao Nhiêu; Dám Bị Ghét; Dám Hạnh Phúc; Vũ Trụ |
| Bách Việt (3) | Mật Mã Da Vinci; Thiên Thần Và Ác Quỷ; Hỏa Ngục |
| Thái Hà Books (3) | Không Diệt Không Sinh Đừng Sợ Hãi; An Lạc Từng Bước Chân; Giận |
| Alpha Books (1) | Trí Tuệ Xúc Cảm |

**b) Đã ghi NXB nhưng chưa xác minh:**

| Sách | Đang ghi |
|---|---|
| Quốc Gia Khởi Nghiệp | NXB Thế Giới |
| Tâm Lý Học Về Tiền | NXB Dân Trí |
| Nhà Đầu Tư Thông Minh | NXB Thế Giới |
| 7 Thói Quen Hiệu Quả | NXB Tổng Hợp TP.HCM |
| Nghĩ Giàu Và Làm Giàu; Người Giàu Có Nhất Thành Babylon; Bí Mật Tư Duy Triệu Phú | NXB Tổng Hợp TP.HCM |
| Homo Deus: Lược Sử Tương Lai; 21 Bài Học Cho Thế Kỷ 21; Súng, Vi Trùng Và Thép | NXB Thế Giới |
| Bến Không Chồng | NXB Hội Nhà Văn |
| Veronika Quyết Chết; Bên Bờ Sông Piedra Tôi Ngồi Khóc | NXB Hội Nhà Văn |

### 2. Nhà xuất bản: các sách kinh điển có nhiều ấn bản

Các sách văn học kinh điển (Việt Nam và nước ngoài) đang ghi `NXB Văn Học` hoặc `NXB Kim Đồng`. Thực tế có nhiều nhà xuất bản cùng in, nên đây là giá trị đại diện chứ không phải duy nhất: Tắt Đèn, Chí Phèo, Truyện Kiều, Những Người Khốn Khổ, Chiến Tranh Và Hòa Bình, Không Gia Đình, Bố Già, Con Chó Của Dòng Họ Baskerville, Những Cuộc Phiêu Lưu Của Tom Sawyer, Alice Ở Xứ Sở Thần Tiên, Những Tấm Lòng Cao Cả, Những Ngày Thơ Ấu, Thương Nhớ Mười Hai...

### 3. Tên sách và tác giả

| Sách | Điểm cần kiểm tra |
|---|---|
| Chí Phèo | Dùng làm tên tuyển tập truyện ngắn Nam Cao (nhiều bản in lấy tên này) |
| Đại Việt Sử Ký Toàn Thư | Tác giả ghi `Ngô Sĩ Liên`, nhưng bộ sử do nhiều sử thần biên soạn |
| Thép Đã Tôi Thế Đấy | Tên tác giả `Nikolai Ostrovsky`; bản in cũ ghi `N. A. Ô-xtơ-rốp-xki` |
| Totto-chan: Cô Bé Bên Cửa Sổ | Tên tác giả `Kuroyanagi Tetsuko` (thứ tự họ trước tên như bìa Nhã Nam) |
| Và Rồi Chẳng Còn Ai | Bản cũ có tên "Mười Người Da Đen Nhỏ" |
| Charlie Và Nhà Máy Sôcôla | Có bản ghi "Sô-cô-la" |
| 7 Thói Quen Hiệu Quả | Bản cũ có tên "7 Thói Quen Của Người Thành Đạt" |

### 4. Mô tả

Mô tả được viết ở mức khái quát. Riêng 20 sách lấy từ file mẫu (B03) vẫn giữ mô tả cũ, trong đó có nhắc tên nhân vật (Mắt Biếc, Tôi Thấy Hoa Vàng Trên Cỏ Xanh).

## Thay đổi sau đó

- Đã xóa `data/books.sample.csv`: `data/books.csv` đã thay thế file này (20 sách đầu trùng nhau). Xóa để tránh việc nhập lại file mẫu ghi đè dữ liệu đã sửa trong `books.csv`. Các chỗ nhắc tới file mẫu trong `CLAUDE.md` và `docs/05-ke-hoach.md` đã được đổi sang `data/books.csv`.

### Sửa nhà xuất bản theo kết quả tra cứu

**Quy ước cột `publisher`:** ghi **nhà xuất bản** (`NXB ...`), không ghi công ty phát hành (Nhã Nam, Alpha Books, Bách Việt...). Tên NXB viết hoa chữ cái đầu mỗi âm tiết, ví dụ `NXB Hội Nhà Văn`, `NXB Tổng Hợp TP.HCM`, `NXB Khoa Học Xã Hội`, `NXB Lao Động - Xã Hội`.

Các thay đổi dưới đây lấy theo **kết quả người dùng tự tra trên Fahasa/Tiki**:

| Sách | Trước | Sau |
|---|---|---|
| Freakonomics - Kinh Tế Học Hài Hước | NXB Lao Động | NXB Lao Động - Xã Hội |
| Lược Sử Vạn Vật | NXB Dân Trí | NXB Khoa Học Xã Hội |
| Steve Jobs | NXB Trẻ | NXB Lao Động |
| Khởi Nghiệp Tinh Gọn | NXB Trẻ | NXB Tổng Hợp TP.HCM |
| Charlie Và Nhà Máy Sôcôla | NXB Trẻ | NXB Kim Đồng |
| Matilda | NXB Trẻ | NXB Kim Đồng |
| Thời Xa Vắng | NXB Phụ Nữ | NXB Văn Học |
| Thay Đổi Tí Hon Hiệu Quả Bất Ngờ | Alpha Books | NXB Thế Giới |
| Sức Mạnh Của Thói Quen | Alpha Books | NXB Lao Động - Xã Hội |
| Phi Lý Trí | Alpha Books | NXB Lao Động |
| Trí Tuệ Cảm Xúc (đổi **tên sách**) | Trí Tuệ Cảm Xúc | **Trí Tuệ Xúc Cảm** (đúng tên trên bìa bản Alpha Books; NXB vẫn chờ tra) |

Chuẩn hóa viết hoa: `NXB Tổng hợp TP.HCM` → `NXB Tổng Hợp TP.HCM` (12 sách), `NXB Khoa học Xã hội` → `NXB Khoa Học Xã Hội`. Danh sách còn chờ tra: mục 1 của "DANH SÁCH CẦN NGƯỜI DÙNG KIỂM TRA LẠI".

**Làm mới DB phát triển:** `docker compose down -v`, `up -d`, `migrate`, `import_books data/books.csv` (161 sách mới, 0 lỗi, 0 cảnh báo), `create_admin`, tạo lại tài khoản khách thử (tài khoản khách thử lấy từ DEMO_CUSTOMER_* trong .env). DB sau khi làm mới: 161 sách, 10 thể loại, 107 tác giả, 17 nhà xuất bản. Đăng nhập khách thử qua `/api/auth/login` trả 200. `down -v` xóa cả volume `node_modules` của frontend nên đã chạy lại `npm install`.
