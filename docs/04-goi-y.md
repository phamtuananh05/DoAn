# Thiết kế cơ chế gợi ý sách

> Các trọng số và ngưỡng trong tài liệu này là **giá trị khởi đầu**, khai báo tập trung trong `settings.RECOMMENDER` (mục 12) và được tinh chỉnh khi đánh giá thuật toán.

## 1. Tổng quan

Hệ thống gồm 5 thành phần gợi ý:

| Thành phần | Mô tả | Dùng khi |
|---|---|---|
| **Content-based (CB)** | TF-IDF trên nội dung sách, đo độ tương đồng Cosine | Luôn dùng được, kể cả khi ít dữ liệu |
| **Collaborative (CF)** | Phân rã ma trận người dùng × sách: PureSVD (người dùng – sách) và SVD của Surprise (sách – sách) | Khi hệ thống và người dùng có đủ dữ liệu |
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
| `rating` | Bằng số sao hiện tại (1–5) |

- Số lượt xem đếm trên **toàn bộ thời gian** (số dòng `view` của cặp người dùng – sách).
- **Chống đếm trùng:** không ghi thêm dòng `view` nếu cùng (người dùng, sách) đã có dòng `view` trong `VIEW_DEDUP_MINUTES` phút gần nhất (mặc định 30). Do đó *"xem từ 3 lần"* nghĩa là **3 lần xem cách nhau ít nhất 30 phút**. Lý do: React StrictMode gọi API hai lần ở môi trường phát triển, và tải lại trang không nên làm tăng mức quan tâm. Cách làm: `cache.add("view-dedup:{user_id}:{book_id}", timeout = VIEW_DEDUP_MINUTES phút)` làm cổng chặn nguyên tử trên Redis (chặn hai request gần như đồng thời), sau đó vẫn kiểm tra DB (phòng khi Redis mất dữ liệu). Các hành vi `wishlist`, `cart`, `purchase`, `rating` không áp dụng quy tắc này.
- Mỗi cặp (người dùng, sách) có tối đa một dòng `rating`; sửa đánh giá thì cập nhật dòng đó. Đánh giá bị quản trị viên ẩn vẫn giữ dòng `rating` (chỉ không hiển thị và không tính vào `avg_rating`).
- Không ghi và không dùng hành vi của tài khoản quản trị.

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

- Số lần lặp lấy từ `CB_FIELD_WEIGHTS`. Tác giả và thể loại là tín hiệu "tương tự" mạnh nhất. Tên sách có ích nhưng dễ trùng từ chung. NXB yếu, vì một NXB in nhiều thể loại. Mô tả dài, nên không cần lặp.
- Mỗi trường, và mỗi lần lặp của trường, là một **đoạn** riêng. N-gram chỉ tạo trong từng đoạn, không sinh bigram nối cuối tên sách với đầu tên tác giả.

Chỉ đưa vào mô hình các sách có `is_active = TRUE`.

### 3.2. Tiền xử lý tiếng Việt

- Chuẩn hóa Unicode **NFC**. Văn bản từ CSV, form hay ô tìm kiếm có thể ở dạng NFD (dấu tách rời); không chuẩn hóa thì cùng một chữ thành hai token khác nhau.
- Chuyển chữ thường, bỏ dấu câu, ký tự đặc biệt, khoảng trắng thừa.
- **Giữ dấu thanh** ở bộ CB, vì bỏ dấu sẽ gộp các âm tiết khác nghĩa ("tâm"/"tầm"/"tấm"). Bộ tìm kiếm (mục 8) mới bỏ dấu.
- Loại bỏ từ dừng tiếng Việt (danh sách lưu trong `recommendations/data/vi_stopwords.txt`):
  - **Chỉ loại ở mô tả sách.** Tên sách, tác giả, thể loại, NXB giữ nguyên, để tên như "Không Đến Một" không bị mất chữ. Từ khóa tìm kiếm và tên thể loại quan tâm (hồ sơ, mục 3.5) cũng không bị loại.
  - Loại **trước khi tạo n-gram**, khớp theo nguyên âm tiết, cụm nhiều âm tiết ("có thể", "tuy nhiên") xử lý trước. Vì vậy không dùng tham số `stop_words` của sklearn.
  - Danh sách chỉ gồm hư từ, đại từ, liên từ, phó từ, trợ từ. Không đưa vào những âm tiết thường là một phần của từ có nghĩa, như "thế" (thế giới), "quá" (quá khứ), "sao" (ngôi sao).
- Tách từ theo **n-gram âm tiết (1, 2)**, không dùng thư viện tách từ. Ví dụ "nhân tâm" → `nhân`, `tâm`, `nhân tâm`. Giữ cả âm tiết một ký tự ("y học", "ở"); mẫu mặc định của sklearn bỏ những token này.

### 3.3. Vector hóa

```python
TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.8, sublinear_tf=True)
# Cố định trong code: analyzer tách n-gram theo đoạn (thay token_pattern), lowercase=False, norm="l2"
```

| Tham số | Lý do |
|---|---|
| `ngram_range=(1, 2)` | Âm tiết đơn lẻ mơ hồ; bigram ghép lại thành từ ghép ("nhân tâm") |
| `min_df=1` | Ít sách. Tên tác giả hay bigram đặc trưng có thể chỉ xuất hiện ở 1–2 sách nhưng rất quan trọng |
| `max_df=0.8` | Bỏ term có ở trên 80% sách: lớp lọc từ dừng thứ hai, tự động theo dữ liệu |
| `sublinear_tf=True` | tf = 1 + ln(số lần), để từ lặp nhiều trong mô tả không tăng điểm tuyến tính |
| `norm="l2"` | Cosine chỉ còn là tích vô hướng |

**Hệ số lặp thực tế:** với `sublinear_tf`, một term lặp k lần có tf = 1 + ln(k). Vì vậy lặp ×3 chỉ nặng hơn khoảng **2,1** lần và ×2 khoảng **1,7** lần so với xuất hiện một lần, không phải 3 và 2 lần. Cách làm được giữ nguyên; khi tinh chỉnh `CB_FIELD_WEIGHTS` cần tính theo hệ số này.

### 3.4. Sách tương tự (sách – sách)

- Tính Cosine Similarity giữa tất cả các cặp sách.
- Lưu sẵn **top 50 sách tương tự** cho mỗi sách (chỉ sách có điểm > 0). Cùng điểm thì xếp theo id tăng dần, để kết quả tất định.
- Sách thêm hoặc hiện lại sau lần huấn luyện gần nhất chưa có trong mô hình. Khi cần, văn bản của sách được vector hóa bằng vectorizer đã huấn luyện và so với mọi sách trong mô hình, không chờ huấn luyện lại.
- Danh sách *"Sách tương tự"* (mục 7) đọc top đã lưu (qua bộ nhớ đệm), rồi lọc khi đọc:
  - loại sách đang xem, sách bị ẩn, sách hết hàng, sách khách hàng đã mua (BR15);
  - tối đa 3 sách cùng tác giả, vì tác giả có trọng số cao nên danh sách dễ bị một tác giả chiếm hết.
- Thiếu sách sau khi lọc thì xét tiếp mọi sách có điểm > 0, rồi bổ sung sách bán chạy. Nếu CB không còn sách nào thì `source = "popularity"`.

### 3.5. Hồ sơ sở thích người dùng

- Hồ sơ = trung bình có trọng số của vector TF-IDF các sách người dùng đã tương tác. Trọng số là điểm ở mục 2.2. Chỉ lấy **30 sách khác nhau** có tương tác gần nhất (xếp theo thời gian tương tác mới nhất của từng sách), trong số các sách có trong mô hình.
- **Bỏ sách người dùng đã đánh giá dưới `CB_PROFILE_MIN_RATING` (3) sao**, tức sách bị chê (≤ 2 sao), để hồ sơ không bị kéo về phía chúng. Sách được lọc trước khi lấy 30 sách gần nhất.
- Nếu người dùng có thể loại quan tâm, cộng thêm vector của tên các thể loại đó vào hồ sơ (vector tạo bằng chính `TfidfVectorizer` đã huấn luyện), mỗi thể loại với **trọng số 3**.
- Điểm CB của một sách = Cosine(hồ sơ người dùng, vector sách).

## 4. Collaborative Filtering (SVD)

### 4.1. Mô hình

Một lần huấn luyện `svd` dựng **hai mô hình trên cùng ma trận đã lọc** (mục 4.3) và lưu chung một file (B21d). Lý do có hai mô hình: mục 4.2 và mục 11.6.

**a) SVD của Surprise** (dùng cho gợi ý sách – sách và RMSE):

- Thư viện **Surprise**, thuật toán `SVD`, thang điểm `Reader(rating_scale=(1, 5))`.
- Tham số khởi đầu: `n_factors=50`, `n_epochs=20`, `lr_all=0.005`, `reg_all=0.02`, `random_state=42` (cố định để huấn luyện tất định). Tinh chỉnh bằng `GridSearchCV` khi đánh giá (mục 11.4).
- **Ma trận đầu vào:** điểm mục 2.2 của mọi cặp (người dùng, sách đang bán), gồm cả người dùng thật và người dùng mô phỏng (kể cả tài khoản bị khóa: hành vi đã có vẫn là dữ liệu sở thích). Lọc ở mục 4.3.
- Kết quả huấn luyện gồm:
  - **Vector người dùng** `p_u` và **vector sách** `q_i`, độ lệch `b_u`, `b_i` và trung bình `μ`.
  - Điểm dự đoán `r̂(u, i) = μ + b_u + b_i + q_i·p_u`, cắt về [1, 5] (giống `SVD.predict` của Surprise).
  - **Top 50 sách tương tự** (`SIMILAR_BOOKS_STORED`) cho mỗi sách theo Cosine giữa các `q_i`, chỉ giữ điểm > 0; cùng điểm thì id tăng dần.
- Chỉ số `rmse_train` ghi khi huấn luyện là RMSE của mô hình này trên **chính tập huấn luyện** (mức khớp dữ liệu), không phải kết quả đánh giá; đánh giá trên tập kiểm tra ở mục 11.

**b) PureSVD** (Cremonesi, Koren, Turrin, RecSys 2010; dùng cho điểm CF người dùng – sách):

- Ma trận `R` người dùng × sách: ô có tương tác = 1 (nhị phân, `binary = True`) hoặc điểm mục 2.2 (`binary = False`); **ô trống = 0** (khác Surprise: Surprise chỉ học trên ô đã biết).
- Phân rã `TruncatedSVD(algorithm="arpack")` của scikit-learn (phân rã chính xác, vector khởi tạo theo `random_state` nên tất định), lấy `f` vector suy biến phải đầu tiên `V` (f × số sách).
- **Điểm CF** của người dùng `u` cho sách `i` = phần tử `(u, i)` của `R·Vᵀ·V` (hàng của `u` chiếu lên không gian `f` nhân tố). Điểm không có thang (có thể âm); Hybrid chuẩn hóa Min-Max (mục 5.1) nên dùng trực tiếp được.
- Lưu gọn `R·Vᵀ` (người dùng × f) và `Vᵀ` (sách × f), không lưu cả ma trận tái tạo.
- Tham số `PURESVD_PARAMS`: `n_factors = 10`, `binary = True`, `random_state = 42`, chọn ở B21c trên tập kiểm định (mục 11.6). Số nhân tố thực tế = min(`n_factors`, min(số người dùng, số sách) − 1) (arpack cần nhỏ hơn kích thước ma trận), ghi vào `metrics.puresvd_factors` của lần huấn luyện.

**Lưu trữ:** mô hình lưu dưới dạng mảng numpy (không lưu đối tượng Surprise), nên nạp và dự đoán không cần Surprise. File mô hình cũ (trước B21d, chưa có PureSVD) vẫn nạp được: điểm CF tạm dùng `r̂(u, i)` và ghi log cảnh báo cho tới lần huấn luyện sau.

### 4.2. Cách dùng kết quả theo tình huống

| Tình huống | Cách tính | Loại |
|---|---|---|
| Điểm CF người dùng – sách: *"Dành cho bạn"*, xếp lại gợi ý giỏ hàng và tìm kiếm (qua Hybrid) | Điểm PureSVD `R·Vᵀ·V` cho các sách chưa tương tác, lấy điểm cao nhất | Người dùng – sách |
| *"Người đọc sách này cũng thích"* | Cosine giữa `q_i` (SVD của Surprise) của sách đang xem và `q_j` của các sách khác | Sách – sách |

**Vì sao người dùng – sách dùng PureSVD:** trên tập kiểm định của B21c, `r̂(u, i)` của Surprise xếp hạng kém (biên độ chủ yếu là độ lệch sách `b_i`, nên đẩy sách được ưa thích chung lên cho mọi người); PureSVD học cả ô trống (người dùng **không** tương tác với sách nào) nên phù hợp bài toán top-N. Kết quả trên tập kiểm tra: P@10 của CF tăng từ 0,059 lên 0,296 (mục 11.6).

**Vì sao sách – sách vẫn dùng `q_i` của Surprise:** B21c chỉ đo gợi ý người dùng – sách (P/R của *"Dành cho bạn"*), chưa đo gợi ý sách – sách. Đổi sang vector sách của PureSVD lúc này là thay đổi không có kiểm định; test B16 đã xác nhận `q_i` gom sách cùng nhóm sở thích. **Hướng phát triển:** đánh giá *"Người đọc sách này cũng thích"* bằng Cosine giữa các vector sách của PureSVD (hàng của `Vᵀ`) theo cùng giao thức train'/validation.

### 4.3. Điều kiện sử dụng

- **Lọc ma trận khi huấn luyện (lặp đến khi ổn định):** bỏ người dùng dưới **5 sách** (`CF_MIN_USER_BOOKS`), rồi bỏ sách dưới **5 người dùng** (`CF_MIN_BOOK_USERS`). Bỏ sách có thể làm một người tụt dưới 5 sách, nên lặp lại đến khi không loại thêm được gì. Vì vậy người dùng, sách **có trong mô hình** là đủ điều kiện dùng CF.
- **Toàn hệ thống:** chỉ huấn luyện SVD khi ma trận **sau khi lọc** có ít nhất **50 người dùng** và **1.000 cặp (người dùng, sách)**. Chưa đủ thì lần huấn luyện ghi `failed` (`error_message` nêu số người dùng, số cặp và ngưỡng; ghi kèm `num_users`, `num_books`, `num_interactions`). **Mô hình SVD cũ (nếu có) vẫn được dùng**, theo quy tắc chỉ chuyển mô hình khi huấn luyện thành công. Chưa từng có mô hình thì bỏ qua CF: Hybrid dùng α = 1 (CB), *"Người đọc sách này cũng thích"* dùng CB.
- **Từng người dùng:** chỉ dùng CF khi người dùng có trong mô hình (đã đủ 5 sách lúc huấn luyện). Không có thì điểm CF rỗng, Hybrid dùng α = 1.
- **Từng sách:** chỉ dùng gợi ý sách – sách của CF khi sách có trong mô hình (đủ 5 người dùng lúc huấn luyện). Nếu không, dùng gợi ý sách – sách của CB.

## 5. Hybrid Filtering

### 5.1. Công thức

```
score(u, i) = α × CB_norm(u, i) + (1 − α) × CF_norm(u, i)
```

`CB_norm` và `CF_norm` được chuẩn hóa Min-Max về [0, 1] trong tập ứng viên của từng người dùng.

**Quy ước Min-Max chung** (dùng ở mọi chỗ trong tài liệu này): nếu mọi giá trị trong tập bằng nhau (max = min) thì gán **1,0** cho tất cả.

**Ứng viên thiếu điểm ở một phương pháp** (ví dụ sách dưới 5 người dùng nên không có trong mô hình SVD, hoặc không có nội dung chung với hồ sơ CB): Min-Max tính trên các ứng viên có điểm, ứng viên thiếu nhận **0** cho phần đó. Sách ít dữ liệu vì vậy không được đẩy lên nhờ phần còn thiếu. Bằng điểm thì `id` tăng dần.

### 5.2. Trọng số động theo số sách người dùng đã tương tác (n)

| Điều kiện | α (trọng số CB) | Ý nghĩa |
|---|---|---|
| n = 0 | (không dùng Hybrid) | Khách mới: Preference nếu đã chọn thể loại quan tâm, nếu không thì Popularity |
| 1 ≤ n < 5, hoặc chưa có mô hình SVD, hoặc người dùng không đủ điều kiện CF (mục 4.3) | 1,0 | Chỉ dùng Content-based, `source = "cb"` |
| 5 ≤ n < 20 | 0,5 | CB và CF ngang nhau, `source = "hybrid"` |
| n ≥ 20 | 0,2 | Ưu tiên Collaborative, `source = "hybrid"` |

`source` luôn phản ánh phương pháp thực tế đã dùng (`03-api.md` mục 9).

α của hai nhóm 5–19 sách và ≥ 20 sách chọn ở B21c trên tập kiểm định (lưới 0,0–1,0 bước 0,1, CF là PureSVD; mục 11.6), áp dụng từ B21d. Giá trị khởi đầu trước đó là 0,7 và 0,4 (giữ trong `EVAL_TOPN_REFERENCE_ALPHA` làm mốc so sánh).

### 5.3. Quy trình tạo danh sách gợi ý cá nhân hóa

1. Lấy **tập ứng viên**: top 100 theo CB (điểm > 0) ∪ top 100 theo CF (khi α < 1), chỉ xét sách đang bán, còn hàng và **người dùng chưa tương tác** (xem, yêu thích, giỏ, mua, đánh giá). Sách đã mua (BR15) thuộc nhóm này. Lý do loại sách đã tương tác: CF dự đoán cho sách chưa tương tác (mục 4.2), và hồ sơ CB dựng từ chính các sách đó nên chúng sẽ đứng đầu nếu không loại.
2. Chuẩn hóa Min-Max điểm CB, CF trên tập ứng viên (mục 5.1), tính điểm Hybrid và sắp xếp giảm dần.
3. Không quá **3 sách cùng tác giả** trong một danh sách, để tăng tính đa dạng.
4. Thiếu kết quả thì bổ sung theo chuỗi dự phòng (mục 1): CB trên mọi sách (ngoài top 100) → Preference → Popularity, vẫn loại sách đã tương tác. Hết sách chưa tương tác thì cuối cùng bổ sung theo BR15 (cho phép sách đã tương tác nhưng chưa mua), để danh sách đủ số lượng khi còn sách hợp lệ.

Hồ sơ CB rỗng (ví dụ chỉ tương tác với sách bị chê) nhưng người dùng có CF (α < 1) thì xếp theo CF, `source = "cf"`. Không có cả hai thì chuyển sang Preference.

## 6. Popularity và Preference

Mọi số liệu tính trên **toàn bộ thời gian** (`books.sold_count`, `avg_rating`, `rating_count`), không xét riêng khoảng gần đây. Chỉ xét sách đang bán (`is_active`). Xếp hạng toàn cục lưu bộ nhớ đệm `rec:popular:*` (mục 9.2); lọc BR15 và giới hạn 3 sách/tác giả chạy mỗi lần đọc.

### 6.1. Sách bán chạy

Sắp xếp theo `books.sold_count` giảm dần; bằng nhau thì `id` tăng dần.

### 6.2. Sách đánh giá cao (Bayesian Average)

Để sách chỉ có 1 đánh giá 5 sao không vượt sách có nhiều đánh giá 4,6–4,8 sao:

```
điểm = (C × m + rating_count × avg_rating) / (C + rating_count)
```

- `C = 5` (`BAYESIAN_C`).
- `m` là điểm trung bình toàn hệ thống: trung bình **mọi đánh giá đang hiển thị** của sách đang bán, tức `Σ(avg_rating × rating_count) / Σ rating_count`. Chưa có đánh giá nào thì `m = 0`.
- Danh sách *"Đánh giá cao"* chỉ gồm sách có `rating_count > 0` (sách chưa có đánh giá có điểm bằng `m`, có thể đứng trên sách bị chê). Thiếu thì bổ sung sách bán chạy (BR16).
- Bằng điểm thì `rating_count` giảm dần, rồi `id` tăng dần.

### 6.3. Điểm phổ biến kết hợp và gợi ý theo thể loại quan tâm

```
điểm phổ biến = 0,5 × chuẩn hóa(log(1 + sold_count)) + 0,5 × chuẩn hóa(điểm Bayesian)
```

- "Chuẩn hóa" là Min-Max về [0, 1] theo quy ước ở mục 5.1. Trọng số lấy từ `POPULARITY_WEIGHTS`.
- **Dùng `log(1 + sold_count)` thay vì `sold_count`:** số lượng bán lệch mạnh (vài sách bán vượt trội, dữ liệu mô phỏng theo Zipf ở mục 10 và thực tế cũng vậy). Min-Max trực tiếp trên `sold_count` dồn hầu hết sách về gần 0, khi đó điểm kết hợp gần như chỉ còn theo đánh giá. Ví dụ một sách bán 1.000 cuốn, sách bán 20 cuốn có thành phần bán chạy 0,02 nếu chuẩn hóa trực tiếp, 0,44 nếu qua `log(1 + x)`. Danh sách *"Bán chạy"* (mục 6.1) vẫn xếp theo `sold_count` gốc.
- Bằng điểm thì `sold_count` giảm dần, rồi `id` tăng dần.

**Preference** (khách vãng lai, khách mới): sách thuộc ít nhất một thể loại đã chọn, xếp theo điểm phổ biến; Min-Max tính trên **tập sách đang xét** (các sách thuộc thể loại đã chọn, sau khi lọc BR15: đang bán, còn hàng, chưa mua). Vì tập này phụ thuộc người dùng nên Preference được tính mỗi lần gọi, không lưu bộ nhớ đệm.

**Popularity** của *"Dành cho bạn"* (khách chưa chọn thể loại, hoặc Preference không đủ sách) dùng cùng điểm phổ biến trên mọi sách đang bán còn hàng, đúng BR16 "bán chạy và đánh giá cao"; cuối cùng bổ sung sách bán chạy.

## 7. Gợi ý theo vị trí hiển thị

**Khách mới** là khách hàng đã đăng nhập nhưng có **0 tương tác** trong `user_interactions`. Từ 1 tương tác trở lên được coi là khách hàng thường (Hybrid, α theo mục 5.2).

| Vị trí | Khách hàng (đã đăng nhập) | Khách vãng lai, khách mới | Số lượng |
|---|---|---|---|
| Trang chủ – *"Dành cho bạn"* | Hybrid (mục 5) | Preference; nếu chưa chọn thể loại thì Popularity | 12 |
| Trang chủ – *"Bán chạy"*, *"Đánh giá cao"* | Popularity | Popularity | 12 |
| Chi tiết sách – *"Sách tương tự"* | CB sách – sách | CB sách – sách | 8 |
| Chi tiết sách – *"Người đọc sách này cũng thích"* | CF sách – sách (dự phòng: CB) | CF sách – sách (dự phòng: CB) | 8 |
| Giỏ hàng – *"Có thể bạn cần thêm"* | Gộp sách tương tự (CB) của các sách trong giỏ, xếp lại theo điểm Hybrid | Gộp sách tương tự (CB) của các sách trong giỏ | 6 |
| Kết quả tìm kiếm – *"Có thể bạn cũng thích"* | Sách tương tự với 3 kết quả đầu (gộp như ở giỏ hàng), xếp lại theo điểm Hybrid; loại sách đã có trong kết quả | Sách tương tự với 3 kết quả đầu; loại sách đã có trong kết quả | 6 |

Mọi danh sách đều loại bỏ sách đang xem, sách bị ẩn, hết hàng. Ở giỏ hàng loại thêm sách đã có trong giỏ (BR15). *"Dành cho bạn"* của khách hàng loại thêm sách đã tương tác (mục 5.3).

**Gộp ở giỏ hàng:** mỗi sách ứng viên lấy **điểm Cosine CB cao nhất** so với các sách trong giỏ (top 50 sách tương tự đã lưu của từng sách); xếp giảm dần, bằng điểm thì `id` tăng dần. Khách hàng: tập gộp (sau lọc BR15) được xếp lại theo điểm Hybrid của người dùng (Min-Max trên tập gộp, α theo mục 5.2), `source` là `hybrid` hoặc `cb`; khách vãng lai `source = "cb"`. Thiếu thì bổ sung Popularity; giỏ rỗng, chưa có mô hình TF-IDF hoặc CB không còn sách thì `source = "popularity"`. Không lưu bộ nhớ đệm.

## 8. Gợi ý trong tìm kiếm

**Chuẩn hóa từ khóa:** chuyển chữ thường, bỏ khoảng trắng thừa. Khi so khớp, so sánh cả **bản không dấu**, để "dac nhan tam" vẫn tìm được "Đắc Nhân Tâm". Dùng extension `unaccent` của PostgreSQL.

**Bộ vector TF-IDF riêng cho tìm kiếm:** ngoài bộ vector của CB (mục 3, giữ dấu), khi huấn luyện TF-IDF hệ thống tạo thêm một bộ vectorizer + ma trận riêng cho tìm kiếm, tính trên văn bản sách **đã bỏ dấu** (cùng cách ghép văn bản và tiền xử lý ở mục 3.1–3.3). Từ dừng được loại trên văn bản còn dấu rồi mới bỏ dấu, tương đương dùng danh sách đã bỏ dấu nhưng không xóa nhầm (ví dụ "đã" là từ dừng, còn "da" trong "da thịt" thì không). Khi tìm kiếm, từ khóa được chuẩn hóa và **bỏ dấu** trước khi vector hóa bằng vectorizer này. Hai bộ vector được huấn luyện và lưu cùng nhau trong một lần chạy `tfidf`.

| Trạng thái | Xử lý |
|---|---|
| **1. Chưa nhập** (nhấn vào ô tìm kiếm) | • 5 từ khóa gần nhất: khách hàng lấy từ `search_logs`, khách vãng lai lấy từ trình duyệt<br>• 8 từ khóa phổ biến trong 7 ngày (xem quy tắc bên dưới)<br>• 4 sách gợi ý như mục *"Dành cho bạn"*, kèm `source` |
| **2. Đang nhập** (từ 2 ký tự, chờ 300 ms sau lần gõ cuối) | • Tối đa 5 sách, 3 tác giả, 3 thể loại có tên chứa từ khóa (không phân biệt dấu); tác giả, thể loại chỉ khi còn sách đang bán<br>• Sách: ưu tiên khớp phần đầu tên, sau đó (khách hàng) sách thuộc thể loại quan tâm, rồi `sold_count`. Tác giả, thể loại: khớp phần đầu trước, rồi theo tên |
| **3. Có kết quả** | • Tập kết quả và điểm liên quan: xem bên dưới<br>• Khách hàng: `điểm cuối = liên quan + 0,1 × điểm Hybrid` (Min-Max trên tập kết quả), để sở thích chỉ ảnh hưởng thứ tự giữa các kết quả gần nhau<br>• Không sách nào chứa nguyên cụm từ khóa trong tên sách/tác giả (chỉ khớp lỏng theo nội dung, thường do gõ sai) và từ khóa không nằm trong tên thể loại nào: vẫn tính `did_you_mean`<br>• Kèm mục *"Có thể bạn cũng thích"* (mục 7), loại mọi sách đã có trong kết quả |
| **4. Không có kết quả** | • Gợi ý từ khóa gần đúng bằng **RapidFuzz**, ngưỡng ≥ 80: *"Có phải bạn muốn tìm: …"* (`did_you_mean` là chuỗi hoặc `null`)<br>• Hạ ngưỡng liên quan xuống 0,02 để tìm sách có nội dung gần, còn hàng, tối đa 12 (`fallback.source = "cb"`)<br>• Vẫn không có thì hiển thị sách bán chạy (`fallback.source = "popularity"`)<br>• `recommendations = []` |

**Tập kết quả và điểm liên quan (trạng thái 3).** Ngưỡng tính trên Cosine **gốc**, không tính trên điểm đã cộng:

- Sách (đang bán, đúng thể loại lọc) có trong kết quả nếu tên sách hoặc tên tác giả **chứa nguyên cụm** từ khóa (`unaccent` + `ILIKE`, đúng điều kiện của `GET /api/books?q=`), **hoặc** Cosine ≥ max(0,05; 0,3 × Cosine cao nhất của lượt tìm).
- Điểm liên quan = Cosine + 0,5 nếu chứa nguyên cụm + 0,5 nếu trùng toàn bộ tên sách hoặc tên tác giả (không phân biệt dấu).
- Bằng điểm thì `id` tăng dần.

Lý do (số liệu đo trên 161 sách, `docs/nhat-ky/B18.md`): văn bản sách dài nên Cosine của đúng cuốn cần tìm không cao ("dac nhan tam" → Đắc Nhân Tâm 0,273), trong khi sách chỉ trùng một âm tiết vẫn đạt 0,05–0,057 ("Tâm Lý Học Đám Đông" 0,053; ba sách nhiễu với "nha gia kim"). Ngưỡng tương đối 0,3 × Cosine cao nhất loại các sách này. Nếu tính ngưỡng trên điểm đã cộng, sách khớp tên đẩy ngưỡng lên cao và loại hết sách chỉ liên quan theo nội dung, thể loại (tìm "tâm lý" mất các sách thể loại Tâm lý học không có chữ đó trong tên). Điều kiện khớp cụm bảo đảm mọi kết quả của `/api/books?q=` đều có trong `/api/search`, và sách mới thêm (chưa có trong mô hình) vẫn tìm được bằng tên. Chưa có mô hình TF-IDF thì chỉ dùng phần khớp cụm.

**Có phải bạn muốn tìm (RapidFuzz).** Lựa chọn là mọi cụm liên tiếp **có cùng số âm tiết với từ khóa** trong tên (bỏ dấu) của sách đang bán, tác giả và thể loại còn sách đang bán; điểm `fuzz.ratio` ≥ 80; từ khóa (bỏ dấu) dưới 4 ký tự thì không gợi ý; bỏ cụm trùng chính từ khóa; bằng điểm thì lấy lựa chọn đứng trước (sách, tác giả, thể loại; theo `id`; theo vị trí trong tên). `did_you_mean` là cụm ở dạng hiển thị gốc, ví dụ "harri poter" → "Harry Potter", "dac nhan tamm" → "Đắc Nhân Tâm". So cả tên dài thì điểm bị kéo xuống ("harri poter" với cả tên sách Harry Potter chỉ đạt 74 theo `WRatio`); so khớp một phần (`partial_ratio`, `WRatio`) lại gợi ý bừa cho từ khóa không liên quan ("lap trinh python" → "Hành Trình Về Phương Đông" 85,5).

**Từ khóa phổ biến.** Chỉ tính log của **khách hàng đã đăng nhập** trong 7 ngày, lượt có `result_count > 0`; xếp theo **số khách hàng khác nhau** đã tìm (cần ít nhất 2 người), rồi theo từ khóa. Danh sách hiển thị công khai: đếm theo lượt (kể cả khách vãng lai) thì một người tìm lặp lại có thể đưa từ khóa tùy ý lên. Thiếu 8 từ khóa thì bổ sung tên các sách bán chạy nhất đang bán (chữ thường), để không trống khi chưa có lịch sử (dữ liệu mô phỏng không tạo `search_logs`).

**Ghi `search_logs`.** Mỗi lượt tìm hợp lệ ở **trang 1** của `/api/search` (trạng thái 3, 4) ghi một dòng; chuyển trang là cùng một lượt tìm nên không ghi. Không ghi khi gõ phím (`/api/search/suggestions`), khi request lỗi (400, 429), và với quản trị viên. Chỉ lưu người dùng (NULL với khách vãng lai), từ khóa đã chuẩn hóa, thể loại lọc, số kết quả (trạng thái 4 ghi 0); không lưu IP hay thông tin trình duyệt. Tìm kiếm không phải hành vi trong `user_interactions` nên không xóa bộ nhớ đệm gợi ý. Định dạng phản hồi: `03-api.md` mục 4.

Trước B18, `GET /api/books?q=` cung cấp tìm kiếm đơn giản (`unaccent` + `ILIKE` trên tên sách, tên tác giả); B18 làm API `/api/search`, B20 thay ô tìm kiếm đơn giản bằng ô tìm kiếm 4 trạng thái.

## 9. Cập nhật mô hình và bộ nhớ đệm

### 9.1. Huấn luyện

| Mô hình | Khi nào | Cách chạy |
|---|---|---|
| TF-IDF | Khi sách được thêm, sửa nội dung, ẩn hoặc hiện; gộp các thay đổi trong 5 phút thành một lần chạy | Tác vụ Celery |
| TF-IDF, SVD | **Tự động hằng ngày lúc 02:00** | Celery Beat |
| TF-IDF, SVD | Quản trị viên bấm **"Huấn luyện lại ngay"** trong trang quản trị (UC25) | Tác vụ Celery |

- Nút "Huấn luyện lại ngay" dùng để demo: chạy ngay, trang quản trị hiển thị trạng thái (`running` / `success` / `failed`), thời gian chạy và các chỉ số của lần huấn luyện.
- Giờ chạy hằng ngày lấy từ biến môi trường `RECOMMENDER_DAILY_TRAINING_TIME` (giờ Việt Nam, dạng `HH:MM`, mặc định `02:00`); chỉ đổi khi cần thử Celery Beat với giờ gần. Mỗi lần chạy định kỳ huấn luyện TF-IDF rồi SVD, loại đang chạy thì bỏ qua, một loại lỗi không chặn loại kia.
- Không cho chạy hai lần huấn luyện cùng loại cùng lúc. Nếu đang có lần chạy `running`, nút bị vô hiệu hóa và API trả 409 `TRAINING_RUNNING`. Cơ chế (`recommendations/training.py`):
  - mỗi loại có một khóa Redis `rec:train_lock:{loại}`, lấy bằng thao tác thêm nguyên tử, giá trị là id lần chạy đang giữ, thời hạn bằng ngưỡng treo (30 phút);
  - ngoài khóa, dòng `running` chưa treo trong `model_training_runs` cũng chặn (ví dụ Redis vừa khởi động lại);
  - API, tác vụ định kỳ, tác vụ tính lại TF-IDF, lệnh `train_recommender` và `clear_simulated_data` (khóa SVD) đều dùng chung khóa này;
  - `all` bị chặn cả yêu cầu nếu một trong hai loại đang chạy (không tạo dòng nào).
- Lần chạy `running` quá **30 phút** (`TRAINING_STALE_MINUTES`) được coi là bị treo (ví dụ worker dừng giữa chừng): đánh dấu `failed` (ghi `error_message`), trả khóa của nó, và không còn chặn lần huấn luyện mới. Việc đánh dấu chạy mỗi khi lấy khóa và khi quản trị viên xem trạng thái, lịch sử. Tác vụ Celery bị dừng khi quá 30 phút; nếu một lần chạy đã bị đánh dấu treo mà sau đó mới xong thì kết quả bị bỏ (không đổi mô hình, xóa file vừa ghi).
- Mỗi lần huấn luyện ghi một dòng cho **mỗi loại mô hình** vào `model_training_runs` (huấn luyện `all` tạo hai dòng `tfidf` và `svd`). Với nút "Huấn luyện lại ngay", dòng `running` được tạo trong request (để trả `run_ids`), worker huấn luyện trên chính dòng đó.
- Thay đổi sách được báo qua `recommendations/services.py::on_book_content_changed(book_id)` (sau khi transaction commit). Hàm lên lịch một tác vụ tính lại TF-IDF (`trigger = data_change`) sau `TFIDF_DEBOUNCE_SECONDS` (5 phút) **tính từ thay đổi đầu tiên**; mọi thay đổi trong khoảng đó gộp vào cùng một lần chạy, nên chậm nhất 5 phút là mô hình phản ánh thay đổi. Khi tác vụ chạy mà TF-IDF đang huấn luyện thì lên lịch lại thêm 5 phút. Không gửi được tác vụ (Redis lỗi) thì chỉ ghi log, lần chạy hằng ngày sẽ cập nhật.
- **Dọn file mô hình cũ:** sau mỗi lần huấn luyện thành công, giữ file của mô hình đang dùng và `ARTIFACTS_KEEP_PREVIOUS` (3) lần thành công gần nhất trước đó, xóa các file `.joblib` khác của loại đó. Mô hình vừa bị thay vẫn còn file nên tiến trình đang đọc đường dẫn cũ vẫn nạp được. Không xóa file tạm và không sửa dòng DB.
- Mô hình lưu ở `artifacts/<loại>/<thời gian>.joblib`, ghi qua file tạm rồi đổi tên. Hệ thống chỉ chuyển sang mô hình mới khi huấn luyện **thành công**; nếu lỗi thì giữ mô hình cũ.
- **Mô hình đang dùng** của mỗi loại là dòng `model_training_runs` có `status = success` mới nhất (`artifact_path` tương đối với `artifacts/`). Từ B14, `train_tfidf` đã ghi dòng này (`running` → `success`/`failed`); từ B16, `train_svd` cũng vậy. Lệnh `python manage.py train_recommender --model {tfidf,svd,all}` huấn luyện thủ công (`all`: một loại lỗi không chặn loại kia; loại đang chạy thì báo lỗi). B19 bổ sung tác vụ Celery, chặn chạy trùng, xử lý lần chạy treo và API quản trị.
- Mỗi tiến trình (backend, Celery worker) giữ mô hình trong bộ nhớ. Mỗi lần dùng, tiến trình đọc `artifact_path` của lần thành công mới nhất và nạp lại nếu đường dẫn đổi. **Request không bao giờ huấn luyện**: chưa có mô hình thì dùng phương án dự phòng.
- `books.updated_at` không dùng để quyết định huấn luyện lại, vì cột này không đổi khi sửa tác giả, thể loại của sách hay đổi tên tác giả, thể loại, NXB. Thay đổi được báo qua `on_book_content_changed`.

### 9.2. Bộ nhớ đệm (Redis)

| Khóa | Nội dung | Hết hạn / xóa khi |
|---|---|---|
| `rec:user:{id}:home` | Xếp hạng bước Hybrid/CB của *"Dành cho bạn"* (đầy đủ, chưa cắt, chưa giới hạn tác giả), `source`, α, kèm đường dẫn hai mô hình TF-IDF và SVD. Không lưu phần dự phòng Preference/Popularity (tính khi đọc). Khách hàng 0 tương tác không lưu đệm | 1 giờ (`USER_HOME_CACHE_SECONDS`); xóa khi người dùng đặt hàng, hủy đơn, đánh giá, yêu thích, thêm sách **mới** vào giỏ (kể cả gộp giỏ), xem một sách **lần đầu**, đổi thể loại quan tâm. Xem lại sách đã xem, cộng dồn số lượng giỏ thì không xóa. Đường dẫn mô hình khác mô hình đang dùng (huấn luyện lại) thì tính lại |
| `rec:book:{id}:similar_cb` | Sách tương tự (CB): xếp hạng chưa lọc theo người dùng, kèm đường dẫn mô hình | Không hết hạn; xóa khi huấn luyện lại TF-IDF. Đường dẫn mô hình khác mô hình đang dùng thì tính lại |
| `rec:book:{id}:similar_cf` | Sách tương tự (CF, cosine `q_i`): xếp hạng chưa lọc theo người dùng, kèm đường dẫn mô hình | Không hết hạn; xóa khi huấn luyện lại SVD. Đường dẫn mô hình khác mô hình đang dùng thì tính lại |
| `rec:popular:{bestseller,top_rated,combined}` | Thứ tự toàn bộ sách đang bán theo bán chạy, đánh giá cao, điểm phổ biến kết hợp (chưa lọc theo người dùng) | 10 phút (`POPULAR_CACHE_SECONDS`); không xóa chủ động khi đơn hoàn thành, đánh giá thay đổi hay sửa sách, vì sách ẩn, hết hàng, đã mua đã được lọc lại khi đọc |
| `search:popular_keywords` | Từ khóa phổ biến (đã bổ sung tên sách bán chạy) | 10 phút (`SEARCH_POPULAR_KEYWORDS_CACHE_SECONDS`) |

Việc xóa bộ nhớ đệm khi người dùng có hành vi mới giúp phần CB phản ánh hành vi gần như tức thời, dù SVD chỉ cập nhật hằng ngày. Lượt xem đầu tiên cũng xóa đệm, để tài khoản mới xem vài sách rồi quay lại trang chủ thấy gợi ý thay đổi ngay; xem lại không xóa để không tính lại sau mỗi lượt xem. Tính lại danh sách khi chưa có đệm mất khoảng 20–30 ms trên dữ liệu mô phỏng (`docs/nhat-ky/B17.md`).

**Lọc lại khi đọc:** mỗi lần đọc danh sách từ Redis, hệ thống lọc lại sách bị ẩn, hết hàng, đã mua (và các điều kiện riêng của từng vị trí ở mục 7), rồi bổ sung theo chuỗi dự phòng nếu thiếu. Vì vậy dữ liệu trong bộ nhớ đệm có thể cũ mà vẫn không vi phạm BR15.

## 10. Dữ liệu mô phỏng

Script `python manage.py generate_simulated_data [--users 300] [--seed 42]`:

- Tạo **300 khách hàng giả** (`users.is_simulated = TRUE`), email dạng `sim001@sim.local` … `sim300@sim.local`, mật khẩu chung lấy từ biến môi trường `SIMULATED_USER_PASSWORD`. Mỗi người thích ngẫu nhiên 1–3 thể loại (ghi vào `user_preferred_categories`).
- Mỗi người có **10–60 lượt tương tác**, tức 10–60 **sách khác nhau** đã xem (không vượt quá số sách đang bán). Cách chọn sách xem mục "Giả định mô phỏng" bên dưới.
- Tạo hành vi theo phễu: xem → yêu thích hoặc thêm giỏ (mỗi loại 50%) → mua → đánh giá. Tỷ lệ đi tiếp mỗi bước theo **3 mức** của sách, giống số sao (bảng "Giả định mô phỏng"): sách thuộc tập nhóm 70% → 70% → 80%; sách thuộc thể loại yêu thích (ngoài tập nhóm) 40% → 50% → 60%; sách khác 25% → 40% → 50%.
  - Đây là tỷ lệ **dự kiến**. Cặp bắt đầu gần hiện tại chưa kịp đi hết phễu (xem mục thời gian bên dưới), nên tỷ lệ thực tế trên toàn bộ dữ liệu thấp hơn.
  - Xem: 70% xem 1 lần, 15% xem 2 lần, 15% xem 3–4 lần; các lần xem cùng sách cách nhau ít nhất `VIEW_DEDUP_MINUTES` (đúng quy tắc chống đếm trùng ở mục 2.1).
  - Chỉ dùng sách đang bán (`is_active`); thêm giỏ và mua chỉ với sách còn hàng (`stock ≥ 1`).
- **Dữ liệu nhất quán với nghiệp vụ:**
  - "Mua" tạo **đơn hàng thật** trạng thái `completed` (có `order_items`, snapshot như đơn thường, `shipping_fee` lấy từ `settings.SHIPPING_FEE`, mã đơn sinh bằng `format_order_code`) và dòng `purchase`. Sách mua của một người được gom thành đơn 1–3 cuốn theo thứ tự thời gian, mỗi cuốn số lượng 1.
  - Như luồng thật, sách mua luôn có dòng `cart` trước đó (sách đi từ yêu thích được thêm giỏ rồi mới mua); sách đã mua không còn trong `cart_items`.
  - "Đánh giá" tạo **`reviews` thật** (chỉ với sách đã có trong đơn `completed`, đúng BR11) và dòng `rating`.
  - "Yêu thích", "thêm giỏ" tạo dòng `wishlists`/`cart_items` tương ứng.
  - Mọi dòng `user_interactions` có `is_simulated = TRUE`.
  - Đơn mô phỏng **không trừ tồn kho**.
- **Thời gian** (mọi mốc trong 90 ngày gần nhất, trước hiện tại):
  - `date_joined` của người dùng giả từ 90 đến 20 ngày trước.
  - Lượt xem đầu của mỗi cặp rải **đều** trong `[date_joined, hiện tại]`, **không phụ thuộc** cặp đi tới bước nào của phễu. Các bước sau theo độ trễ của phễu (xem lặp, yêu thích/giỏ, đặt, hoàn thành, đánh giá), đúng thứ tự (xem trước, mua sau, đánh giá sau khi hoàn thành).
  - Bước nào rơi vào tương lai thì cặp **dừng ở bước trước**, như dữ liệu thật: hành vi gần đây chưa đi hết phễu. Lượt xem lặp sau hiện tại bị bỏ (lượt đầu luôn giữ).
  - Đơn chỉ được tạo khi lúc đặt và lúc hoàn thành đều trước hiện tại; nếu không, bỏ cả đơn và mọi cuốn trong đơn dừng ở bước giỏ (có dòng `cart` và `cart_items`). Đánh giá chỉ tạo khi trước hiện tại.
  - Mọi giá trị ngẫu nhiên của một cặp được rút trước rồi mới cắt theo hiện tại, nên tập sách, mức của từng cặp và thể loại quan tâm chỉ phụ thuộc seed, không phụ thuộc lúc chạy.
  - **Lý do (B21b):** bản cũ chọn lượt xem đầu sớm hơn với cặp đi sâu trong phễu (để mọi bước kịp trước hiện tại), nên cặp có mua, đánh giá (nhiều nhất ở sách nhóm) dồn về trước. Khi đánh giá chia theo thời gian (mục 11.1), tập kiểm tra gần như không có cặp mới nào có mua hay đánh giá, và sách nhóm bị thiếu trong tập kiểm tra. Số liệu trước và sau ở `docs/nhat-ky/B21b.md`.
- Sau khi tạo, **tính lại** `sold_count`, `avg_rating`, `rating_count` của mọi sách từ dữ liệu trong DB (`catalog/services.py::recalculate_all_book_stats`).
- **Tái lập:** mọi lựa chọn ngẫu nhiên dùng một bộ sinh số theo `--seed` (mặc định 42), sách và thể loại đọc theo id; cùng bộ sách và cùng seed tạo lại đúng bộ dữ liệu (thời gian tính tương đối so với lúc chạy). Toàn bộ chạy trong một transaction, ghi bằng `bulk_create`; không dùng thư viện test (factory_boy) để chạy được ở môi trường chạy thật.
- Đã có dữ liệu mô phỏng thì lệnh từ chối chạy (phải `clear_simulated_data` trước). Sau khi tạo, lệnh in thống kê: số người dùng, số tương tác theo loại, số đơn, số đánh giá, mật độ ma trận người dùng × sách, phân bố lượt tương tác theo sách, số người mỗi nhóm sở thích.

### Giả định mô phỏng

Dữ liệu thật không có sẵn, nên hành vi được sinh theo các giả định dưới đây (hằng số trong `recommendations/simulation.py`). Đây là **giả định**, không phải dữ liệu đo được; báo cáo nêu trong phần hạn chế. Mục đích là để dữ liệu có tín hiệu cho lọc cộng tác (người giống nhau thích sách giống nhau, vượt ra ngoài thể loại), nếu không SVD chỉ học lại thông tin thể loại mà TF-IDF đã biết.

| Giả định | Giá trị |
|---|---|
| **Độ phổ biến không đều:** mỗi sách có trọng số cố định theo seed, lệch kiểu Zipf: xáo trộn sách để có hạng `r`, trọng số `1 / r^s` | `s = 1,0` (`ZIPF_EXPONENT`) |
| **Nhóm sở thích ẩn:** số nhóm; mỗi khách giả thuộc ngẫu nhiên 1 nhóm (nhóm không lưu vào DB) | 7 (`TASTE_GROUP_COUNT`) |
| Tập sách của mỗi nhóm: chọn **đều** (không theo độ phổ biến, để các nhóm không trùng nhau ở sách bán chạy), trải trên nhiều thể loại | 15–20 sách, ≥ 4 thể loại, mỗi sách thuộc tối đa 2 nhóm |
| Khi ít sách: kích thước tập mỗi nhóm = `min(15–20, floor(2 × số sách / 7 × 0,7))`; số thể loại tối thiểu = `min(4, số thể loại có sách)` | 161 sách → giới hạn 32, vẫn 15–20 |
| Tỷ lệ sách mỗi người lấy **đều** từ tập sách của nhóm | 30% (`TASTE_GROUP_SHARE`) |
| Phần còn lại chọn **theo trọng số phổ biến**, không lặp: thể loại yêu thích / thể loại khác (thể loại yêu thích thiếu sách thì bù bằng sách khác) | 80% / 20% |
| Số sao: sách thuộc tập của nhóm / thuộc thể loại yêu thích (ngoài tập nhóm) / sách khác | 4–5 / 3–5 / 2–4 |
| **Phễu theo cùng 3 mức** (`FUNNEL_RATES`): tỷ lệ xem → yêu thích/giỏ → mua → đánh giá. Giả định: người dùng thích sách nào thì tương tác sâu hơn với sách đó | nhóm 0,7 / 0,7 / 0,8; thể loại yêu thích 0,4 / 0,5 / 0,6; khác 0,25 / 0,4 / 0,5 |
| Bình luận đánh giá: mẫu câu theo số sao; tỷ lệ để trống | 30% |

**Lý do phễu 3 mức (B16):** ban đầu phễu như nhau cho mọi sách (40% → 50% → 60%). Khi đó điểm quan tâm (1–5) của sách trong nhóm gần bằng sách khác: tín hiệu nhóm chỉ nằm ở việc người dùng **chọn sách nào**. SVD học **giá trị điểm** của các cặp đã quan sát, không học tín hiệu "chọn sách nào", nên không học được nhóm (sách của nhóm được dự đoán cao hơn chỉ ở 171/283 người, chênh 0,02 sao). Phễu 3 mức tạo chênh lệch điểm giữa các mức. Kết quả đo và giới hạn còn lại ghi ở `docs/nhat-ky/B16.md`.

Script `python manage.py clear_simulated_data`:

- Xóa theo `users.is_simulated = TRUE` (kể cả hành vi người dùng giả tạo khi đăng nhập thử trên website), theo thứ tự: `user_interactions`, `reviews`, `order_items`, `orders`, `cart_items`, `wishlists`, `user_preferred_categories`, `search_logs`, rồi đến `users`.
- Đơn của người dùng giả ở trạng thái `pending`, `confirmed`, `shipping` (chỉ có khi đăng nhập tài khoản giả và đặt hàng thật, đã trừ kho) được **hoàn tồn kho** trước khi xóa.
- Sau khi xóa, **tính lại** `sold_count`, `avg_rating`, `rating_count` của mọi sách; xóa bộ nhớ đệm `rec:user:{id}:home` của người dùng giả.
- **Ngừng dùng mô hình SVD** đang có, vì mô hình chứa người dùng giả vừa bị xóa: trong cùng transaction, xóa trống `artifact_path` của mọi dòng `svd` thành công và ghi chú vào `error_message`; xóa bộ nhớ đệm `rec:book:*:similar_cf`. Mô hình đang dùng là dòng thành công có file (mục 9.1), nên `get_svd_model()` trả về rỗng và Hybrid về CB (α = 1) cho đến khi huấn luyện SVD lại thành công. Trong lúc xóa, lệnh giữ khóa huấn luyện SVD; đang huấn luyện SVD thì lệnh từ chối chạy. TF-IDF không bị ảnh hưởng.
- Không ảnh hưởng dữ liệu của người dùng thật.

## 11. Đánh giá thuật toán

Script `python manage.py evaluate_recommender [--no-tune] [--output-dir reports/]` (code ở `recommendations/evaluation.py`, ghi file ở `evaluation_report.py`). Lệnh **chỉ đọc DB**: không đổi mô hình đang dùng, không tạo `model_training_runs`, không ghi `artifacts/`. Kết quả tất định (seed cố định).

### 11.1. Chia dữ liệu theo thời gian

- Sắp xếp **mọi** dòng `user_interactions` theo `(created_at, id)`. Mốc `T` là `created_at` của dòng ở vị trí `floor(n × 0,8)` (`EVAL_TEST_RATIO = 0,2`). Dòng trước `T` là tập huấn luyện, từ `T` trở đi là tập kiểm tra; các dòng cùng thời điểm luôn nằm chung một phía.
- Một mốc chung cho mọi người dùng (không chia riêng từng người), để không mô hình nào thấy dữ liệu sau `T`, đúng tình huống thực tế: dùng hành vi quá khứ dự đoán hành vi sắp tới.
- Cắt theo **dòng**, không theo cặp (người dùng, sách): cặp xem trước `T`, mua sau `T` thì điểm huấn luyện chỉ tính lượt xem.
- **Cặp kiểm tra** chỉ gồm cặp **mới** (không có dòng nào trước `T`); điểm tính theo mục 2.2 từ các dòng sau `T`. Cặp "tiếp diễn" bị loại, vì hệ thống loại sách đã tương tác khỏi ứng viên (mục 5.3) nên không thể là lượt trúng.
- **Người dùng được đánh giá:** có dòng trong tập huấn luyện và có ít nhất một sách liên quan (mục 11.3) trong tập kiểm tra.

### 11.2. Chống rò rỉ dữ liệu

Mọi thứ học từ hành vi chỉ tính từ tập huấn luyện: điểm quan tâm và số lượt xem, ma trận SVD (lọc 5/5, ngưỡng 50/1.000), hồ sơ CB, số sách `n` để tính α, Popularity (lượt bán từ đơn `completed` có `completed_at < T`; điểm Bayesian và `m` từ đánh giá đang hiển thị có `created_at < T`). **Không** dùng `books.sold_count`, `avg_rating`, `rating_count` (đã gồm dữ liệu sau `T`), bộ nhớ đệm hay mô hình trong `artifacts/`. TF-IDF (nội dung sách) và thể loại quan tâm (chọn khi đăng ký) không phải hành vi nên được dùng; TF-IDF dựng lại trong bộ nhớ.

### 11.3. Danh sách gợi ý và chỉ số

- **Ứng viên:** sách đang bán có trong mô hình TF-IDF, trừ sách người dùng đã tương tác trong tập huấn luyện. Không lọc tồn kho (là trạng thái hiện tại, không phải tại `T`), không giới hạn 3 sách/tác giả: so sánh thuần thuật toán, áp dụng như nhau cho 4 phương pháp.
- **4 phương pháp, top 10** (bằng điểm thì `id` tăng dần):
  - Popularity (mốc so sánh): điểm phổ biến kết hợp (mục 6.3) trên số liệu tập huấn luyện;
  - CB: Cosine(hồ sơ, sách) > 0;
  - CF: điểm PureSVD của cấu hình hệ thống (mục 4.1, `PURESVD_PARAMS`; từ B21d, trước đó là `r̂(u, i)` của SVD); người dùng không có trong mô hình thì danh sách rỗng;
  - Hybrid: đúng quy trình mục 5.3 (α theo `n` và `HYBRID_ALPHA`, top 100 CB ∪ top 100 CF, Min-Max, bổ sung CB → Preference → Popularity).
- Bảng P/R chỉ đánh giá **cấu hình hệ thống** (cột `config = system` cho CF, Hybrid; `none` cho Popularity, CB), không có cấu hình SVD đã tinh chỉnh (mục 11.4).
- **Sách liên quan**, báo cả hai:
  - **chính:** mọi tương tác mới trong tập kiểm tra (đề cương: "sách người dùng thực sự tương tác ở giai đoạn kiểm tra");
  - **phụ:** chỉ sách có điểm quan tâm ≥ 3 (`EVAL_RELEVANT_MIN_SCORE`): yêu thích, giỏ, mua, đánh giá ≥ 3 sao.
- **Precision@10** = số sách trúng / 10 (mẫu số luôn là 10); **Recall@10** = số sách trúng / số sách liên quan; lấy trung bình theo người dùng. Kèm **độ phủ** (tỷ lệ sách khác nhau được gợi ý ít nhất một lần) để tham khảo.
- Hai nhóm người dùng: (a) mọi người được đánh giá; (b) chỉ người có trong mô hình CF (so sánh CF công bằng).
- **RMSE** (của `r̂(u, i)`, SVD của Surprise; điểm PureSVD không có thang nên không đo RMSE): trên các cặp kiểm tra mới có cả người dùng và sách trong mô hình; so với hai mốc cùng tập cặp: trung bình toàn cục `μ` và mô hình chỉ có độ lệch (`n_factors = 0`). Ghi kèm RMSE trên tập huấn luyện để thấy mức quá khớp.

### 11.4. Tinh chỉnh SVD

`GridSearchCV` của Surprise trên **ma trận huấn luyện đã lọc** (không đụng tập kiểm tra), đo RMSE, `KFold` 3 lượt xáo trộn với `EVAL_SEED`, lưới `EVAL_SVD_PARAM_GRID` (`n_factors`, `reg_all`, `n_epochs`, `lr_all`). Báo cáo cả tham số mặc định (`SVD_PARAMS`) và tham số tốt nhất: RMSE kiểm định chéo, RMSE kiểm tra. Từ B21d, tinh chỉnh **chỉ dùng cho bảng RMSE**: CF trong bảng P/R là PureSVD (tham số chọn ở mục 11.6), không phụ thuộc tham số SVD của Surprise. Lệnh không sửa `SVD_PARAMS`.

### 11.5. Đầu ra trong `reports/`

| File | Nội dung |
|---|---|
| `evaluation.json` | Mốc chia, số liệu chia, ma trận, tham số, kết quả GridSearch, mọi chỉ số, thời gian chạy |
| `evaluation_metrics.csv` | Phương pháp (cấu hình hệ thống) × định nghĩa liên quan × nhóm người dùng → P@10, R@10, độ phủ, số người |
| `evaluation_rmse.csv` | RMSE kiểm tra và huấn luyện của trung bình toàn cục, chỉ có độ lệch, SVD của Surprise (mặc định, đã chỉnh) |
| `evaluation_precision_recall.png` | P@10, R@10 nhóm (a), định nghĩa chính |
| `evaluation_precision_recall_cf_users.png` | P@10, R@10 nhóm (b), định nghĩa chính |
| `evaluation_rmse.png` | RMSE kiểm tra |

Biểu đồ: font DejaVu Sans (đủ dấu tiếng Việt), dpi 200, giá trị ghi trên đầu cột, số thập phân dùng dấu phẩy. Kết quả chạy trên dữ liệu mô phỏng được commit làm bằng chứng cho Chương 3; kết quả và nhận xét ở `docs/nhat-ky/B21.md` (cấu hình ban đầu) và `docs/nhat-ky/B21d.md` (cấu hình hiện tại).

### 11.6. Thử nghiệm top-N có tập kiểm định (B21c)

Script `python manage.py evaluate_topn [--output-dir reports/] [--seed N]` (code ở `recommendations/evaluation_topn.py`, ghi file ở `evaluation_topn_report.py`). Mục đích: thử các biến thể CF hợp với bài toán top-N trên hành vi ngầm (SVD của Surprise tối ưu RMSE, không tối ưu danh sách; Cremonesi, Koren, Turrin, RecSys 2010) và lưới α của Hybrid, **không dùng tập kiểm tra để chọn**. Chỉ đọc DB như mục 11, không đổi mô hình đang dùng hay settings của hệ thống; tất định (`EVAL_SEED`).

**Giao thức train' / validation / test:**

1. Mốc `T` như mục 11.1. Trong các dòng **trước `T`**, sắp xếp theo `(created_at, id)`, mốc `T_val` là `created_at` của dòng ở vị trí `floor(n_train × (1 − EVAL_VALIDATION_RATIO))` (0,2). Dòng trước `T_val` là **train'**, dòng trong `[T_val, T)` là **validation**. Cặp validation chỉ gồm cặp mới (không có dòng trước `T_val`), như cặp kiểm tra ở mục 11.1.
2. **Giai đoạn chọn** chỉ nhận phần chia của các dòng trước `T`: mọi mô hình học trên train' (điểm, ma trận, SVD, PureSVD, hồ sơ CB, `n`, Popularity với mốc `T_val`); mọi lựa chọn quyết định trên validation.
   - Bước 1, chọn biến thể CF (danh sách CF thuần).
   - Bước 2, với CF đã chọn, chọn α cho nhóm 5–19 sách và nhóm ≥ 20 sách trên lưới `EVAL_HYBRID_ALPHA_GRID` (0,0…1,0); nhóm dưới 5 sách và người không có trong mô hình CF giữ α = 1,0.
   - **Tiêu chí:** P@10 (sách liên quan: mọi tương tác, mọi người được đánh giá); bằng nhau thì R@10; vẫn bằng thì cấu hình đứng trước. Mốc so sánh (SVD của Surprise, α 0,7 / 0,4 của B21) luôn đứng đầu, nên không biến thể nào hơn thì giữ cấu hình mốc.
3. **Đánh giá cuối:** học lại cấu hình đã chọn trên mọi dòng trước `T`, đánh giá trên tập kiểm tra **đúng một lần**, cùng quy trình xếp hạng mục 11.3. Bảng kiểm tra gồm Popularity, CB, CF (SVD, mốc B21), CF (biến thể chọn), Hybrid (cấu hình mốc B21), Hybrid (cấu hình chọn).

**Mốc so sánh cố định (B21d):** cấu hình chọn (PureSVD nhị phân 10 nhân tố; α 0,5 / 0,2) đã được áp dụng vào hệ thống ở B21d. Để chạy lại cho đúng kết quả đã báo cáo, mốc của lệnh không theo cấu hình hệ thống: CF mốc là `r̂(u, i)` của Surprise, α mốc lấy từ `EVAL_TOPN_REFERENCE_ALPHA` (0,7 / 0,4), không từ `HYBRID_ALPHA`. Nhãn trong bảng in, CSV, JSON, biểu đồ ghi "(B21)" thay cho "(hiện tại)"; tên khóa JSON (`cf_current`, `hybrid_current`, `is_current`) giữ nguyên.

**Biến thể CF** (cùng ma trận đã lọc 5/5 của mục 4.3, nên cùng tập người dùng đủ điều kiện CF):

| Biến thể | Điểm(u, i) |
|---|---|
| SVD của Surprise (`SVD_PARAMS`, mốc so sánh) | `r̂(u, i)` (mục 4.1) |
| PureSVD, điểm 1–5 hoặc nhị phân, `f` ∈ `EVAL_PURESVD_FACTORS` | Ma trận người dùng × sách, ô trống = 0 (nhị phân: có tương tác = 1). `TruncatedSVD(n_components=f, algorithm="arpack")` của scikit-learn; điểm là hàng `u` của tích tái tạo `R·Vᵀ·V` (cùng hàm tính với hệ thống, mục 4.1) |
| Theo vector sách `q_i` của SVD | `Σ_j w_uj · max(0, cos(q_i, q_j))` trên các sách `j` người dùng đã tương tác, `w_uj` là điểm quan tâm (giống *"Người đọc sách này cũng thích"*, chỉ cộng cosine > 0) |

**Đầu ra trong `reports/`:**

| File | Nội dung |
|---|---|
| `topn.json` | Mốc `T_val`, `T`, số liệu chia, ma trận, mọi kết quả validation, cấu hình được chọn, 5 tổ hợp α tốt nhất và cấu hình mốc kèm chênh lệch, bảng kiểm tra |
| `topn_validation_cf.csv` | Biến thể CF × định nghĩa liên quan → P@10, R@10, độ phủ |
| `topn_validation_hybrid.csv` | Mọi tổ hợp (α 5–19, α ≥ 20) → P@10, R@10 toàn bộ và theo nhóm |
| `topn_test.csv` | 6 phương pháp × định nghĩa liên quan trên tập kiểm tra |
| `topn_validation_cf.png`, `topn_test.png` | P@10, R@10 (định nghĩa chính) trên validation và trên tập kiểm tra |

Kết quả và nhận xét ở `docs/nhat-ky/B21c.md`. Lệnh không áp dụng cấu hình đã chọn vào hệ thống; cấu hình chọn được áp dụng ở B21d (mục 4.1, 5.2) theo quyết định của người dùng.

## 12. Tham số cấu hình

Toàn bộ tham số khai báo tập trung trong `settings.RECOMMENDER`:

| Tham số | Giá trị khởi đầu |
|---|---|
| Điểm quy đổi hành vi | Mục 2.1 |
| Khoảng thời gian chống đếm trùng lượt xem (`VIEW_DEDUP_MINUTES`) | 30 phút (mục 2.1) |
| Số lần lặp mỗi trường khi ghép văn bản (`CB_FIELD_WEIGHTS`) | tên ×2, tác giả ×3, thể loại ×3, NXB ×1, mô tả ×1. Tác giả, thể loại là tín hiệu mạnh nhất; mô tả dài nên không cần lặp (mục 3.1) |
| Tham số TF-IDF (`TFIDF_PARAMS`) | `ngram_range=(1, 2)`, `min_df=1`, `max_df=0.8`, `sublinear_tf=True` (lý do ở mục 3.3) |
| Số sách gần nhất cho hồ sơ CB (`CB_PROFILE_RECENT_BOOKS`) | 30. Hồ sơ phản ánh sở thích gần đây, chi phí tính toán nhỏ |
| Trọng số vector thể loại quan tâm trong hồ sơ CB (`CB_PREFERRED_CATEGORY_WEIGHT`) | 3. Bằng điểm yêu thích/giỏ hàng: thể loại tự chọn là tín hiệu rõ, nhưng không mạnh bằng mua (5) |
| Số sao tối thiểu để sách vào hồ sơ CB (`CB_PROFILE_MIN_RATING`) | 3. Sách đánh giá ≤ 2 sao là sách bị chê, không dùng để tìm sách giống |
| Số sách tương tự lưu sẵn mỗi sách (`SIMILAR_BOOKS_STORED`) | 50. Lưu dư để sau khi lọc (ẩn, hết hàng, đã mua, 3 sách/tác giả) vẫn đủ số cần hiển thị |
| Số sách hiển thị ở *"Sách tương tự"* (`SIMILAR_BOOKS_LIMIT`) | 8 (mục 7) |
| Tham số SVD (`SVD_PARAMS`) | `n_factors=50`, `n_epochs=20`, `lr_all=0.005`, `reg_all=0.02`, `random_state=42` (tất định) |
| Tham số PureSVD (`PURESVD_PARAMS`) | `n_factors=10`, `binary=True`, `random_state=42`; chọn ở B21c trên tập kiểm định (mục 4.1, 11.6) |
| Ngưỡng huấn luyện SVD (`SVD_MIN_USERS`, `SVD_MIN_PAIRS`) | 50 người dùng, 1.000 cặp, tính sau khi lọc |
| Ngưỡng dùng CF cho người dùng / sách (`CF_MIN_USER_BOOKS`, `CF_MIN_BOOK_USERS`) | 5 sách / 5 người dùng; dùng để lọc ma trận khi huấn luyện, lặp đến khi ổn định (mục 4.3) |
| Số sách hiển thị ở *"Người đọc sách này cũng thích"* (`ALSO_LIKED_LIMIT`) | 8 (mục 7) |
| Trọng số α (`HYBRID_ALPHA`) | 1,0 / 0,5 / 0,2 (ngưỡng n: 5 và 20, `HYBRID_THRESHOLDS`); 0,5 và 0,2 chọn ở B21c (mục 5.2) |
| Số ứng viên mỗi phương pháp | 100 |
| Số sách tối đa cùng tác giả | 3 |
| Hằng số Bayesian `C` | 5 |
| Trọng số điểm phổ biến kết hợp (`POPULARITY_WEIGHTS`) | bán chạy 0,5 (qua `log(1 + x)`), Bayesian 0,5 (mục 6.3) |
| Thời hạn bộ nhớ đệm Popularity (`POPULAR_CACHE_SECONDS`) | 600 giây |
| Số sách *"Dành cho bạn"* / *"Bán chạy"*, *"Đánh giá cao"* (`HOME_LIMIT`, `POPULAR_LIMIT`) | 12 / 12 (mục 7) |
| Số sách *"Có thể bạn cần thêm"* (`CART_LIMIT`) | 6 (mục 7) |
| Thời hạn bộ nhớ đệm *"Dành cho bạn"* (`USER_HOME_CACHE_SECONDS`) | 3.600 giây (mục 9.2) |
| Ngưỡng liên quan tìm kiếm (`SEARCH_MIN_RELEVANCE`, `SEARCH_RELATIVE_RELEVANCE`) | max(0,05; 0,3 × Cosine cao nhất), tính trên Cosine gốc (mục 8) |
| Ngưỡng dự phòng, số sách dự phòng (`SEARCH_FALLBACK_RELEVANCE`, `SEARCH_FALLBACK_LIMIT`) | 0,02 / 12 |
| Điểm cộng khớp tên (`SEARCH_PHRASE_MATCH_BONUS`, `SEARCH_EXACT_MATCH_BONUS`) | 0,5 khi chứa nguyên cụm, thêm 0,5 khi trùng toàn bộ tên. Lớn hơn hẳn Cosine thường gặp (≤ 0,35) và hệ số cá nhân hóa, nên sách khớp tên luôn đứng trước |
| Hệ số cá nhân hóa kết quả tìm kiếm (`SEARCH_PERSONALIZATION_WEIGHT`) | 0,1 |
| Ngưỡng RapidFuzz, độ dài từ khóa tối thiểu (`FUZZY_THRESHOLD`, `FUZZY_MIN_LENGTH`) | 80 / 4 ký tự (bỏ dấu) |
| Độ dài tối đa của từ khóa (`SEARCH_MAX_KEYWORD_LENGTH`) | 100 ký tự |
| Gợi ý khi đang nhập (`SEARCH_SUGGEST_MIN_LENGTH`, `SEARCH_SUGGEST_LIMITS`) | từ 2 ký tự; 5 sách, 3 tác giả, 3 thể loại |
| Ô trống (`SEARCH_RECENT_KEYWORDS`, `SEARCH_POPULAR_KEYWORDS`, `SEARCH_HOME_BOOKS`) | 5 từ khóa gần đây, 8 từ khóa phổ biến, 4 sách |
| Từ khóa phổ biến (`SEARCH_POPULAR_DAYS`, `SEARCH_POPULAR_MIN_USERS`, `SEARCH_POPULAR_KEYWORDS_CACHE_SECONDS`) | 7 ngày, ít nhất 2 khách hàng, đệm 600 giây |
| *"Có thể bạn cũng thích"* (`SEARCH_SEED_RESULTS`, `SEARCH_RECOMMEND_LIMIT`) | sách tương tự với 3 kết quả đầu; 6 sách |
| Giờ huấn luyện định kỳ (`DAILY_TRAINING_TIME`, biến môi trường `RECOMMENDER_DAILY_TRAINING_TIME`) | 02:00 (giờ Việt Nam) |
| Thời gian gộp thay đổi sách trước khi tính lại TF-IDF (`TFIDF_DEBOUNCE_SECONDS`) | 5 phút, tính từ thay đổi đầu tiên |
| Thời gian tối đa của một lần huấn luyện trước khi coi là treo (`TRAINING_STALE_MINUTES`) | 30 phút |
| Số bản mô hình cũ giữ lại khi dọn file (`ARTIFACTS_KEEP_PREVIOUS`) | 3 (ngoài mô hình đang dùng) |
| Đánh giá: tỷ lệ tập kiểm tra, số gợi ý, ngưỡng liên quan phụ (`EVAL_TEST_RATIO`, `EVAL_K`, `EVAL_RELEVANT_MIN_SCORE`) | 0,2 / 10 / 3 (mục 11) |
| Tinh chỉnh SVD (`EVAL_CV_FOLDS`, `EVAL_SEED`, `EVAL_SVD_PARAM_GRID`) | 3 lượt, seed 42; `n_factors` 10/20/50/100, `reg_all` 0,02/0,05/0,1/0,2/0,4, `n_epochs` 20/50, `lr_all` 0,001/0,002/0,005/0,01 (160 tổ hợp) |
| Thử nghiệm top-N (`EVAL_VALIDATION_RATIO`, `EVAL_PURESVD_FACTORS`, `EVAL_HYBRID_ALPHA_GRID`) | 0,2 dòng cuối của phần huấn luyện làm validation; PureSVD `f` = 10/20/50/100; α 0,0…1,0 bước 0,1 (mục 11.6; chỉ dùng cho `evaluate_topn`) |
| α mốc của thử nghiệm top-N (`EVAL_TOPN_REFERENCE_ALPHA`) | 0,7 / 0,4 (α của B21, trước B21d); chỉ dùng cho `evaluate_topn` (mục 11.6) |
