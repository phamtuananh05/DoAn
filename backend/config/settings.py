"""Cấu hình Django. Mọi giá trị bí mật đọc từ biến môi trường (xem .env.example)."""

from datetime import timedelta
from pathlib import Path

import environ
from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Chạy thật (DEBUG tắt): khóa bí mật cũng là khóa ký JWT, phải đủ dài (giá trị mẫu trong
# .env*.example đều ngắn hơn ngưỡng nên cũng bị từ chối)
SECRET_KEY_MIN_LENGTH = 50
if not DEBUG and len(SECRET_KEY) < SECRET_KEY_MIN_LENGTH:
    raise ImproperlyConfigured(
        f"DJANGO_SECRET_KEY phải là chuỗi ngẫu nhiên dài ít nhất {SECRET_KEY_MIN_LENGTH} ký tự "
        "khi DJANGO_DEBUG tắt (xem .env.prod.example)."
    )

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "accounts",
    "catalog",
    "shopping",
    "orders",
    "reviews",
    "interactions",
    "search",
    "recommendations",
    "stats",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST", default="db"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Người dùng đăng nhập bằng email, phân quyền theo role (02-database.md mục 3.1)
AUTH_USER_MODEL = "accounts.User"

# Ngôn ngữ, múi giờ (02-database.md mục 1)
LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

# Đường dẫn API không có dấu "/" ở cuối (03-api.md)
APPEND_SLASH = False

STATIC_URL = "/static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Thư mục lưu mô hình gợi ý đã huấn luyện (Docker volume)
ARTIFACTS_DIR = BASE_DIR / "artifacts"
# Kết quả đánh giá thuật toán gợi ý (B21, lệnh evaluate_recommender)
REPORTS_DIR = BASE_DIR / "reports"

# Redis, Celery
REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/1")
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True

# Bộ nhớ đệm (gợi ý, giới hạn tần suất) dùng Redis
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# ===== Django REST Framework (03-api.md mục 1) =====
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # Kiểm tra is_active ở mỗi request: tài khoản bị khóa → 403 ACCOUNT_LOCKED
        "accounts.authentication.ActiveUserJWTAuthentication",
    ],
    # Mặc định yêu cầu đăng nhập; API công khai khai báo AllowAny
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_PAGINATION_CLASS": "config.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "config.exceptions.api_exception_handler",
    "COERCE_DECIMAL_TO_STRING": False,
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    # Giới hạn tần suất theo IP cho API khai báo throttle_scope (lưu đếm trong CACHES)
    "DEFAULT_THROTTLE_RATES": {
        "login": "10/min",
        "register": "5/min",
        # Tìm kiếm (03-api.md mục 4): gợi ý khi gõ phím gọi nhiều hơn tìm kiếm
        "search_suggestions": "120/min",
        "search": "60/min",
    },
    # Số proxy đứng trước backend (Nginx khi chạy thật) để lấy đúng IP từ X-Forwarded-For.
    # 0: dùng REMOTE_ADDR, không tin header do client tự gửi
    "NUM_PROXIES": env.int("DRF_NUM_PROXIES", default=0),
}

# ===== SimpleJWT (03-api.md mục 1.2) =====
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    # Chấp nhận đồng hồ server lệch/lùi vài giây. PyJWT từ chối token có iat > hiện tại;
    # đồng hồ VM (WSL2, Docker Desktop) có lúc bị chỉnh lùi ~1 giây khi đồng bộ giờ, làm token
    # vừa cấp bị coi là "chưa có hiệu lực" → 401 TOKEN_INVALID. exp cũng được nới thêm 5 giây.
    "LEEWAY": timedelta(seconds=5),
}

# Cookie chứa refresh token: luôn HttpOnly, chỉ gửi kèm các request /api/auth/*.
# Secure mặc định bật khi thiếu biến; chỉ tắt (=0) khi phát triển hoặc demo qua HTTP
REFRESH_COOKIE = {
    "NAME": "refresh_token",
    "PATH": "/api/auth/",
    "SAMESITE": "Strict",
    "MAX_AGE": int(SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
    "SECURE": env.bool("REFRESH_COOKIE_SECURE", default=True),
}

# ===== Nghiệp vụ =====
# Phí vận chuyển (VNĐ), chép vào đơn hàng khi đặt (02-database.md mục 2)
SHIPPING_FEE = 30000
# Ngưỡng "sắp hết hàng" của bộ lọc ?low_stock=true ở trang quản trị sách (03-api.md mục 10.1)
LOW_STOCK_THRESHOLD = 5

# ===== Gợi ý (04-goi-y.md mục 12) =====
RECOMMENDER = {
    # Điểm quy đổi hành vi (mục 2.1); rating dùng số sao
    "INTERACTION_SCORES": {
        "view": 1,
        "view_repeat": 2,
        "wishlist": 3,
        "cart": 3,
        "purchase": 5,
    },
    "VIEW_REPEAT_THRESHOLD": 3,
    # Không ghi thêm lượt xem cùng (người dùng, sách) trong khoảng này (chống đếm trùng)
    "VIEW_DEDUP_MINUTES": 30,
    # Content-based (mục 3)
    # Số lần lặp mỗi trường khi ghép văn bản sách (mục 3.1)
    "CB_FIELD_WEIGHTS": {
        "title": 2,
        "authors": 3,
        "categories": 3,
        "publisher": 1,
        "description": 1,
    },
    # Tham số TfidfVectorizer (mục 3.3); token_pattern, lowercase, norm cố định trong code
    "TFIDF_PARAMS": {"ngram_range": (1, 2), "min_df": 1, "max_df": 0.8, "sublinear_tf": True},
    # Hồ sơ CB: số sách gần nhất, trọng số thể loại quan tâm, bỏ sách đánh giá dưới ngưỡng
    "CB_PROFILE_RECENT_BOOKS": 30,
    "CB_PREFERRED_CATEGORY_WEIGHT": 3,
    "CB_PROFILE_MIN_RATING": 3,
    # Sách tương tự: số lưu sẵn mỗi sách / số hiển thị
    "SIMILAR_BOOKS_STORED": 50,
    "SIMILAR_BOOKS_LIMIT": 8,
    # Collaborative (SVD, mục 4); random_state cố định để huấn luyện tất định
    "SVD_PARAMS": {
        "n_factors": 50,
        "n_epochs": 20,
        "lr_all": 0.005,
        "reg_all": 0.02,
        "random_state": 42,
    },
    # PureSVD (B21d, chọn ở B21c): điểm xếp hạng "Dành cho bạn"; ma trận nhị phân (có tương tác = 1,
    # ô trống = 0), 10 nhân tố; cùng lần huấn luyện và cùng file với SVD ở trên
    "PURESVD_PARAMS": {"n_factors": 10, "binary": True, "random_state": 42},
    # Ngưỡng huấn luyện, tính sau khi lọc ma trận
    "SVD_MIN_USERS": 50,
    "SVD_MIN_PAIRS": 1000,
    # Lọc ma trận (lặp đến khi ổn định): người dùng ≥ 5 sách, sách ≥ 5 người dùng
    "CF_MIN_USER_BOOKS": 5,
    "CF_MIN_BOOK_USERS": 5,
    # Số sách hiển thị ở "Người đọc sách này cũng thích" (mục 7)
    "ALSO_LIKED_LIMIT": 8,
    # Hybrid: alpha theo số sách đã tương tác n (n < 5 / 5 ≤ n < 20 / n ≥ 20); mid, high chọn ở B21c
    "HYBRID_ALPHA": {"low": 1.0, "mid": 0.5, "high": 0.2},
    "HYBRID_THRESHOLDS": (5, 20),
    "CANDIDATES_PER_METHOD": 100,
    "MAX_BOOKS_PER_AUTHOR": 3,
    # Popularity, Preference (mục 6, 7)
    "BAYESIAN_C": 5,
    # Điểm kết hợp: w_sold × minmax(log1p(sold_count)) + w_rating × minmax(Bayesian)
    "POPULARITY_WEIGHTS": {"sold": 0.5, "rating": 0.5},
    "POPULAR_CACHE_SECONDS": 600,
    # Số sách hiển thị ở "Dành cho bạn" và "Bán chạy"/"Đánh giá cao"
    "HOME_LIMIT": 12,
    "POPULAR_LIMIT": 12,
    # Số sách "Có thể bạn cần thêm" ở giỏ hàng (mục 7)
    "CART_LIMIT": 6,
    # Thời hạn bộ nhớ đệm "Dành cho bạn" rec:user:{id}:home (mục 9.2)
    "USER_HOME_CACHE_SECONDS": 3600,
    # Tìm kiếm (mục 8). Ngưỡng tính trên Cosine gốc: sách vào kết quả nếu tên sách/tác giả chứa
    # nguyên cụm từ khóa, hoặc Cosine ≥ max(SEARCH_MIN_RELEVANCE, SEARCH_RELATIVE_RELEVANCE × Cosine
    # cao nhất). Điểm xếp hạng = Cosine + điểm cộng khớp tên + trọng số cá nhân hóa × điểm Hybrid
    "SEARCH_MIN_RELEVANCE": 0.05,
    "SEARCH_RELATIVE_RELEVANCE": 0.3,
    "SEARCH_PHRASE_MATCH_BONUS": 0.5,
    "SEARCH_EXACT_MATCH_BONUS": 0.5,
    "SEARCH_FALLBACK_RELEVANCE": 0.02,
    "SEARCH_FALLBACK_LIMIT": 12,
    "SEARCH_PERSONALIZATION_WEIGHT": 0.1,
    # "Có phải bạn muốn tìm": điểm fuzz.ratio tối thiểu, độ dài từ khóa (bỏ dấu) tối thiểu
    "FUZZY_THRESHOLD": 80,
    "FUZZY_MIN_LENGTH": 4,
    "SEARCH_MAX_KEYWORD_LENGTH": 100,
    # Trạng thái 2 (đang nhập): số gợi ý mỗi loại, độ dài từ khóa tối thiểu
    "SEARCH_SUGGEST_MIN_LENGTH": 2,
    "SEARCH_SUGGEST_LIMITS": {"books": 5, "authors": 3, "categories": 3},
    # Trạng thái 1 (ô trống): từ khóa gần đây, từ khóa phổ biến, sách gợi ý
    "SEARCH_RECENT_KEYWORDS": 5,
    "SEARCH_POPULAR_KEYWORDS": 8,
    "SEARCH_POPULAR_DAYS": 7,
    # Từ khóa phổ biến cần ít nhất ngần này khách hàng khác nhau (chống một người đẩy từ khóa)
    "SEARCH_POPULAR_MIN_USERS": 2,
    "SEARCH_POPULAR_KEYWORDS_CACHE_SECONDS": 600,
    "SEARCH_HOME_BOOKS": 4,
    # "Có thể bạn cũng thích": sách tương tự với SEARCH_SEED_RESULTS kết quả đầu
    "SEARCH_SEED_RESULTS": 3,
    "SEARCH_RECOMMEND_LIMIT": 6,
    # Huấn luyện (mục 9.1). Giờ chạy hằng ngày theo giờ Việt Nam (HH:MM); đổi qua biến môi trường
    # để thử Celery Beat với giờ gần
    "DAILY_TRAINING_TIME": env("RECOMMENDER_DAILY_TRAINING_TIME", default="02:00"),
    # Gộp thay đổi sách trong khoảng này (tính từ thay đổi đầu tiên) thành một lần tính lại TF-IDF
    "TFIDF_DEBOUNCE_SECONDS": 300,
    # Lần chạy running quá thời gian này bị coi là treo: đánh dấu failed, không còn chặn
    "TRAINING_STALE_MINUTES": 30,
    # Dọn file mô hình: giữ mô hình đang dùng và ngần này bản thành công gần nhất trước đó
    "ARTIFACTS_KEEP_PREVIOUS": 3,
    # Đánh giá thuật toán (mục 11): chia theo một mốc thời gian chung, 20% dòng tương tác mới
    # nhất làm tập kiểm tra; danh sách 10 gợi ý; sách liên quan định nghĩa phụ có điểm ≥ 3
    "EVAL_TEST_RATIO": 0.2,
    "EVAL_K": 10,
    "EVAL_RELEVANT_MIN_SCORE": 3,
    # Tinh chỉnh SVD bằng GridSearchCV, kiểm định chéo chỉ trên tập huấn luyện
    "EVAL_CV_FOLDS": 3,
    "EVAL_SEED": 42,
    "EVAL_SVD_PARAM_GRID": {
        "n_factors": [10, 20, 50, 100],
        "reg_all": [0.02, 0.05, 0.1, 0.2, 0.4],
        "n_epochs": [20, 50],
        "lr_all": [0.001, 0.002, 0.005, 0.01],
    },
    # Thử nghiệm top-N (B21c, mục 11.6): chia tiếp phần huấn luyện theo thời gian, 20% dòng cuối
    # làm tập kiểm định để chọn biến thể CF và α; chỉ dùng cho `evaluate_topn`
    "EVAL_VALIDATION_RATIO": 0.2,
    "EVAL_PURESVD_FACTORS": [10, 20, 50, 100],
    "EVAL_HYBRID_ALPHA_GRID": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
    # Cấu hình mốc của B21c (α trước B21d), để `evaluate_topn` chạy lại cho đúng kết quả đã báo cáo
    "EVAL_TOPN_REFERENCE_ALPHA": {"mid": 0.7, "high": 0.4},
}


def _daily_crontab(value: str) -> crontab:
    """ "HH:MM" → crontab chạy hằng ngày (theo CELERY_TIMEZONE)."""
    try:
        hour, minute = (int(part) for part in value.split(":"))
    except ValueError:
        hour = minute = -1
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ImproperlyConfigured(
            f"RECOMMENDER_DAILY_TRAINING_TIME phải có dạng HH:MM, nhận được {value!r}"
        )
    return crontab(hour=hour, minute=minute)


# Celery Beat: huấn luyện TF-IDF và SVD hằng ngày (04-goi-y.md mục 9.1)
CELERY_BEAT_SCHEDULE = {
    "daily-recommender-training": {
        "task": "recommendations.tasks.scheduled_training_task",
        "schedule": _daily_crontab(RECOMMENDER["DAILY_TRAINING_TIME"]),
    },
}

# ===== Ghi log ra console (docker compose logs) =====
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "default"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
