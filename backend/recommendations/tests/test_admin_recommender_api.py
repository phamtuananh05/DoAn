"""API quản trị mô hình gợi ý (03-api.md mục 10.3, UC25, B19). Tác vụ Celery chạy đồng bộ."""

from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import AdminFactory, UserFactory
from catalog.factories import BookFactory
from catalog.models import Book
from interactions.factories import UserInteractionFactory
from recommendations import tasks, training
from recommendations.factories import ModelTrainingRunFactory
from recommendations.models import ModelTrainingRun
from recommendations.tests.test_collaborative import make_books, make_users, rate_grid

pytestmark = pytest.mark.django_db

STATUS = "/api/admin/recommender/status"
RUNS = "/api/admin/recommender/runs"
TRAIN = "/api/admin/recommender/train"


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture
def admin():
    return AdminFactory(full_name="Quản trị viên A")


@pytest.fixture
def api(admin):
    return client_for(admin)


@pytest.fixture
def books():
    return [
        BookFactory(title=f"Sách {i}", description=f"Nội dung riêng số {i} về chủ đề {i}.")
        for i in range(3)
    ]


# ===== Quyền =====


@pytest.mark.parametrize(("method", "url"), [("get", STATUS), ("get", RUNS), ("post", TRAIN)])
def test_requires_admin(method, url):
    assert getattr(client_for(), method)(url).status_code == 401
    response = getattr(client_for(UserFactory()), method)(url)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"
    assert not ModelTrainingRun.objects.exists()


# ===== POST /train =====


def test_train_tfidf_runs_and_succeeds(api, admin, books):
    response = api.post(TRAIN, {"model_type": "tfidf"})

    assert response.status_code == 202
    (run_id,) = response.json()["run_ids"]
    run = ModelTrainingRun.objects.get(pk=run_id)
    assert (run.model_type, run.status, run.trigger) == ("tfidf", "success", "manual")
    assert run.triggered_by == admin
    # Huấn luyện xong thì không còn chặn
    assert api.post(TRAIN, {"model_type": "tfidf"}).status_code == 202


def test_train_all_returns_two_runs(api, books):
    rate_grid(make_users(50), make_books(20))
    response = api.post(TRAIN, {"model_type": "all"})

    assert response.status_code == 202
    run_ids = response.json()["run_ids"]
    runs = ModelTrainingRun.objects.filter(pk__in=run_ids).order_by("id")
    assert [(r.model_type, r.status) for r in runs] == [("tfidf", "success"), ("svd", "success")]


def test_train_while_running_returns_409(api):
    with mock.patch.object(tasks.train_model_task, "delay"):
        first = api.post(TRAIN, {"model_type": "svd"})
    assert first.status_code == 202

    for model_type in ("svd", "all"):
        response = api.post(TRAIN, {"model_type": model_type})
        assert response.status_code == 409
        error = response.json()["error"]
        assert error["code"] == "TRAINING_RUNNING"
        assert error["message"] == "Đang có lần huấn luyện SVD chạy, vui lòng đợi hoàn tất."
        assert error["details"] == {"model_types": ["svd"]}
    assert ModelTrainingRun.objects.count() == 1


def test_stale_run_no_longer_blocks(api, books):
    stale = ModelTrainingRunFactory(
        status="running", started_at=timezone.now() - timedelta(minutes=31)
    )
    response = api.post(TRAIN, {"model_type": "tfidf"})
    assert response.status_code == 202
    stale.refresh_from_db()
    assert stale.status == "failed"


def test_failed_training_keeps_old_model(api, books):
    api.post(TRAIN, {"model_type": "tfidf"})
    Book.objects.update(is_active=False)

    response = api.post(TRAIN, {"model_type": "tfidf"})

    assert response.status_code == 202
    failed = ModelTrainingRun.objects.get(pk=response.json()["run_ids"][0])
    assert failed.status == "failed"
    tfidf = api.get(STATUS).json()["models"]["tfidf"]
    assert tfidf["latest"]["id"] == failed.id
    assert tfidf["current"]["status"] == "success"
    assert tfidf["current"]["id"] != failed.id


@pytest.mark.parametrize("body", [{}, {"model_type": "abc"}, {"model_type": None}])
def test_train_validates_model_type(api, body):
    response = api.post(TRAIN, body)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "model_type" in response.json()["error"]["details"]


def test_enqueue_failure_marks_runs_failed(api):
    with mock.patch.object(tasks.train_model_task, "delay", side_effect=ConnectionError):
        response = api.post(TRAIN, {"model_type": "all"})

    assert response.status_code == 503
    assert set(ModelTrainingRun.objects.values_list("status", flat=True)) == {"failed"}
    assert cache_locks_free()


def cache_locks_free():
    from django.core.cache import cache

    return all(cache.get(training.lock_key(t)) is None for t in training.MODEL_TYPES)


# ===== GET /status =====


def test_status_without_runs(api):
    UserFactory()
    BookFactory(is_active=False)
    UserInteractionFactory()

    body = api.get(STATUS).json()

    assert body["is_running"] is False
    for model_type in ("tfidf", "svd"):
        assert body["models"][model_type] == {"current": None, "latest": None, "is_running": False}
    # UserInteractionFactory tạo thêm một khách hàng và một sách đang bán
    assert body["data"] == {"num_customers": 2, "num_active_books": 1, "num_interactions": 1}


def test_status_shows_running_and_current(api, books):
    api.post(TRAIN, {"model_type": "tfidf"})
    with mock.patch.object(tasks.train_model_task, "delay"):
        api.post(TRAIN, {"model_type": "tfidf"})

    body = api.get(STATUS).json()
    tfidf = body["models"]["tfidf"]
    assert body["is_running"] is True
    assert tfidf["is_running"] is True
    assert tfidf["latest"]["status"] == "running"
    assert tfidf["latest"]["duration_seconds"] is None
    assert tfidf["current"]["status"] == "success"
    assert tfidf["current"]["metrics"]["vocab_size"] > 0
    assert body["models"]["svd"]["is_running"] is False


def test_status_marks_stale_runs(api):
    stale = ModelTrainingRunFactory(
        model_type="svd", status="running", started_at=timezone.now() - timedelta(minutes=45)
    )
    body = api.get(STATUS).json()
    assert body["is_running"] is False
    assert body["models"]["svd"]["latest"]["id"] == stale.id
    assert body["models"]["svd"]["latest"]["status"] == "failed"


# ===== GET /runs =====


def test_runs_are_paginated_newest_first_with_filter(api, admin):
    now = timezone.now()
    for i in range(25):
        ModelTrainingRunFactory(
            model_type="tfidf" if i % 2 else "svd",
            status="success",
            started_at=now - timedelta(minutes=100 - i),
            finished_at=now - timedelta(minutes=100 - i, seconds=-2),
            triggered_by=admin if i == 24 else None,
        )

    page = api.get(RUNS).json()
    assert page["count"] == 25
    assert len(page["results"]) == 20
    first = page["results"][0]
    assert first["triggered_by"] == {
        "id": admin.id,
        "email": admin.email,
        "full_name": "Quản trị viên A",
    }
    assert first["duration_seconds"] == 2.0
    started = [r["started_at"] for r in page["results"]]
    assert started == sorted(started, reverse=True)
    assert len(api.get(RUNS, {"page": 2}).json()["results"]) == 5

    tfidf = api.get(RUNS, {"model_type": "tfidf"}).json()
    assert tfidf["count"] == 12
    assert {r["model_type"] for r in tfidf["results"]} == {"tfidf"}


def test_runs_rejects_unknown_model_type(api):
    response = api.get(RUNS, {"model_type": "abc"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_runs_marks_stale_runs(api):
    ModelTrainingRunFactory(status="running", started_at=timezone.now() - timedelta(minutes=31))
    (row,) = api.get(RUNS).json()["results"]
    assert row["status"] == "failed"
    assert row["error_message"].startswith("Quá 30 phút")
