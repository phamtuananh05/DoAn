# Sơ đồ cơ sở dữ liệu

Sơ đồ ER của 16 bảng nghiệp vụ, lấy từ các model hiện tại trong `backend/*/models.py`.
Không gồm các bảng hệ thống của Django (`django_*`, `auth_*`) và SimpleJWT (`token_blacklist_*`).
Mô tả chi tiết ràng buộc, quy tắc snapshot và quy tắc xóa xem `02-database.md`.

Mọi khóa chính `id` là `bigint` tự tăng. Tiền tệ là `decimal(12,0)` (VNĐ).

```mermaid
erDiagram
    users {
        bigint id PK
        varchar email UK "chữ thường, duy nhất theo lower(email)"
        varchar password
        varchar full_name
        varchar phone
        varchar address
        varchar role "customer | admin"
        boolean is_active "FALSE = bị khóa"
        boolean is_simulated
        timestamptz date_joined
        timestamptz last_login
    }

    user_preferred_categories {
        bigint id PK
        bigint user_id FK "UK (user_id, category_id)"
        bigint category_id FK
        timestamptz created_at
    }

    categories {
        bigint id PK
        varchar name UK
        varchar slug UK
        text description
    }

    authors {
        bigint id PK
        varchar name
        text bio
    }

    publishers {
        bigint id PK
        varchar name UK
    }

    books {
        bigint id PK
        varchar title
        varchar slug UK
        text description "dùng cho TF-IDF"
        decimal price "CHECK >= 0"
        int stock "CHECK >= 0"
        varchar cover_image "NULL = ảnh giữ chỗ"
        bigint publisher_id FK
        smallint publish_year
        int pages
        boolean is_active "FALSE = bị ẩn"
        int sold_count
        decimal avg_rating
        int rating_count
        timestamptz created_at
        timestamptz updated_at
    }

    book_authors {
        bigint id PK
        bigint book_id FK "UK (book_id, author_id)"
        bigint author_id FK
        smallint position "UK (book_id, position)"
    }

    book_categories {
        bigint id PK
        bigint book_id FK "UK (book_id, category_id)"
        bigint category_id FK
    }

    cart_items {
        bigint id PK
        bigint user_id FK "UK (user_id, book_id)"
        bigint book_id FK
        int quantity "CHECK >= 1"
        timestamptz added_at
    }

    wishlists {
        bigint id PK
        bigint user_id FK "UK (user_id, book_id)"
        bigint book_id FK
        timestamptz created_at
    }

    orders {
        bigint id PK
        varchar code UK "DH + YYYYMMDD + id"
        bigint user_id FK
        varchar recipient_name "snapshot"
        varchar recipient_phone "snapshot"
        varchar shipping_address "snapshot"
        text note
        decimal subtotal
        decimal shipping_fee "snapshot từ settings.SHIPPING_FEE"
        decimal total_amount
        varchar payment_method "COD"
        varchar status "pending | confirmed | shipping | completed | cancelled"
        timestamptz created_at
        timestamptz updated_at
        timestamptz completed_at
        timestamptz cancelled_at
    }

    order_items {
        bigint id PK
        bigint order_id FK
        bigint book_id FK
        varchar book_title "snapshot"
        decimal unit_price "snapshot"
        int quantity "CHECK >= 1"
    }

    reviews {
        bigint id PK
        bigint user_id FK "UK (user_id, book_id)"
        bigint book_id FK
        smallint rating "CHECK 1..5"
        text comment
        boolean is_visible
        timestamptz created_at
        timestamptz updated_at
    }

    user_interactions {
        bigint id PK
        bigint user_id FK
        bigint book_id FK
        varchar type "view | wishlist | cart | purchase | rating"
        smallint value "số sao khi type = rating"
        boolean is_simulated
        timestamptz created_at
    }

    search_logs {
        bigint id PK
        bigint user_id FK "NULL = khách vãng lai"
        varchar keyword "đã chuẩn hóa"
        bigint category_id FK "nullable"
        int result_count
        timestamptz created_at
    }

    model_training_runs {
        bigint id PK
        varchar model_type "tfidf | svd"
        varchar status "running | success | failed"
        varchar trigger "schedule | manual | data_change"
        bigint triggered_by FK "nullable"
        int num_users
        int num_books
        int num_interactions
        jsonb metrics
        varchar artifact_path
        text error_message
        timestamptz started_at
        timestamptz finished_at
    }

    %% Danh mục sách
    publishers ||--o{ books : "xuất bản (PROTECT)"
    books ||--o{ book_authors : "CASCADE"
    authors ||--o{ book_authors : "PROTECT"
    books ||--o{ book_categories : "CASCADE"
    categories ||--o{ book_categories : "PROTECT"

    %% Người dùng
    users ||--o{ user_preferred_categories : "quan tâm (CASCADE)"
    categories ||--o{ user_preferred_categories : "CASCADE"

    %% Giỏ hàng, yêu thích
    users ||--o{ cart_items : "CASCADE"
    books ||--o{ cart_items : "CASCADE"
    users ||--o{ wishlists : "CASCADE"
    books ||--o{ wishlists : "CASCADE"

    %% Đơn hàng
    users ||--o{ orders : "đặt (PROTECT)"
    orders ||--|{ order_items : "gồm (CASCADE)"
    books ||--o{ order_items : "PROTECT"

    %% Đánh giá
    users ||--o{ reviews : "viết (CASCADE)"
    books ||--o{ reviews : "PROTECT"

    %% Hành vi, tìm kiếm, huấn luyện
    users ||--o{ user_interactions : "CASCADE"
    books ||--o{ user_interactions : "CASCADE"
    users |o--o{ search_logs : "SET NULL"
    categories |o--o{ search_logs : "lọc theo (SET NULL)"
    users |o--o{ model_training_runs : "kích hoạt (SET NULL)"
```

## Ghi chú

- Nhãn trên mỗi quan hệ ghi hành vi `on_delete` của khóa ngoại.
- `user_interactions` có ràng buộc duy nhất có điều kiện: mỗi cặp `(user_id, book_id)` chỉ có một dòng `type = 'rating'`.
- Chỉ mục phụ: `user_interactions(user_id, created_at)`, `user_interactions(type)`, `search_logs(keyword)`, `search_logs(user_id, created_at)`.
- Sách và người dùng không bị xóa, chỉ ẩn (`books.is_active`) hoặc khóa (`users.is_active`).
