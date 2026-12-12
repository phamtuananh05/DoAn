# Thiết kế cơ chế gợi ý sách

> Các trọng số và ngưỡng trong tài liệu này là **giá trị khởi đầu**, khai báo tập trung trong `settings.RECOMMENDER` (mục 12) và được tinh chỉnh khi đánh giá thuật toán.

## 1. Tổng quan

Hệ thống gồm 5 thành phần gợi ý:

| Thành phần | Mô tả | Dùng khi |
|---|---|---|
| **Content-based (CB)** | TF-IDF trên nội dung sách, đo độ tương đồng Cosine | Luôn dùng được, kể cả khi ít dữ liệu |
| **Collaborative (CF)** | SVD trên ma trận người dùng × sách | Khi hệ thống và người dùng có đủ dữ liệu |
| **Hybrid** | Kết hợp điểm CB và CF theo trọng số động | Gợi ý cá nhân hóa cho khách hàng |
| **Popularity** | Sách bán chạy, sách đánh giá cao | Khách vãng lai, khách mới, phương án dự phòng |
| **Preference** | Lọc theo thể loại quan tâm đã chọn | Khách vãng lai và khách mới |

**Chuỗi dự phòng:** Hybrid → CB → Preference → Popularity. Nếu một bước không đủ kết quả, hệ thống bổ sung từ bước sau, để không bao giờ trả về danh sách rỗng (BR16).

## 2. Dữ liệu đầu vào

### 2.1. Điểm quy đổi hành vi

Mỗi hành vi trong `user_interactions` được quy đổi thành điểm quan tâm trên thang 1–5:

| Hành vi (`type`) | Điểm |
|---|---|
| `view` (xem 1–2 lần) | 1 |
| `view` (xem từ 3 lần trở lên) | 2 |
| `wishlist` | 3 |
| `cart` | 3 |
| `purchase` | 5 |
| `rating` | Bằng số sao (1–5) |

Hành vi tìm kiếm không gắn với một cuốn sách cụ thể nên không đưa vào ma trận, chỉ dùng cho gợi ý tìm kiếm (mục 8).

Không áp dụng giảm trọng số theo thời gian (time decay).

### 2.2. Điểm tổng hợp cho mỗi cặp (người dùng, sách)

- Nếu người dùng **đã đánh giá** sách: điểm = số sao, vì đây là phản hồi rõ ràng nhất.
- Nếu **chưa đánh giá**: điểm = **giá trị lớn nhất** trong các hành vi đã có. Ví dụ đã xem và đã mua thì điểm là 5.

Kết quả là ma trận `R[user, book]` thang 1–5, dùng làm đầu vào cho SVD và để tạo hồ sơ sở thích cho CB.

## 3. Content-based Filtering (TF-IDF)

### 3.1. Biểu diễn sách

Mỗi sách được ghép thành một văn bản. Các trường quan trọng được lặp lại để tăng trọng số:

```
văn bản = tên sách ×2 + tác giả ×3 + thể loại ×3 + nhà xuất bản ×1 + mô tả ×1
```

Chỉ đưa vào mô hình các sách có `is_active = TRUE`.

### 3.2. Tiền xử lý tiếng Việt

- Chuyển chữ thường, bỏ dấu câu, ký tự đặc biệt, khoảng trắng thừa.
- Loại bỏ từ dừng tiếng Việt (danh sách lưu trong `recommendations/data/vi_stopwords.txt`).
- Tách từ theo **n-gram âm tiết (1, 2)**, không dùng thư viện tách từ. Ví dụ "nhân tâm" → `nhân`, `tâm`, `nhân tâm`.

### 3.3. Vector hóa

```python
TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.8, sublinear_tf=True)
```

### 3.4. Sách tương tự (sách – sách)

- Tính Cosine Similarity giữa tất cả các cặp sách.
- Lưu sẵn **top 50 sách tương tự** cho mỗi sách.

### 3.5. Hồ sơ sở thích người dùng

- Hồ sơ = trung bình có trọng số của vector TF-IDF các sách người dùng đã tương tác. Trọng số là điểm ở mục 2.2. Chỉ lấy **30 tương tác gần nhất**.
- Nếu người dùng có thể loại quan tâm, cộng thêm vector của tên các thể loại đó vào hồ sơ.
- Điểm CB của một sách = Cosine(hồ sơ người dùng, vector sách).

## 4. Collaborative Filtering (SVD)

### 4.1. Mô hình

- Thư viện **Surprise**, thuật toán `SVD`, thang điểm `Reader(rating_scale=(1, 5))`.
- Tham số khởi đầu: `n_factors=50`, `n_epochs=20`, `lr_all=0.005`, `reg_all=0.02`. Tinh chỉnh bằng `GridSearchCV` khi đánh giá.
- Kết quả huấn luyện gồm:
  - **Vector người dùng** `p_u` và **vector sách** `q_i`.
  - Điểm dự đoán `r̂(u, i)` cho cặp người dùng – sách chưa tương tác.

### 4.2. Cách dùng kết quả theo tình huống

| Tình huống | Cách tính | Loại |
|---|---|---|
| Gợi ý *"Dành cho bạn"* | Dự đoán `r̂(u, i)` cho các sách chưa tương tác, lấy điểm cao nhất | Người dùng – sách |
| *"Người đọc sách này cũng thích"* | Cosine giữa `q_i` của sách đang xem và `q_j` của các sách khác | Sách – sách |

### 4.3. Điều kiện sử dụng

- **Toàn hệ thống:** chỉ huấn luyện SVD khi có ít nhất **50 người dùng** và **1.000 cặp (người dùng, sách)**. Chưa đủ thì bỏ qua CF.
- **Từng người dùng:** chỉ dùng CF khi người dùng có trong dữ liệu huấn luyện và đã tương tác với ít nhất **5 sách**.
- **Từng sách:** chỉ dùng gợi ý sách – sách của CF khi sách có ít nhất **5 người dùng** tương tác. Nếu không, dùng gợi ý sách – sách của CB.

## 5. Hybrid Filtering

### 5.1. Công thức

```
score(u, i) = α × CB_norm(u, i) + (1 − α) × CF_norm(u, i)
```

`CB_norm` và `CF_norm` được chuẩn hóa Min-Max về [0, 1] trong tập ứng viên của từng người dùng.

### 5.2. Trọng số động theo số sách người dùng đã tương tác (n)

| Điều kiện | α (trọng số CB) | Ý nghĩa |
|---|---|---|
| n < 5, hoặc chưa có mô hình SVD | 1,0 | Chỉ dùng Content-based |
| 5 ≤ n < 20 | 0,7 | Ưu tiên Content-based |
| n ≥ 20 | 0,4 | Ưu tiên Collaborative |

### 5.3. Quy trình tạo danh sách gợi ý cá nhân hóa

1. Lấy **tập ứng viên**: top 100 theo CB ∪ top 100 theo CF.
2. Loại bỏ theo BR15: sách đã mua, bị ẩn, hết hàng.
3. Tính điểm Hybrid và sắp xếp giảm dần.
4. Không quá **3 sách cùng tác giả** trong một danh sách, để tăng tính đa dạng.
5. Thiếu kết quả thì bổ sung theo chuỗi dự phòng (mục 1).

## 6. Popularity và Preference

### 6.1. Sách bán chạy

Sắp xếp theo `books.sold_count` giảm dần.

### 6.2. Sách đánh giá cao (Bayesian Average)

Để sách chỉ có 1 đánh giá 5 sao không vượt sách có 100 đánh giá 4,8 sao:

```
điểm = (C × m + rating_count × avg_rating) / (C + rating_count)
```

`m` là điểm trung bình toàn hệ thống, `C = 5`.

### 6.3. Gợi ý theo thể loại quan tâm

Sách thuộc các thể loại đã chọn, xếp theo:

```
điểm phổ biến = 0,5 × chuẩn hóa(sold_count) + 0,5 × chuẩn hóa(điểm Bayesian)
```

## 7. Gợi ý theo vị trí hiển thị

| Vị trí | Khách hàng (đã đăng nhập) | Khách vãng lai, khách mới | Số lượng |
|---|---|---|---|
| Trang chủ – *"Dành cho bạn"* | Hybrid (mục 5) | Preference; nếu chưa chọn thể loại thì Popularity | 12 |
| Trang chủ – *"Bán chạy"*, *"Đánh giá cao"* | Popularity | Popularity | 12 |
| Chi tiết sách – *"Sách tương tự"* | CB sách – sách | CB sách – sách | 8 |
| Chi tiết sách – *"Người đọc sách này cũng thích"* | CF sách – sách (dự phòng: CB) | CF sách – sách (dự phòng: CB) | 8 |
| Giỏ hàng – *"Có thể bạn cần thêm"* | Gộp sách tương tự của các sách trong giỏ, xếp lại theo điểm Hybrid | Gộp sách tương tự của các sách trong giỏ | 6 |
| Kết quả tìm kiếm – *"Có thể bạn cũng thích"* | Sách tương tự với 3 kết quả đầu, xếp lại theo điểm Hybrid | Sách tương tự với 3 kết quả đầu | 6 |

Mọi danh sách đều loại bỏ sách đang xem, sách bị ẩn, hết hàng. Ở giỏ hàng loại thêm sách đã có trong giỏ (BR15).

## 8. Gợi ý trong tìm kiếm

**Chuẩn hóa từ khóa:** chuyển chữ thường, bỏ khoảng trắng thừa. Khi so khớp, so sánh cả **bản không dấu**, để "dac nhan tam" vẫn tìm được "Đắc Nhân Tâm". Dùng extension `unaccent` của PostgreSQL.

| Trạng thái | Xử lý |
|---|---|
| **1. Chưa nhập** (nhấn vào ô tìm kiếm) | • 5 từ khóa gần nhất: khách hàng lấy từ `search_logs`, khách vãng lai lấy từ trình duyệt<br>• 8 từ khóa phổ biến trong 7 ngày (chỉ tính lượt có `result_count > 0`)<br>• 4 sách gợi ý như mục *"Dành cho bạn"* |
| **2. Đang nhập** (từ 2 ký tự, chờ 300 ms sau lần gõ cuối) | • Tối đa 5 sách, 3 tác giả, 3 thể loại có tên chứa từ khóa (không phân biệt dấu)<br>• Ưu tiên khớp phần đầu, sau đó theo `sold_count`. Khách hàng được cộng điểm cho sách thuộc thể loại quan tâm |
| **3. Có kết quả** | • Độ liên quan = Cosine(vector TF-IDF của từ khóa, vector sách), cộng thêm điểm khi khớp chính xác tên sách hoặc tác giả<br>• Chỉ lấy sách có độ liên quan ≥ 0,05<br>• Khách hàng: `điểm cuối = liên quan + 0,1 × điểm Hybrid`, để sở thích chỉ ảnh hưởng thứ tự giữa các kết quả gần nhau<br>• Kèm mục *"Có thể bạn cũng thích"* (mục 7) |
| **4. Không có kết quả** | • Gợi ý từ khóa gần đúng bằng **RapidFuzz**, so với tên sách, tác giả, thể loại, ngưỡng ≥ 80: *"Có phải bạn muốn tìm: …"*<br>• Hạ ngưỡng liên quan xuống 0,02 để tìm sách có nội dung gần<br>• Vẫn không có thì hiển thị sách bán chạy |

Mỗi lượt tìm (trạng thái 3, 4) được ghi vào `search_logs`.

## 9. Cập nhật mô hình và bộ nhớ đệm

### 9.1. Huấn luyện

| Mô hình | Khi nào | Cách chạy |
|---|---|---|
| TF-IDF | Khi sách được thêm, sửa nội dung, ẩn hoặc hiện; gộp các thay đổi trong 5 phút thành một lần chạy | Tác vụ Celery |
| TF-IDF, SVD | **Tự động hằng ngày lúc 02:00** | Celery Beat |
| TF-IDF, SVD | Quản trị viên bấm **"Huấn luyện lại ngay"** trong trang quản trị (UC25) | Tác vụ Celery |

- Nút "Huấn luyện lại ngay" dùng để demo: chạy ngay, trang quản trị hiển thị trạng thái (`running` / `success` / `failed`), thời gian chạy và các chỉ số của lần huấn luyện.
- Không cho chạy hai lần huấn luyện cùng loại cùng lúc. Nếu đang có lần chạy `running`, nút bị vô hiệu hóa.
- Mỗi lần huấn luyện ghi một dòng vào `model_training_runs`.
- Mô hình lưu ở `artifacts/<loại>/<thời gian>.joblib`. Hệ thống chỉ chuyển sang mô hình mới khi huấn luyện **thành công**; nếu lỗi thì giữ mô hình cũ.

### 9.2. Bộ nhớ đệm (Redis)

| Khóa | Nội dung | Hết hạn / xóa khi |
|---|---|---|
| `rec:user:{id}:home` | Danh sách *"Dành cho bạn"* | 1 giờ; xóa khi người dùng mua, đánh giá, yêu thích hoặc đổi thể loại quan tâm |
| `rec:book:{id}:similar_cb` | Sách tương tự (CB) | Khi huấn luyện lại TF-IDF |
| `rec:book:{id}:similar_cf` | Sách tương tự (CF) | Khi huấn luyện lại SVD |
| `rec:popular:*` | Bán chạy, đánh giá cao | 10 phút |
| `search:popular_keywords` | Từ khóa phổ biến | 10 phút |

Việc xóa bộ nhớ đệm khi người dùng có hành vi mới giúp phần CB phản ánh hành vi gần như tức thời, dù SVD chỉ cập nhật hằng ngày.

## 10. Dữ liệu mô phỏng

Script `python manage.py generate_simulated_data`:

- Tạo **300 khách hàng giả**, mỗi người thích ngẫu nhiên 1–3 thể loại.
- Mỗi người có **10–60 lượt tương tác**, trong đó **80%** thuộc thể loại yêu thích.
- Tạo hành vi theo phễu: xem → (40%) yêu thích hoặc thêm giỏ → (50%) mua → (60%) đánh giá.
- Sách thuộc thể loại yêu thích được đánh giá 4–5 sao; sách khác 2–4 sao.
- Toàn bộ dữ liệu có `is_simulated = TRUE`, xóa được bằng `python manage.py clear_simulated_data`.

## 11. Đánh giá thuật toán

Script `python manage.py evaluate_recommender`:

- **Chia dữ liệu:** với mỗi người dùng, 80% tương tác cũ nhất làm tập huấn luyện, 20% mới nhất làm tập kiểm tra.
- **Chỉ số:**
  - **RMSE:** sai số dự đoán điểm của SVD.
  - **Precision@10, Recall@10:** độ chính xác của danh sách 10 gợi ý. Sách trong tập kiểm tra có điểm ≥ 3 được coi là phù hợp.
- **So sánh 4 phương pháp:** Popularity (mốc so sánh), CB, CF, Hybrid.
- Kết quả xuất ra bảng (CSV) và biểu đồ (PNG) trong `reports/` để đưa vào Chương 3.

## 12. Tham số cấu hình

Toàn bộ tham số khai báo tập trung trong `settings.RECOMMENDER`:

| Tham số | Giá trị khởi đầu |
|---|---|
| Điểm quy đổi hành vi | Mục 2.1 |
| Số tương tác gần nhất cho hồ sơ CB | 30 |
| Số sách tương tự lưu sẵn mỗi sách | 50 |
| Tham số SVD | `n_factors=50`, `n_epochs=20`, `lr_all=0.005`, `reg_all=0.02` |
| Ngưỡng huấn luyện SVD | 50 người dùng, 1.000 cặp |
| Ngưỡng dùng CF cho người dùng / sách | 5 sách / 5 người dùng |
| Trọng số α | 1,0 / 0,7 / 0,4 (ngưỡng n: 5 và 20) |
| Số ứng viên mỗi phương pháp | 100 |
| Số sách tối đa cùng tác giả | 3 |
| Hằng số Bayesian `C` | 5 |
| Ngưỡng liên quan tìm kiếm | 0,05 (dự phòng 0,02) |
| Hệ số cá nhân hóa kết quả tìm kiếm | 0,1 |
| Ngưỡng RapidFuzz | 80 |
| Giờ huấn luyện định kỳ | 02:00 |
