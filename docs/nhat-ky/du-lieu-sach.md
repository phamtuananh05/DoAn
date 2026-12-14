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

### 1. Nhà xuất bản: kém chắc chắn nhất (nên kiểm tra trước)

| Sách | Đang ghi | Ghi chú |
|---|---|---|
| Freakonomics - Kinh Tế Học Hài Hước (từ file mẫu) | NXB Lao Động | Không tìm được bản Việt |
| Quốc Gia Khởi Nghiệp (từ file mẫu) | NXB Thế Giới | Có thể là Alpha Books |
| Tâm Lý Học Về Tiền | NXB Dân Trí | Đoán, chưa xác minh |
| Lược Sử Vạn Vật | NXB Dân Trí | Đoán, có thể là Nhã Nam |
| Steve Jobs (Walter Isaacson) | NXB Trẻ | Có thể là Alpha Books |
| Nhà Đầu Tư Thông Minh | NXB Thế Giới | Chưa xác minh |
| Khởi Nghiệp Tinh Gọn | NXB Trẻ | Chưa xác minh |
| Thay Đổi Tí Hon Hiệu Quả Bất Ngờ | Alpha Books | Tên sách đã xác minh, NXB chưa |
| Sức Mạnh Của Thói Quen; Trí Tuệ Cảm Xúc; Phi Lý Trí | Alpha Books | Chưa xác minh |
| 7 Thói Quen Hiệu Quả | NXB Tổng hợp TP.HCM | Bản dịch do Trường Doanh nhân PACE phát hành; NXB liên kết chưa rõ |
| Nghĩ Giàu Và Làm Giàu; Người Giàu Có Nhất Thành Babylon; Bí Mật Tư Duy Triệu Phú | NXB Tổng hợp TP.HCM | Chưa xác minh |
| Mật Mã Da Vinci; Thiên Thần Và Ác Quỷ; Hỏa Ngục | Bách Việt | Ấn bản 2006 của "Mật Mã Da Vinci" do NXB Văn hóa - Thông tin in |
| Homo Deus; 21 Bài Học Cho Thế Kỷ 21; Súng, Vi Trùng Và Thép | NXB Thế Giới | Chưa xác minh |
| Charlie Và Nhà Máy Sôcôla; Matilda | NXB Trẻ | Chưa xác minh |
| Sự Im Lặng Của Bầy Cừu | Nhã Nam | Chưa xác minh |
| Thời Xa Vắng | NXB Phụ Nữ | Chưa xác minh |
| Bến Không Chồng | NXB Hội Nhà Văn | Chưa xác minh |
| Veronika Quyết Chết; Bên Bờ Sông Piedra Tôi Ngồi Khóc | NXB Hội Nhà Văn | Đơn vị phát hành có thể là Nhã Nam |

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
