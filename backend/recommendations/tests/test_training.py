"""Điều phối huấn luyện (B19): khóa chạy trùng, lần chạy treo, dọn file, gộp thay đổi sách,
tác vụ Celery, lịch Beat, xóa dữ liệu mô phỏng (04-goi-y.md mục 9.1)."""

from datetime import timedelta
from io import StringIO
from unittest import mock

import pytest
from django.conf import settings as django_settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from accounts.models import User
from catalog.factories import BookFactory
from catalog.models import Book
from recommendations import tasks, training
from recommendations.artifacts import current_run
from recommendations.collaborative import get_svd_model
from recommendations.content_based import get_tfidf_model
from recommendations.factories import ModelTrainingRunFactory
from recommendations.models import ModelTrainingRun
from recommendations.services import (
    notify_books_content_changed_on_commit,
    on_book_content_changed,
    similar_cf_cache_key,
)
from recommendations.simulation import clear_simulated_data
from recommendations.tests.test_collaborative import make_books, make_users, rate_grid

pytestmark = pytest.mark.django_db

TFIDF, SVD = training.TFIDF, training.SVD
RUNNING = ModelTrainingRun.Status.RUNNING
SUCCESS = ModelTrainingRun.Status.SUCCESS
FAILED = ModelTrainingRun.Status.FAILED


@pytest.fixture
def books():
    return [
        BookFactory(title=f"Sách {i}", description=f"Nội dung riêng số {i} về chủ đề {i}.")
        for i in range(3)
    ]


@pytest.fixture
def svd_data():
    rate_grid(make_users(50), make_books(20))


def lock_value(model_type):
    return cache.get(training.lock_key(model_type))


def running_run(model_type=TFIDF, minutes_ago=0):
    return ModelTrainingRunFactory(
        model_type=model_type,
        status=RUNNING,
        started_at=timezone.now() - timedelta(minutes=minutes_ago),
    )


def files(artifacts_dir, model_type):
    folder = artifacts_dir / model_type
    return sorted(f"{model_type}/{p.name}" for p in folder.glob("*.joblib"))


# ===== Khóa chạy trùng =====


def test_start_runs_creates_running_rows_and_holds_lock():
    runs = training.start_runs([TFIDF, SVD], ModelTrainingRun.Trigger.MANUAL)

    assert [(r.model_type, r.status) for r in runs] == [(TFIDF, RUNNING), (SVD, RUNNING)]
    assert lock_value(TFIDF) == runs[0].id
    assert lock_value(SVD) == runs[1].id


def test_second_start_is_blocked_without_new_row():
    training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)

    with pytest.raises(training.TrainingRunningError) as error:
        training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert error.value.model_types == [TFIDF]
    assert "TF-IDF" in str(error.value)
    assert ModelTrainingRun.objects.count() == 1


def test_all_is_blocked_when_one_type_runs_and_releases_other_lock():
    (svd_run,) = training.start_runs([SVD], ModelTrainingRun.Trigger.MANUAL)

    with pytest.raises(training.TrainingRunningError) as error:
        training.start_runs([TFIDF, SVD], ModelTrainingRun.Trigger.MANUAL)
    assert error.value.model_types == [SVD]
    # Không tạo dòng nào, khóa TF-IDF vừa lấy được trả lại
    assert ModelTrainingRun.objects.count() == 1
    assert lock_value(TFIDF) is None
    assert lock_value(SVD) == svd_run.id


def test_running_row_blocks_even_without_lock():
    # Ví dụ Redis vừa khởi động lại: mất khóa nhưng dòng running vẫn còn
    running_run(TFIDF)
    with pytest.raises(training.TrainingRunningError):
        training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert lock_value(TFIDF) is None


def test_other_type_is_not_blocked():
    training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    (run,) = training.start_runs([SVD], ModelTrainingRun.Trigger.MANUAL)
    assert run.model_type == SVD


def test_release_lock_only_by_owner():
    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    training.release_lock(TFIDF, run.id + 1)
    assert lock_value(TFIDF) == run.id
    training.release_lock(TFIDF, run.id)
    assert lock_value(TFIDF) is None


# ===== Lần chạy treo =====


def test_stale_run_is_marked_failed_and_no_longer_blocks():
    stale = running_run(TFIDF, minutes_ago=31)
    cache.set(training.lock_key(TFIDF), stale.id, timeout=3600)

    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)

    stale.refresh_from_db()
    assert stale.status == FAILED
    assert "Quá 30 phút" in stale.error_message
    assert stale.finished_at is not None
    assert lock_value(TFIDF) == run.id


def test_run_under_threshold_still_blocks():
    running_run(TFIDF, minutes_ago=29)
    with pytest.raises(training.TrainingRunningError):
        training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)


def test_stale_threshold_follows_settings(settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "TRAINING_STALE_MINUTES": 5}
    stale = running_run(SVD, minutes_ago=6)
    assert training.mark_stale_runs() == [stale.id]
    stale.refresh_from_db()
    assert "Quá 5 phút" in stale.error_message


def test_mark_stale_keeps_lock_of_other_run():
    stale = running_run(TFIDF, minutes_ago=40)
    cache.set(training.lock_key(TFIDF), "pending", timeout=3600)
    training.mark_stale_runs()
    stale.refresh_from_db()
    assert stale.status == FAILED
    assert lock_value(TFIDF) == "pending"


def test_result_of_run_marked_stale_during_training_is_dropped(books, _artifacts_dir):
    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    old = current_run(TFIDF)
    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)

    from recommendations import content_based

    real_build = content_based.build_tfidf_model

    def slow_build():
        # Trong lúc huấn luyện, lần chạy quá 30 phút và bị đánh dấu treo
        ModelTrainingRun.objects.filter(pk=run.pk).update(
            started_at=timezone.now() - timedelta(minutes=31)
        )
        training.mark_stale_runs()
        return real_build()

    with mock.patch.object(content_based, "build_tfidf_model", slow_build):
        result = training.execute_run(run)

    assert result.status == FAILED
    assert "Quá 30 phút" in result.error_message
    assert current_run(TFIDF) == old
    # File vừa ghi bị xóa, chỉ còn file của mô hình đang dùng
    assert files(_artifacts_dir, TFIDF) == [old.artifact_path]
    assert lock_value(TFIDF) is None


# ===== Huấn luyện, giữ mô hình cũ khi lỗi =====


def test_execute_run_success_releases_lock(books):
    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    result = training.execute_run(run)
    assert result.status == SUCCESS
    assert current_run(TFIDF) == run
    assert lock_value(TFIDF) is None


def test_failed_training_keeps_old_model_and_releases_lock(books):
    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    old = current_run(TFIDF)
    Book.objects.update(is_active=False)

    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    with pytest.raises(Exception, match="ít nhất 2 sách"):
        training.execute_run(run)

    run.refresh_from_db()
    assert run.status == FAILED
    assert current_run(TFIDF) == old
    assert get_tfidf_model().artifact_path == old.artifact_path
    assert lock_value(TFIDF) is None


def test_train_now_one_type_failing_does_not_block_other(books):
    done, errors = training.train_now([TFIDF, SVD], ModelTrainingRun.Trigger.SCHEDULE)
    assert [r.model_type for r in done] == [TFIDF]
    assert len(errors) == 1 and errors[0].startswith("Huấn luyện svd thất bại")
    assert ModelTrainingRun.objects.filter(trigger="schedule").count() == 2


def test_train_now_skips_running_type(books):
    running_run(SVD)
    done, errors = training.train_now([TFIDF, SVD], ModelTrainingRun.Trigger.SCHEDULE)
    assert [r.model_type for r in done] == [TFIDF]
    assert "SVD" in errors[0]


def test_train_command_refuses_when_running(books):
    running_run(TFIDF)
    with pytest.raises(CommandError, match="Đang có lần huấn luyện TF-IDF"):
        call_command("train_recommender", stdout=StringIO(), stderr=StringIO())
    assert ModelTrainingRun.objects.count() == 1


# ===== Dọn file mô hình cũ =====


def test_cleanup_keeps_current_and_three_previous(books, _artifacts_dir):
    for _ in range(6):
        training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)

    paths = list(
        ModelTrainingRun.objects.filter(model_type=TFIDF)
        .order_by("-finished_at", "-id")
        .values_list("artifact_path", flat=True)
    )
    assert files(_artifacts_dir, TFIDF) == sorted(paths[:4])
    assert current_run(TFIDF).artifact_path == paths[0]
    assert get_tfidf_model() is not None


def test_cleanup_follows_settings_and_ignores_other_files(books, _artifacts_dir, settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "ARTIFACTS_KEEP_PREVIOUS": 0}
    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    folder = _artifacts_dir / TFIDF
    (folder / ".dang-ghi.joblib.tmp").write_bytes(b"x")
    (folder / "ghi-chu.txt").write_text("x", newline="\n")

    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)

    assert files(_artifacts_dir, TFIDF) == [current_run(TFIDF).artifact_path]
    assert (folder / ".dang-ghi.joblib.tmp").exists()
    assert (folder / "ghi-chu.txt").exists()


def test_cleanup_never_deletes_current_model_of_other_type(books, svd_data, _artifacts_dir):
    training.train_now([SVD], ModelTrainingRun.Trigger.MANUAL)
    svd_path = current_run(SVD).artifact_path
    for _ in range(5):
        training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert files(_artifacts_dir, SVD) == [svd_path]


def test_failed_training_does_not_cleanup(books, _artifacts_dir):
    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    # File không thuộc lần chạy nào: chỉ lần huấn luyện thành công mới dọn
    (_artifacts_dir / TFIDF / "20200101T000000000000.joblib").write_bytes(b"x")
    before = files(_artifacts_dir, TFIDF)
    Book.objects.update(is_active=False)
    training.train_now([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert files(_artifacts_dir, TFIDF) == before


# ===== Gộp thay đổi sách =====


@pytest.mark.debounce
def test_changes_are_debounced_into_one_task(settings):
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        for book_id in (1, 2, 3):
            on_book_content_changed(book_id)

    apply_async.assert_called_once_with(countdown=300)
    assert cache.get(training.TFIDF_PENDING_KEY) == 1


@pytest.mark.debounce
def test_debounce_window_follows_settings(settings):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "TFIDF_DEBOUNCE_SECONDS": 60}
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        on_book_content_changed(1)
    apply_async.assert_called_once_with(countdown=60)


@pytest.mark.debounce
def test_change_after_window_schedules_again():
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        on_book_content_changed(1)
        cache.delete(training.TFIDF_PENDING_KEY)  # hết 5 phút
        on_book_content_changed(2)
    assert apply_async.call_count == 2


@pytest.mark.debounce
def test_notify_after_commit_schedules_once(django_capture_on_commit_callbacks):
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        with django_capture_on_commit_callbacks(execute=True):
            notify_books_content_changed_on_commit([5, 6, 7])
            # Chưa commit thì chưa lên lịch (request không huấn luyện, không gửi tác vụ)
            apply_async.assert_not_called()
    apply_async.assert_called_once()


@pytest.mark.debounce
def test_broker_error_does_not_break_book_change():
    with mock.patch.object(
        tasks.debounced_tfidf_task, "apply_async", side_effect=ConnectionError("broker")
    ):
        assert training.schedule_tfidf_retrain() is False
    # Lần thay đổi sau thử lên lịch lại
    assert cache.get(training.TFIDF_PENDING_KEY) is None


@pytest.mark.debounce
def test_debounced_task_trains_tfidf_with_data_change_trigger(books):
    cache.set(training.TFIDF_PENDING_KEY, 1)
    run_id = tasks.debounced_tfidf_task.delay().get()

    run = ModelTrainingRun.objects.get(pk=run_id)
    assert (run.model_type, run.trigger, run.status) == (TFIDF, "data_change", SUCCESS)
    assert cache.get(training.TFIDF_PENDING_KEY) is None
    assert lock_value(TFIDF) is None


@pytest.mark.debounce
def test_debounced_task_reschedules_when_tfidf_is_running(books):
    running_run(TFIDF)
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        assert training.run_debounced_tfidf() is None
    apply_async.assert_called_once_with(countdown=300)
    assert ModelTrainingRun.objects.count() == 1


def test_book_change_in_tests_does_not_schedule_by_default():
    # Fixture _no_tfidf_debounce: test không đánh dấu debounce không gửi tác vụ
    with mock.patch.object(tasks.debounced_tfidf_task, "apply_async") as apply_async:
        on_book_content_changed(1)
    apply_async.assert_not_called()


# ===== Tác vụ Celery, lịch Beat =====


def test_train_model_task_runs_existing_row(books):
    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert tasks.train_model_task.delay(run.id).get() == SUCCESS
    run.refresh_from_db()
    assert run.status == SUCCESS
    assert lock_value(TFIDF) is None


def test_train_model_task_failure_is_recorded(books):
    Book.objects.update(is_active=False)
    (run,) = training.start_runs([TFIDF], ModelTrainingRun.Trigger.MANUAL)
    assert tasks.train_model_task.delay(run.id).get() == FAILED
    assert lock_value(TFIDF) is None


def test_train_model_task_skips_row_no_longer_running(books):
    run = ModelTrainingRunFactory(status=FAILED)
    assert tasks.train_model_task.delay(run.id).get() is None
    assert tasks.train_model_task.delay(run.id + 999).get() is None
    run.refresh_from_db()
    assert run.status == FAILED


def test_scheduled_task_trains_both_types(books, svd_data):
    result = tasks.scheduled_training_task.delay().get()

    runs = ModelTrainingRun.objects.order_by("id")
    assert [(r.model_type, r.trigger, r.status) for r in runs] == [
        (TFIDF, "schedule", SUCCESS),
        (SVD, "schedule", SUCCESS),
    ]
    assert result == {"run_ids": [r.id for r in runs], "errors": []}


def test_beat_schedule_runs_daily_at_two():
    entry = django_settings.CELERY_BEAT_SCHEDULE["daily-recommender-training"]
    assert entry["task"] == "recommendations.tasks.scheduled_training_task"
    schedule = entry["schedule"]
    assert schedule.hour == {2}
    assert schedule.minute == {0}
    assert django_settings.CELERY_TIMEZONE == "Asia/Ho_Chi_Minh"
    assert django_settings.RECOMMENDER["DAILY_TRAINING_TIME"] == "02:00"


def test_daily_crontab_parses_and_validates():
    from config.settings import _daily_crontab

    schedule = _daily_crontab("19:45")
    assert (schedule.hour, schedule.minute) == ({19}, {45})
    for bad in ("2", "24:00", "02:60", "ab:cd", ""):
        with pytest.raises(ImproperlyConfigured):
            _daily_crontab(bad)


# ===== Xóa dữ liệu mô phỏng vô hiệu hóa SVD =====


def _home_source(user):
    client = APIClient()
    client.force_authenticate(user)
    return client.get("/api/recommendations/home").json()["source"]


def test_clear_simulated_data_disables_svd_and_hybrid_falls_back_to_cb(
    settings, _artifacts_dir, django_capture_on_commit_callbacks
):
    settings.RECOMMENDER = {**settings.RECOMMENDER, "SVD_MIN_USERS": 20, "SVD_MIN_PAIRS": 500}
    # Hai nhóm chủ đề để CB có điểm (sách giả của make_books có nội dung gần như nhau)
    themes = ["tình yêu làng quê tuổi thơ ký ức", "vũ trụ thiên văn vật lý lượng tử"]
    books = [
        BookFactory(title=f"Sách {i}", description=f"{themes[i % 2]} chương {i}") for i in range(20)
    ]
    sim_users = make_users(30, simulated=True, prefix="sim")
    rate_grid(sim_users, books)
    me = UserFactory()
    from recommendations.tests.test_collaborative import rate

    rate((me, b, 5) for b in books[0:12:2])
    training.train_now([TFIDF, SVD], ModelTrainingRun.Trigger.MANUAL)
    assert get_svd_model().has_user(me.id)
    # Có SVD: dùng CF (Hybrid, hoặc chỉ CF khi CB không có điểm với sách giả)
    assert _home_source(me) in {"hybrid", "cf"}
    cache.set(similar_cf_cache_key(books[0].id), {"ids": [1]})

    with django_capture_on_commit_callbacks(execute=True):
        output = StringIO()
        call_command("clear_simulated_data", stdout=output)

    assert "Đã ngừng dùng mô hình SVD" in output.getvalue()
    assert not User.objects.filter(is_simulated=True).exists()
    assert current_run(SVD) is None
    assert get_svd_model() is None
    run = ModelTrainingRun.objects.get(model_type=SVD)
    assert run.status == SUCCESS and run.artifact_path == ""
    assert "Ngừng dùng do xóa dữ liệu mô phỏng" in run.error_message
    assert cache.get(similar_cf_cache_key(books[0].id)) is None
    # Bộ nhớ đệm "Dành cho bạn" có đường dẫn SVD cũ nên được tính lại: Hybrid về CB
    assert _home_source(me) == "cb"
    # TF-IDF không bị ảnh hưởng
    assert get_tfidf_model() is not None
    assert lock_value(SVD) is None


def test_clear_simulated_data_refused_while_svd_training():
    make_users(2, simulated=True, prefix="sim")
    running_run(SVD)
    with pytest.raises(CommandError, match="Đang có lần huấn luyện SVD"):
        call_command("clear_simulated_data", stdout=StringIO())
    assert User.objects.filter(is_simulated=True).count() == 2


def test_clear_without_simulated_data_keeps_svd(svd_data):
    training.train_now([SVD], ModelTrainingRun.Trigger.MANUAL)
    assert clear_simulated_data() == {}
    assert get_svd_model() is not None
    assert lock_value(SVD) is None
