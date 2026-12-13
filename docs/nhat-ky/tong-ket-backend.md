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

- ~~**Test không ổn định:**~~ **đã sửa.** Trong 4 lần chạy toàn bộ, 1 lần có
  `orders/tests/test_admin_orders_api.py::test_every_transition[completed-confirmed]` nhận 401
  thay vì 400 `INVALID_STATUS_TRANSITION`.
  - **Điều tra:** dùng một plugin pytest tạm trong `/tmp` của container (không sửa repo). Plugin ghi
    chuỗi ngoại lệ gốc của mọi lần xác thực thất bại, vì `_classify` ghi đè message nên body chỉ có
    `TOKEN_INVALID`. Plugin cũng ghi mỗi lần đồng hồ hệ thống nhảy, bằng cách so `time.time()` với
    `time.monotonic()`.
  - **Bằng chứng:**
    - Đồng hồ VM WSL2 (Docker Desktop) bị chỉnh theo chu kỳ khi đồng bộ giờ. Trong 3 lần chạy
      (~14 phút) có 6 lần nhảy quá 0,2 giây, trong đó 2 lần **lùi** (−1,01 giây và −0,55 giây).
    - PyJWT 2.15 từ chối token có `iat` lớn hơn thời điểm hiện tại (`ImmatureSignatureError`), và
      SimpleJWT lúc đó chưa đặt `LEEWAY`. Đã tái hiện tất định: token có `iat = now + 1` bị từ chối
      và nhận 401 `TOKEN_INVALID`.
  - **Nguyên nhân:** lỗi xảy ra khi đồng hồ lùi đúng vào khoảng giữa lúc cấp token và lúc gửi
    request. Test này dễ trúng hơn các test khác vì token được tạo trong fixture `admin_client`, sau
    đó test còn tạo `UserFactory()` (băm PBKDF2 ~200 ms) và đặt đơn rồi mới gửi request.
  - **Đây là lỗi thật của sản phẩm:** nếu đồng hồ server lùi ngay sau khi đăng nhập, cả access token
    lẫn refresh token đều bị từ chối, và người dùng bị đăng xuất.
  - **Nghi vấn đã loại trừ:**
    - Không có test giả lập thời gian cho JWT. `test_place_order_api` có patch `timezone.now` nhưng
      monkeypatch tự hoàn lại, và JWT dùng `datetime.now`.
    - Không test nào ghi đè `SIMPLE_JWT`.
    - Token được tạo mới ở mỗi test, và access token không đi qua blacklist.
    - Bộ nhớ đệm LocMem được xóa giữa các test, và lớp xác thực không dùng bộ nhớ đệm.
    - PostgreSQL không reset sequence khi flush, nên id người dùng không bị dùng lại.
  - **Sửa:** thêm `SIMPLE_JWT["LEEWAY"] = 5 giây` và ghi vào `03-api.md` mục 1.2. Thêm 3 test hồi
    quy trong `accounts/tests/test_authentication.py`:
    - access token có `iat` +2 giây vẫn dùng được;
    - access token có `iat` +60 giây vẫn nhận 401;
    - refresh token có `iat` +2 giây vẫn refresh được.

    Trước khi sửa, 2 test (iat +2 giây) thất bại.
  - **Kiểm tra:** chạy toàn bộ test 10 lần liên tiếp, cả 10 lần đều đạt 972/972. Trong 10 lần đó
    đồng hồ nhảy 22 lần, gồm 2 lần lùi (−0,94 giây và −0,47 giây). Không có token nào bị từ chối vì
    `iat`.
- Có thể bổ sung test cho endpoint kiểm tra sức khỏe và lệnh `import_books` khi có cảnh báo.
