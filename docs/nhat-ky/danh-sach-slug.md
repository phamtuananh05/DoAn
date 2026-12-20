# Danh sách slug sách (đặt tên ảnh bìa)

Đặt tên mỗi ảnh gốc theo cột **slug**, đuôi `.jpg`, `.png` hoặc `.webp`, ví dụ `dac-nhan-tam.jpg`. Sau đó chạy:

```bash
python backend/scripts/prepare_covers.py <thư mục ảnh gốc>   # ghi data/covers/<slug>.jpg (2:3, rộng 600px)
docker compose exec backend python manage.py import_covers --dry-run
docker compose exec backend python manage.py import_covers
```

- Slug sinh từ tên sách khi nhập `data/books.csv` (161 slug, không có hậu tố trùng), nên giống nhau trên mọi máy nhập cùng file CSV.
- `prepare_covers.py` đọc cột slug của bảng này để báo file sai tên và sách chưa có ảnh.
- Sách thêm sau này: xem slug ở trang quản trị (đường dẫn trang chi tiết sách).

| STT | slug | Tên sách | Tác giả |
|---|---|---|---|
| 1 | `dac-nhan-tam` | Đắc Nhân Tâm | Dale Carnegie |
| 2 | `quang-ganh-lo-di-va-vui-song` | Quẳng Gánh Lo Đi Và Vui Sống | Dale Carnegie |
| 3 | `toi-thay-hoa-vang-tren-co-xanh` | Tôi Thấy Hoa Vàng Trên Cỏ Xanh | Nguyễn Nhật Ánh |
| 4 | `mat-biec` | Mắt Biếc | Nguyễn Nhật Ánh |
| 5 | `cho-toi-xin-mot-ve-di-tuoi-tho` | Cho Tôi Xin Một Vé Đi Tuổi Thơ | Nguyễn Nhật Ánh |
| 6 | `nha-gia-kim` | Nhà Giả Kim | Paulo Coelho |
| 7 | `de-men-phieu-luu-ky` | Dế Mèn Phiêu Lưu Ký | Tô Hoài |
| 8 | `so-do` | Số Đỏ | Vũ Trọng Phụng |
| 9 | `tu-duy-nhanh-va-cham` | Tư Duy Nhanh Và Chậm | Daniel Kahneman |
| 10 | `freakonomics-kinh-te-hoc-hai-huoc` | Freakonomics - Kinh Tế Học Hài Hước | Steven D. Levitt, Stephen J. Dubner |
| 11 | `quoc-gia-khoi-nghiep` | Quốc Gia Khởi Nghiệp | Dan Senor, Saul Singer |
| 12 | `sapiens-luoc-su-loai-nguoi` | Sapiens: Lược Sử Loài Người | Yuval Noah Harari |
| 13 | `luoc-su-thoi-gian` | Lược Sử Thời Gian | Stephen Hawking |
| 14 | `nha-lanh-dao-khong-chuc-danh` | Nhà Lãnh Đạo Không Chức Danh | Robin Sharma |
| 15 | `hoang-tu-be` | Hoàng Tử Bé | Antoine de Saint-Exupéry |
| 16 | `cha-giau-cha-ngheo` | Cha Giàu Cha Nghèo | Robert Kiyosaki |
| 17 | `viet-nam-su-luoc` | Việt Nam Sử Lược | Trần Trọng Kim |
| 18 | `nhat-ky-dang-thuy-tram` | Nhật Ký Đặng Thùy Trâm | Đặng Thùy Trâm |
| 19 | `tren-duong-bang` | Trên Đường Băng | Tony Buổi Sáng |
| 20 | `ong-gia-va-bien-ca` | Ông Già Và Biển Cả | Ernest Hemingway |
| 21 | `tat-den` | Tắt Đèn | Ngô Tất Tố |
| 22 | `leu-chong` | Lều Chõng | Ngô Tất Tố |
| 23 | `viec-lang` | Việc Làng | Ngô Tất Tố |
| 24 | `chi-pheo` | Chí Phèo | Nam Cao |
| 25 | `song-mon` | Sống Mòn | Nam Cao |
| 26 | `giong-to` | Giông Tố | Vũ Trọng Phụng |
| 27 | `vo-de` | Vỡ Đê | Vũ Trọng Phụng |
| 28 | `doan-tuyet` | Đoạn Tuyệt | Nhất Linh |
| 29 | `ganh-hang-hoa` | Gánh Hàng Hoa | Khái Hưng, Nhất Linh |
| 30 | `hon-buom-mo-tien` | Hồn Bướm Mơ Tiên | Khái Hưng |
| 31 | `nhung-ngay-tho-au` | Những Ngày Thơ Ấu | Nguyên Hồng |
| 32 | `bi-vo` | Bỉ Vỏ | Nguyên Hồng |
| 33 | `noi-buon-chien-tranh` | Nỗi Buồn Chiến Tranh | Bảo Ninh |
| 34 | `thoi-xa-vang` | Thời Xa Vắng | Lê Lựu |
| 35 | `canh-dong-bat-tan` | Cánh Đồng Bất Tận | Nguyễn Ngọc Tư |
| 36 | `truyen-kieu` | Truyện Kiều | Nguyễn Du |
| 37 | `vang-bong-mot-thoi` | Vang Bóng Một Thời | Nguyễn Tuân |
| 38 | `thuong-nho-muoi-hai` | Thương Nhớ Mười Hai | Vũ Bằng |
| 39 | `gio-dau-mua` | Gió Đầu Mùa | Thạch Lam |
| 40 | `ha-noi-bam-sau-pho-phuong` | Hà Nội Băm Sáu Phố Phường | Thạch Lam |
| 41 | `ben-khong-chong` | Bến Không Chồng | Dương Hướng |
| 42 | `hoang-le-nhat-thong-chi` | Hoàng Lê Nhất Thống Chí | Ngô Gia Văn Phái |
| 43 | `mai-mai-tuoi-hai-muoi` | Mãi Mãi Tuổi Hai Mươi | Nguyễn Văn Thạc |
| 44 | `dat-rung-phuong-nam` | Đất Rừng Phương Nam | Đoàn Giỏi |
| 45 | `tuoi-tho-du-doi` | Tuổi Thơ Dữ Dội | Phùng Quán |
| 46 | `que-noi` | Quê Nội | Võ Quảng |
| 47 | `co-gai-den-tu-hom-qua` | Cô Gái Đến Từ Hôm Qua | Nguyễn Nhật Ánh |
| 48 | `ngoi-khoc-tren-cay` | Ngồi Khóc Trên Cây | Nguyễn Nhật Ánh |
| 49 | `ha-do` | Hạ Đỏ | Nguyễn Nhật Ánh |
| 50 | `con-chut-gi-de-nho` | Còn Chút Gì Để Nhớ | Nguyễn Nhật Ánh |
| 51 | `bay-buoc-toi-mua-he` | Bảy Bước Tới Mùa Hè | Nguyễn Nhật Ánh |
| 52 | `cay-chuoi-non-di-giay-xanh` | Cây Chuối Non Đi Giày Xanh | Nguyễn Nhật Ánh |
| 53 | `ngay-xua-co-mot-chuyen-tinh` | Ngày Xưa Có Một Chuyện Tình | Nguyễn Nhật Ánh |
| 54 | `dao-mong-mo` | Đảo Mộng Mơ | Nguyễn Nhật Ánh |
| 55 | `trai-hoa-vang` | Trại Hoa Vàng | Nguyễn Nhật Ánh |
| 56 | `ban-co-nam-cho-ngoi` | Bàn Có Năm Chỗ Ngồi | Nguyễn Nhật Ánh |
| 57 | `phong-tro-ba-nguoi` | Phòng Trọ Ba Người | Nguyễn Nhật Ánh |
| 58 | `la-nam-trong-la` | Lá Nằm Trong Lá | Nguyễn Nhật Ánh |
| 59 | `co-hai-con-meo-ngoi-ben-cua-so` | Có Hai Con Mèo Ngồi Bên Cửa Sổ | Nguyễn Nhật Ánh |
| 60 | `toi-la-beto` | Tôi Là Bêtô | Nguyễn Nhật Ánh |
| 61 | `lam-ban-voi-bau-troi` | Làm Bạn Với Bầu Trời | Nguyễn Nhật Ánh |
| 62 | `chuc-mot-ngay-tot-lanh` | Chúc Một Ngày Tốt Lành | Nguyễn Nhật Ánh |
| 63 | `totto-chan-co-be-ben-cua-so` | Totto-chan: Cô Bé Bên Cửa Sổ | Kuroyanagi Tetsuko |
| 64 | `chuyen-con-meo-day-hai-au-bay` | Chuyện Con Mèo Dạy Hải Âu Bay | Luis Sepúlveda |
| 65 | `khong-gia-dinh` | Không Gia Đình | Hector Malot |
| 66 | `nhung-cuoc-phieu-luu-cua-tom-sawyer` | Những Cuộc Phiêu Lưu Của Tom Sawyer | Mark Twain |
| 67 | `alice-o-xu-so-than-tien` | Alice Ở Xứ Sở Thần Tiên | Lewis Carroll |
| 68 | `harry-potter-va-hon-da-phu-thuy` | Harry Potter Và Hòn Đá Phù Thủy | J.K. Rowling |
| 69 | `harry-potter-va-phong-chua-bi-mat` | Harry Potter Và Phòng Chứa Bí Mật | J.K. Rowling |
| 70 | `harry-potter-va-ten-tu-nhan-nguc-azkaban` | Harry Potter Và Tên Tù Nhân Ngục Azkaban | J.K. Rowling |
| 71 | `charlie-va-nha-may-socola` | Charlie Và Nhà Máy Sôcôla | Roald Dahl |
| 72 | `matilda` | Matilda | Roald Dahl |
| 73 | `nhung-tam-long-cao-ca` | Những Tấm Lòng Cao Cả | Edmondo De Amicis |
| 74 | `veronika-quyet-chet` | Veronika Quyết Chết | Paulo Coelho |
| 75 | `ben-bo-song-piedra-toi-ngoi-khoc` | Bên Bờ Sông Piedra Tôi Ngồi Khóc | Paulo Coelho |
| 76 | `rung-na-uy` | Rừng Na Uy | Haruki Murakami |
| 77 | `kafka-ben-bo-bien` | Kafka Bên Bờ Biển | Haruki Murakami |
| 78 | `bien-nien-ky-chim-van-day-cot` | Biên Niên Ký Chim Vặn Dây Cót | Haruki Murakami |
| 79 | `tram-nam-co-don` | Trăm Năm Cô Đơn | Gabriel García Márquez |
| 80 | `tinh-yeu-thoi-tho-ta` | Tình Yêu Thời Thổ Tả | Gabriel García Márquez |
| 81 | `ky-su-ve-mot-cai-chet-duoc-bao-truoc` | Ký Sự Về Một Cái Chết Được Báo Trước | Gabriel García Márquez |
| 82 | `giet-con-chim-nhai` | Giết Con Chim Nhại | Harper Lee |
| 83 | `cuon-theo-chieu-gio` | Cuốn Theo Chiều Gió | Margaret Mitchell |
| 84 | `nhung-nguoi-khon-kho` | Những Người Khốn Khổ | Victor Hugo |
| 85 | `nha-tho-duc-ba-paris` | Nhà Thờ Đức Bà Paris | Victor Hugo |
| 86 | `chien-tranh-va-hoa-binh` | Chiến Tranh Và Hòa Bình | Lev Tolstoy |
| 87 | `anna-karenina` | Anna Karenina | Lev Tolstoy |
| 88 | `toi-ac-va-hinh-phat` | Tội Ác Và Hình Phạt | Fyodor Dostoevsky |
| 89 | `kieu-hanh-va-dinh-kien` | Kiêu Hãnh Và Định Kiến | Jane Austen |
| 90 | `doi-gio-hu` | Đồi Gió Hú | Emily Brontë |
| 91 | `thep-da-toi-the-day` | Thép Đã Tôi Thế Đấy | Nikolai Ostrovsky |
| 92 | `bo-gia` | Bố Già | Mario Puzo |
| 93 | `suoi-nguon` | Suối Nguồn | Ayn Rand |
| 94 | `1984` | 1984 | George Orwell |
| 95 | `trai-suc-vat` | Trại Súc Vật | George Orwell |
| 96 | `nguoi-dua-dieu` | Người Đua Diều | Khaled Hosseini |
| 97 | `ngan-mat-troi-ruc-ro` | Ngàn Mặt Trời Rực Rỡ | Khaled Hosseini |
| 98 | `dai-gia-gatsby` | Đại Gia Gatsby | F. Scott Fitzgerald |
| 99 | `bat-tre-dong-xanh` | Bắt Trẻ Đồng Xanh | J.D. Salinger |
| 100 | `chuong-nguyen-hon-ai` | Chuông Nguyện Hồn Ai | Ernest Hemingway |
| 101 | `gia-tu-vu-khi` | Giã Từ Vũ Khí | Ernest Hemingway |
| 102 | `dieu-ky-dieu-cua-tiem-tap-hoa-namiya` | Điều Kỳ Diệu Của Tiệm Tạp Hóa Namiya | Higashino Keigo |
| 103 | `nhat-ky-anne-frank` | Nhật Ký Anne Frank | Anne Frank |
| 104 | `phia-sau-nghi-can-x` | Phía Sau Nghi Can X | Higashino Keigo |
| 105 | `bach-da-hanh` | Bạch Dạ Hành | Higashino Keigo |
| 106 | `ac-y` | Ác Ý | Higashino Keigo |
| 107 | `an-mang-tren-chuyen-tau-toc-hanh-phuong-dong` | Án Mạng Trên Chuyến Tàu Tốc Hành Phương Đông | Agatha Christie |
| 108 | `va-roi-chang-con-ai` | Và Rồi Chẳng Còn Ai | Agatha Christie |
| 109 | `vu-am-sat-ong-roger-ackroyd` | Vụ Ám Sát Ông Roger Ackroyd | Agatha Christie |
| 110 | `an-mang-tren-song-nile` | Án Mạng Trên Sông Nile | Agatha Christie |
| 111 | `mat-ma-da-vinci` | Mật Mã Da Vinci | Dan Brown |
| 112 | `thien-than-va-ac-quy` | Thiên Thần Và Ác Quỷ | Dan Brown |
| 113 | `hoa-nguc` | Hỏa Ngục | Dan Brown |
| 114 | `bieu-tuong-that-truyen` | Biểu Tượng Thất Truyền | Dan Brown |
| 115 | `con-cho-cua-dong-ho-baskerville` | Con Chó Của Dòng Họ Baskerville | Arthur Conan Doyle |
| 116 | `su-im-lang-cua-bay-cuu` | Sự Im Lặng Của Bầy Cừu | Thomas Harris |
| 117 | `co-gai-co-hinh-xam-rong` | Cô Gái Có Hình Xăm Rồng | Stieg Larsson |
| 118 | `7-thoi-quen-hieu-qua` | 7 Thói Quen Hiệu Quả | Stephen R. Covey |
| 119 | `doi-ngan-dung-ngu-dai` | Đời Ngắn Đừng Ngủ Dài | Robin Sharma |
| 120 | `ba-nguoi-thay-vi-dai` | Ba Người Thầy Vĩ Đại | Robin Sharma |
| 121 | `doi-thay-doi-khi-chung-ta-thay-doi` | Đời Thay Đổi Khi Chúng Ta Thay Đổi | Andrew Matthews |
| 122 | `tuoi-tre-dang-gia-bao-nhieu` | Tuổi Trẻ Đáng Giá Bao Nhiêu | Rosie Nguyễn |
| 123 | `ca-phe-cung-tony` | Cà Phê Cùng Tony | Tony Buổi Sáng |
| 124 | `nghi-giau-va-lam-giau` | Nghĩ Giàu Và Làm Giàu | Napoleon Hill |
| 125 | `khong-diet-khong-sinh-dung-so-hai` | Không Diệt Không Sinh Đừng Sợ Hãi | Thích Nhất Hạnh |
| 126 | `an-lac-tung-buoc-chan` | An Lạc Từng Bước Chân | Thích Nhất Hạnh |
| 127 | `gian` | Giận | Thích Nhất Hạnh |
| 128 | `muon-kiep-nhan-sinh` | Muôn Kiếp Nhân Sinh | Nguyên Phong |
| 129 | `hieu-ve-trai-tim` | Hiểu Về Trái Tim | Minh Niệm |
| 130 | `thay-doi-ti-hon-hieu-qua-bat-ngo` | Thay Đổi Tí Hon Hiệu Quả Bất Ngờ | James Clear |
| 131 | `suc-manh-cua-thoi-quen` | Sức Mạnh Của Thói Quen | Charles Duhigg |
| 132 | `hanh-trinh-ve-phuong-dong` | Hành Trình Về Phương Đông | Baird T. Spalding |
| 133 | `di-tim-le-song` | Đi Tìm Lẽ Sống | Viktor E. Frankl |
| 134 | `tri-tue-xuc-cam` | Trí Tuệ Xúc Cảm | Daniel Goleman |
| 135 | `phi-ly-tri` | Phi Lý Trí | Dan Ariely |
| 136 | `tam-ly-hoc-dam-dong` | Tâm Lý Học Đám Đông | Gustave Le Bon |
| 137 | `dam-bi-ghet` | Dám Bị Ghét | Kishimi Ichiro, Koga Fumitake |
| 138 | `dam-hanh-phuc` | Dám Hạnh Phúc | Kishimi Ichiro, Koga Fumitake |
| 139 | `tam-ly-hoc-ve-tien` | Tâm Lý Học Về Tiền | Morgan Housel |
| 140 | `tu-tot-den-vi-dai` | Từ Tốt Đến Vĩ Đại | Jim Collins |
| 141 | `chien-luoc-dai-duong-xanh` | Chiến Lược Đại Dương Xanh | W. Chan Kim, Renée Mauborgne |
| 142 | `khoi-nghiep-tinh-gon` | Khởi Nghiệp Tinh Gọn | Eric Ries |
| 143 | `khong-den-mot` | Không Đến Một | Peter Thiel, Blake Masters |
| 144 | `nha-dau-tu-thong-minh` | Nhà Đầu Tư Thông Minh | Benjamin Graham |
| 145 | `the-gioi-phang` | Thế Giới Phẳng | Thomas L. Friedman |
| 146 | `tai-sao-cac-quoc-gia-that-bai` | Tại Sao Các Quốc Gia Thất Bại | Daron Acemoglu, James A. Robinson |
| 147 | `bi-mat-tu-duy-trieu-phu` | Bí Mật Tư Duy Triệu Phú | T. Harv Eker |
| 148 | `nguoi-giau-co-nhat-thanh-babylon` | Người Giàu Có Nhất Thành Babylon | George S. Clason |
| 149 | `steve-jobs` | Steve Jobs | Walter Isaacson |
| 150 | `homo-deus-luoc-su-tuong-lai` | Homo Deus: Lược Sử Tương Lai | Yuval Noah Harari |
| 151 | `21-bai-hoc-cho-the-ky-21` | 21 Bài Học Cho Thế Kỷ 21 | Yuval Noah Harari |
| 152 | `sung-vi-trung-va-thep` | Súng, Vi Trùng Và Thép | Jared Diamond |
| 153 | `dai-viet-su-ky-toan-thu` | Đại Việt Sử Ký Toàn Thư | Ngô Sĩ Liên |
| 154 | `viet-nam-phong-tuc` | Việt Nam Phong Tục | Phan Kế Bính |
| 155 | `vu-tru-trong-vo-hat-de` | Vũ Trụ Trong Vỏ Hạt Dẻ | Stephen Hawking |
| 156 | `ban-thiet-ke-vi-dai` | Bản Thiết Kế Vĩ Đại | Stephen Hawking, Leonard Mlodinow |
| 157 | `vu-tru` | Vũ Trụ | Carl Sagan |
| 158 | `luoc-su-van-vat` | Lược Sử Vạn Vật | Bill Bryson |
| 159 | `gen-vi-ky` | Gen Vị Kỷ | Richard Dawkins |
| 160 | `nguon-goc-cac-loai` | Nguồn Gốc Các Loài | Charles Darwin |
| 161 | `the-gioi-nhu-toi-thay` | Thế Giới Như Tôi Thấy | Albert Einstein |
