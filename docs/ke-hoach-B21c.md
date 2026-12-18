# Kế hoạch B21c: Thử nghiệm cải thiện CF/Hybrid cho top-N, có tập kiểm định riêng

## Bối cảnh

B21b (dữ liệu đã sửa thiên lệch thời gian) cho P@10 (mọi tương tác): CB 0,183 > Hybrid 0,140 > Popularity 0,075 > CF 0,059. SVD của Surprise tối ưu dự đoán điểm (RMSE), không hợp bài toán top-N trên hành vi ngầm (Cremonesi, Koren, Turrin, RecSys 2010). B21c thử các biến thể CF và lưới α của Hybrid, **mọi lựa chọn quyết định trên tập kiểm định (validation) tách từ phần huấn luyện**; tập kiểm tra chỉ dùng **đúng một lần** cho cấu hình đã chọn. Không đổi mô hình đang dùng, không đổi khóa settings mà hệ thống thật đang dùng. Sau khi có kết quả: trình bảng và hỏi người dùng có áp dụng vào hệ thống thật không (ảnh hưởng tới B16/B17).

Bước đầu tiên khi được duyệt: chép kế hoạch này vào `docs/ke-hoach-B21c.md`.

## Đã chốt với người dùng

- **Lệnh mới** `evaluate_topn`, module mới `recommendations/evaluation_topn.py` (+ `evaluation_topn_report.py`); file kết quả riêng `reports/topn_*`. Báo cáo B21 (`reports/evaluation*`) giữ nguyên.
- **PureSVD thử cả điểm 1–5 và nhị phân** (có tương tác = 1), ô trống = 0, mỗi loại 4 số nhân tố → 8 cấu hình.
- **Biến thể q_i chỉ cộng cosine > 0** (giống also-liked, `collaborative.similar_book_ids`).
- **Được thêm khóa chỉ dùng cho đánh giá** vào `settings.RECOMMENDER`: `EVAL_VALIDATION_RATIO = 0.2`, `EVAL_PURESVD_FACTORS = [10, 20, 50, 100]`, `EVAL_HYBRID_ALPHA_GRID = [0.0, 0.1, …, 1.0]`. Không đổi `SVD_PARAMS`, `HYBRID_ALPHA`, `HYBRID_THRESHOLDS`.

## 1. Giao thức train' / validation / test

- **Mốc `T`:** giữ nguyên `evaluation.split_interactions()` (80/20 theo dòng trên toàn bộ tương tác).
- **Mốc `T_val`:** trong các dòng trước `T` (sắp xếp `(created_at, id)`), `T_val` là `created_at` của dòng ở vị trí `floor(n_train × (1 − EVAL_VALIDATION_RATIO))`; dòng cùng thời điểm luôn chung một phía.
  - train' = dòng `< T_val`; validation = dòng trong `[T_val, T)`.
  - Cặp validation = cặp **mới** (không có dòng nào trước `T_val`), điểm tính từ dòng trong `[T_val, T)`. Cặp tiếp diễn bị loại.
  - Người dùng validation: có dòng trong train' và có sách liên quan trong validation.
- **Tổng quát hóa hàm chia:** tách lõi của `split_interactions` thành `split_by_time(end=None, ratio)` — chỉ xét dòng `< end`. `split_interactions()` = `split_by_time(None, EVAL_TEST_RATIO)` (hành vi B21 giữ nguyên, test B21 vẫn đạt); validation = `split_by_time(T, EVAL_VALIDATION_RATIO)`. Cần `interest_scores(before=T_val)` cho train' và `interest_scores(since=T_val, before=T)` cho validation (hàm đã hỗ trợ cả hai bộ lọc cùng lúc).
- **Chống rò rỉ trong giai đoạn chọn:** mọi thứ học từ hành vi (điểm, ma trận, SVD/PureSVD, hồ sơ CB, `n` cho α, Popularity với mốc `T_val`) chỉ từ train'. Ứng viên trừ sách đã tương tác trong train'.
- **Giai đoạn chọn chỉ nhận dữ liệu validation:** hàm `run_selection(fold)` nhận một đối tượng `Fold` (điểm học + cặp đánh giá + mốc) dựng từ dòng `< T`; hàm `select_best(rows)` chỉ nhận danh sách kết quả validation. Dữ liệu sau `T` không được truyền vào.
- **Tiêu chí chọn:** P@10 trung bình (định nghĩa chính: mọi tương tác, nhóm (a)) trên validation; bằng nhau thì R@10; vẫn bằng thì cấu hình đứng trước trong thứ tự cố định — **mốc so sánh (SVD Surprise / α hiện tại) đứng đầu**, nên "không hơn thì giữ cấu hình hiện tại".
- **Đánh giá cuối:** học lại cấu hình đã chọn trên toàn bộ train (`< T`), đánh giá trên test **một lần**, cùng quy trình xếp hạng của B21.

## 2. Biến thể CF (giai đoạn 1, trên validation)

Mọi biến thể dùng **cùng ma trận đã lọc 5/5** (`collaborative.build_rating_matrix(scores=train')`, kiểm tra ngưỡng `check_thresholds`): người dùng không có trong ma trận → danh sách CF rỗng, Hybrid α = 1 (giữ đúng điều kiện dùng CF mục 4.3).

a) **SVD Surprise** (`SVD_PARAMS` mặc định, `collaborative.fit_svd`, điểm `r̂(u, i)` qua `user_cf_scores`) — mốc so sánh.

b) **PureSVD** (Cremonesi 2010): ma trận dày người dùng × sách từ cặp đã lọc, ô trống = 0; giá trị = điểm 1–5 hoặc nhị phân. `TruncatedSVD(n_components=f, algorithm="arpack", random_state=EVAL_SEED)` của scikit-learn; điểm(u, ·) = `r_u · V_fᵀ · V_f` (tích tái tạo `U Σ Vᵀ`). Thử `f ∈ EVAL_PURESVD_FACTORS`; bỏ qua `f ≥ min(số người, số sách)` và ghi chú. Dataclass `PureSvdModel` có `has_user`, `user_scores(user_id) → dict[book_id, float]`.

c) **Theo vector sách q_i của SVD (a):** `điểm(u, i) = Σ_j w_uj · max(0, cos(q_i, q_j))` trên các sách `j` người dùng đã tương tác trong train' và có trong mô hình, `w_uj` = điểm quan tâm; dùng `collaborative._item_similarity(qi)`. Không tính cho chính `j` (đã bị loại khỏi ứng viên).

Bảng validation: 1 + 8 + 1 = 10 cấu hình CF, P@10, R@10, độ phủ (cả hai định nghĩa liên quan; chọn theo định nghĩa chính).

## 3. Hybrid (giai đoạn 2, trên validation)

- Với CF tốt nhất ở giai đoạn 1: lưới `α_mid` (nhóm 5–19 sách) × `α_high` (nhóm ≥ 20) trên `EVAL_HYBRID_ALPHA_GRID` (0,0…1,0, gồm 1,0); nhóm < 5 và người không có trong mô hình giữ α = 1,0. Cấu hình hiện tại (0,7 / 0,4) xếp đầu thứ tự để thắng khi bằng điểm.
- `evaluation.rank_hybrid` thêm tham số tùy chọn `alpha=None` (None → `hybrid.hybrid_alpha` như cũ). Tính danh sách mỗi người cho từng α một lần, rồi ghép 121 tổ hợp bằng cách cộng chỉ số theo nhóm (không xếp hạng lại).
- Báo bảng theo từng nhóm và toàn bộ (top tổ hợp + cấu hình hiện tại) trong CSV/JSON.
- **Bảng kết quả (lệnh in ra, JSON, nhật ký) ghi P@10 (và R@10) validation của 5 tổ hợp α tốt nhất và của cấu hình hiện tại (0,7 / 0,4)**, kèm chênh lệch so với tổ hợp tốt nhất, để thấy khoảng cách (người dùng yêu cầu khi duyệt).

## 4. Báo cáo (`reports/`)

| File | Nội dung |
|---|---|
| `topn.json` | Mốc `T_val`, `T`, số liệu chia của hai lần, ma trận, mọi kết quả validation, cấu hình được chọn, bảng test, thời gian chạy |
| `topn_validation_cf.csv` | 10 cấu hình CF × định nghĩa liên quan → P@10, R@10, độ phủ, số người |
| `topn_validation_hybrid.csv` | 121 tổ hợp (α_mid, α_high) → P@10, R@10 toàn bộ và theo nhóm |
| `topn_test.csv` | Popularity, CB, CF (SVD hiện tại), CF (biến thể chọn), Hybrid (hiện tại), Hybrid (cấu hình chọn) × 2 định nghĩa → P@10, R@10, độ phủ |
| `topn_validation_cf.png` | P@10, R@10 các biến thể CF trên validation |
| `topn_test.png` | P@10, R@10 sáu phương pháp trên test |

Biểu đồ dùng lại style của `evaluation_report.py` (`_new_figure`, `vn_number`, `SERIES_COLORS`, dpi 200, DejaVu Sans); đọc skill `dataviz` trước khi viết biểu đồ. Lệnh in bảng tóm tắt và ghi rõ cấu hình được chọn; nếu chọn đúng mốc so sánh thì in "Không biến thể nào hơn mốc so sánh trên validation".

## 5. File thay đổi

- Mới: `backend/recommendations/evaluation_topn.py`, `evaluation_topn_report.py`, `management/commands/evaluate_topn.py`, `tests/test_evaluation_topn.py`, `backend/reports/topn_*`.
- Sửa (tương thích ngược): `evaluation.py` (`split_by_time`, tham số `alpha` của `rank_hybrid`); `config/settings.py` (3 khóa `EVAL_*`), `config/tests/test_settings.py`.
- Tài liệu: `docs/04-goi-y.md` mục 11 (thêm 11.6 giao thức train'/validation/test và lệnh `evaluate_topn`) và mục 12 (3 tham số); `docs/05-ke-hoach.md` (ghi chú B21c dưới B21); `docs/nhat-ky/B21c.md`; `CLAUDE.md` (thêm lệnh `evaluate_topn`); `docs/ke-hoach-B21c.md` (xóa khi xong, như B21b).

## 6. Test (`test_evaluation_topn.py`, dùng fixture/kiểu dữ liệu nhỏ như `test_evaluation.py`)

- Mốc `T_val` đúng vị trí; train' không chứa dòng `≥ T_val`; validation chỉ chứa dòng trong `[T_val, T)`, chỉ cặp mới; cặp tiếp diễn bị loại.
- **Test không dùng khi chọn:** kết quả `run_selection` và cấu hình được chọn giống hệt khi xóa/sửa mọi dòng `≥ T` (ví dụ thêm dòng sau `T` khiến biến thể khác thắng trên test mà lựa chọn không đổi); `select_best` chỉ nhận dữ liệu validation.
- `select_best`: P@10 cao hơn thắng; bằng thì R@10; bằng nữa thì mốc so sánh.
- PureSVD tính tay: ma trận `[[1,1,0],[1,1,0],[0,0,1]]`, `f = 1` → người 0, 1 có điểm 1 ở sách 0, 1 và 0 ở sách 2; người 2 toàn 0. Nhị phân và 1–5 cho kết quả khác nhau đúng như tính tay trên ví dụ thứ hai.
- q_i tính tay: `q1=(1,0)`, `q2=(0,1)`, `q3=(1,1)`, `q4=(−1,0)`; người dùng có sách 1 (điểm 5), sách 2 (điểm 1) → điểm(3) = 6/√2, điểm(4) = 0 (cosine âm bị cắt).
- α override: `rank_hybrid(alpha=...)` dùng α truyền vào; nhóm < 5 luôn 1,0; ghép lưới bằng cộng theo nhóm cho cùng kết quả với tính trực tiếp.
- Tất định: chạy hai lần cho JSON giống hệt (trừ thời gian chạy).
- Chỉ đọc: không `INSERT`/`UPDATE`/`DELETE`, không thêm `model_training_runs`, không ghi `artifacts/` (theo mẫu `test_evaluate_is_read_only`).
- Lệnh ghi đủ 6 file; thiếu dữ liệu SVD vẫn chạy (ghi chú, không chọn được CF).

## 7. Kiểm tra

```bash
docker compose exec backend ruff format --check . && docker compose exec backend ruff check .
docker compose exec backend pytest recommendations/tests/test_evaluation_topn.py recommendations/tests/test_evaluation.py
docker compose exec backend pytest                      # toàn bộ, kỳ vọng 1408 + test mới đạt
docker compose exec backend python manage.py evaluate_topn   # chạy 2 lần, so JSON
```

- So `model_training_runs` trước/sau (mô hình đang dùng không đổi); mở 2 ảnh PNG kiểm tra chữ tiếng Việt và nhãn.
- Ghi nhật ký `docs/nhat-ky/B21c.md` (bảng validation, bảng test, cấu hình chọn, nhận xét), commit `B21c: Thử nghiệm cải thiện CF/Hybrid có tập kiểm định` (không có dòng Co-Authored-By).
- **Sau đó trình bảng kết quả và hỏi người dùng** có áp dụng vào hệ thống thật không, nêu ảnh hưởng tới B16 (mô hình CF, also-liked dùng q_i) và B17 (α, `user_cf_scores`). Không tự áp dụng.
