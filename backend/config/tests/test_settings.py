import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from django.conf import settings


def test_timezone():
    assert settings.TIME_ZONE == "Asia/Ho_Chi_Minh"
    assert settings.USE_TZ is True
    assert settings.APPEND_SLASH is False


def test_shipping_fee():
    assert settings.SHIPPING_FEE == 30000


def test_simple_jwt_lifetimes_and_rotation():
    jwt = settings.SIMPLE_JWT
    assert jwt["ACCESS_TOKEN_LIFETIME"] == timedelta(minutes=30)
    assert jwt["REFRESH_TOKEN_LIFETIME"] == timedelta(days=7)
    assert jwt["ROTATE_REFRESH_TOKENS"] is True
    assert jwt["BLACKLIST_AFTER_ROTATION"] is True
    # Chịu được đồng hồ server lệch/lùi vài giây (iat, exp)
    assert jwt["LEEWAY"] == timedelta(seconds=5)


def test_refresh_cookie_config():
    cookie = settings.REFRESH_COOKIE
    assert cookie["PATH"] == "/api/auth/"
    assert cookie["SAMESITE"] == "Strict"
    assert cookie["MAX_AGE"] == 7 * 24 * 3600


def test_recommender_params():
    rec = settings.RECOMMENDER
    assert rec["INTERACTION_SCORES"] == {
        "view": 1,
        "view_repeat": 2,
        "wishlist": 3,
        "cart": 3,
        "purchase": 5,
    }
    assert rec["VIEW_REPEAT_THRESHOLD"] == 3
    assert rec["CB_FIELD_WEIGHTS"] == {
        "title": 2,
        "authors": 3,
        "categories": 3,
        "publisher": 1,
        "description": 1,
    }
    assert rec["TFIDF_PARAMS"] == {
        "ngram_range": (1, 2),
        "min_df": 1,
        "max_df": 0.8,
        "sublinear_tf": True,
    }
    assert rec["CB_PROFILE_RECENT_BOOKS"] == 30
    assert rec["CB_PREFERRED_CATEGORY_WEIGHT"] == 3
    assert rec["CB_PROFILE_MIN_RATING"] == 3
    assert rec["SIMILAR_BOOKS_STORED"] == 50
    assert rec["SIMILAR_BOOKS_LIMIT"] == 8
    assert rec["SVD_PARAMS"] == {
        "n_factors": 50,
        "n_epochs": 20,
        "lr_all": 0.005,
        "reg_all": 0.02,
        "random_state": 42,
    }
    assert rec["PURESVD_PARAMS"] == {"n_factors": 10, "binary": True, "random_state": 42}
    assert (rec["SVD_MIN_USERS"], rec["SVD_MIN_PAIRS"]) == (50, 1000)
    assert (rec["CF_MIN_USER_BOOKS"], rec["CF_MIN_BOOK_USERS"]) == (5, 5)
    assert rec["ALSO_LIKED_LIMIT"] == 8
    assert rec["HYBRID_ALPHA"] == {"low": 1.0, "mid": 0.5, "high": 0.2}
    assert rec["HYBRID_THRESHOLDS"] == (5, 20)
    assert rec["CANDIDATES_PER_METHOD"] == 100
    assert rec["MAX_BOOKS_PER_AUTHOR"] == 3
    assert rec["BAYESIAN_C"] == 5
    assert rec["POPULARITY_WEIGHTS"] == {"sold": 0.5, "rating": 0.5}
    assert rec["POPULAR_CACHE_SECONDS"] == 600
    assert rec["HOME_LIMIT"] == 12
    assert rec["POPULAR_LIMIT"] == 12
    assert rec["SEARCH_MIN_RELEVANCE"] == 0.05
    assert rec["SEARCH_FALLBACK_RELEVANCE"] == 0.02
    assert rec["SEARCH_PERSONALIZATION_WEIGHT"] == 0.1
    assert rec["FUZZY_THRESHOLD"] == 80
    assert rec["DAILY_TRAINING_TIME"] == "02:00"
    assert rec["TFIDF_DEBOUNCE_SECONDS"] == 300
    assert rec["TRAINING_STALE_MINUTES"] == 30
    assert rec["EVAL_TEST_RATIO"] == 0.2
    assert rec["EVAL_K"] == 10
    assert rec["EVAL_RELEVANT_MIN_SCORE"] == 3
    assert (rec["EVAL_CV_FOLDS"], rec["EVAL_SEED"]) == (3, 42)
    assert rec["EVAL_SVD_PARAM_GRID"] == {
        "n_factors": [10, 20, 50, 100],
        "reg_all": [0.02, 0.05, 0.1, 0.2, 0.4],
        "n_epochs": [20, 50],
        "lr_all": [0.001, 0.002, 0.005, 0.01],
    }
    assert rec["EVAL_VALIDATION_RATIO"] == 0.2
    assert rec["EVAL_PURESVD_FACTORS"] == [10, 20, 50, 100]
    assert rec["EVAL_HYBRID_ALPHA_GRID"] == [round(0.1 * i, 1) for i in range(11)]
    assert rec["EVAL_TOPN_REFERENCE_ALPHA"] == {"mid": 0.7, "high": 0.4}


# ===== Cấu hình chạy thật (B23): đọc lại settings trong tiến trình con, biến môi trường khác =====

BACKEND_DIR = Path(settings.BASE_DIR)
LONG_SECRET = "k" * 60


def load_settings(code: str, **env_changes):
    """Import config.settings trong tiến trình con; giá trị None trong env_changes là xóa biến."""
    env = dict(os.environ)
    for name, value in env_changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return subprocess.run(
        [sys.executable, "-c", f"from config import settings as s; {code}"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_refresh_cookie_secure_by_default_when_env_missing():
    code = "print(s.REFRESH_COOKIE['SECURE'])"
    result = load_settings(code, REFRESH_COOKIE_SECURE=None)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "True"


def test_refresh_cookie_secure_can_be_disabled_for_http_demo():
    result = load_settings("print(s.REFRESH_COOKIE['SECURE'])", REFRESH_COOKIE_SECURE="0")
    assert result.stdout.strip() == "False"


def test_short_secret_key_rejected_when_debug_off():
    result = load_settings("pass", DJANGO_DEBUG="0", DJANGO_SECRET_KEY="ngan-qua")
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert "DJANGO_SECRET_KEY" in result.stderr


def test_long_secret_key_accepted_when_debug_off():
    result = load_settings("print(s.DEBUG)", DJANGO_DEBUG="0", DJANGO_SECRET_KEY=LONG_SECRET)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "False"


def test_short_secret_key_allowed_in_debug():
    result = load_settings("print(s.DEBUG)", DJANGO_DEBUG="1", DJANGO_SECRET_KEY="ngan-qua")
    assert result.returncode == 0, result.stderr
