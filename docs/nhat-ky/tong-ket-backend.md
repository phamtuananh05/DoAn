# Tổng kết backend: độ bao phủ test

Đo sau B09b (commit `8f5101f`), ngày 13/12/2026.

## Cách đo

- Công cụ: `pytest-cov` 7.1.0 (`coverage` 7.18.0), thêm vào `backend/requirements-dev.txt`.
- Cấu hình trong `backend/pyproject.toml` (`[tool.coverage.run]`): đo toàn bộ mã trong `backend/`,
  **không tính** `migrations/`, `tests/`, `conftest.py`, `manage.py`, `config/asgi.py`, `config/wsgi.py`.
  Bỏ qua file rỗng (`__init__.py`, `admin.py` chưa dùng: 14 file).
- Đo theo **câu lệnh** (statement coverage), không đo nhánh.
- Lệnh:

```bash
docker compose exec backend pytest --cov --cov-report=term-missing:skip-covered
```

- Tỷ lệ theo app được cộng gộp từ từng file (`coverage json`), lấy phần đầu đường dẫn làm tên app.
  Số test là số mục pytest thu thập được (`pytest --collect-only`), mỗi bộ tham số của test
  `parametrize` tính là một test.

## Kết quả

Toàn bộ **969 test đạt** (khoảng 4 phút 50 giây khi bật đo coverage).

| App | Số test | Câu lệnh | Chưa chạy | Bao phủ |
|---|---:|---:|---:|---:|
| `accounts` | 133 | 470 | 6 | 98,72% |
| `catalog` | 267 | 901 | 33 | 96,34% |
| `config` | 126 | 202 | 7 | 96,53% |
| `interactions` | 25 | 60 | 1 | 98,33% |
| `orders` | 156 | 372 | 4 | 98,92% |
| `recommendations` | 11 | 61 | 1 | 98,36% |
| `reviews` | 115 | 194 | 3 | 98,45% |
| `search` | 3 | 26 | 1 | 96,15% |
| `shopping` | 98 | 233 | 2 | 99,14% |
| `stats` | 35 | 129 | 0 | 100,00% |
| **Tổng** | **969** | **2.648** | **58** | **97,81%** |

`recommendations` và `search` mới có model và hàm xóa bộ nhớ đệm; phần chính làm ở các bước sau,
nên số test của hai app này còn ít.

## Các dòng chưa được chạy

| Nhóm | Vị trí | Số dòng |
|---|---|---:|
| `__str__` của model | `accounts`, `catalog`, `orders`, `shopping`, `interactions`, `recommendations`, `reviews`, `search` | 16 |
| Bắt lỗi khi ghi đồng thời (`IntegrityError`, `DatabaseError`, `ProtectedError`) mà test chưa tạo được | `catalog/services.py` (thêm/sửa/xóa tác giả, thể loại, nhà xuất bản; lưu một dòng khi nhập sách), `accounts/services.py:57-58` (đăng ký trùng email), `reviews/services.py:88-89` (đánh giá trùng) | 17 |
| Kiểm tra dữ liệu nhập sách hiếm gặp (số vượt giới hạn trên, giá trị quá dài, thừa cột, file không phải UTF-8) | `catalog/services.py` | 8 |
| Nhánh phòng thủ khác (bản ghi bị xóa giữa hai truy vấn, lỗi DRF ít gặp, lỗi 500) | `catalog/services.py`, `config/exceptions.py`, `orders/services.py:283,290`, `accounts/models.py:20`, `accounts/services.py:123` | 15 |
| Endpoint kiểm tra sức khỏe | `config/urls.py:10` | 1 |
| In cảnh báo của lệnh `import_books` | `catalog/management/commands/import_books.py:26` | 1 |
| **Tổng** | | **58** |

Không còn quy tắc nghiệp vụ nào nằm trong các dòng chưa chạy: phần còn thiếu là `__str__`,
nhánh phòng thủ và các tình huống tranh chấp khó tái hiện trong test.

## Vấn đề còn lại

- **Test không ổn định:** trong 4 lần chạy toàn bộ, 1 lần có
  `orders/tests/test_admin_orders_api.py::test_every_transition[completed-confirmed]` nhận 401
  thay vì 400 `INVALID_STATUS_TRANSITION`. Chạy riêng test này và chạy lặp lại app `orders` 3 lần
  đều đạt. Chưa rõ nguyên nhân (nghi do ảnh hưởng từ các test `transaction=True` chạy trước).
  Cần theo dõi và tìm nguyên nhân.
- Có thể bổ sung test cho endpoint kiểm tra sức khỏe và lệnh `import_books` khi có cảnh báo.
