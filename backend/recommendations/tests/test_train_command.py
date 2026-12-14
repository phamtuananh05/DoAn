from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from catalog.factories import BookFactory
from recommendations.models import ModelTrainingRun

pytestmark = pytest.mark.django_db


def test_trains_tfidf_and_prints_summary():
    for i in range(3):
        BookFactory(title=f"Sách {i}", description=f"Nội dung riêng số {i} về chủ đề {i}.")
    out = StringIO()
    call_command("train_recommender", "--model", "tfidf", stdout=out)

    run = ModelTrainingRun.objects.get()
    assert (run.model_type, run.status, run.trigger) == ("tfidf", "success", "manual")
    text = out.getvalue()
    assert "Đã huấn luyện tfidf" in text
    assert "Số sách: 3" in text
    assert run.artifact_path in text


def test_failure_raises_command_error():
    BookFactory()
    with pytest.raises(CommandError, match="thất bại"):
        call_command("train_recommender", stdout=StringIO(), stderr=StringIO())
    assert ModelTrainingRun.objects.get().status == "failed"


def test_rejects_unknown_model():
    with pytest.raises(CommandError):
        call_command("train_recommender", "--model", "abc", stdout=StringIO())


# ===== SVD, all (B16) =====


def _svd_data():
    from recommendations.tests.test_collaborative import make_books, make_users, rate_grid

    rate_grid(make_users(50), make_books(20))


def test_trains_svd_and_prints_summary():
    _svd_data()
    out = StringIO()
    call_command("train_recommender", "--model", "svd", stdout=out)

    run = ModelTrainingRun.objects.get()
    assert (run.model_type, run.status) == ("svd", "success")
    text = out.getvalue()
    assert "Đã huấn luyện svd" in text
    assert "Sau lọc (0 vòng loại bỏ): 50 người dùng, 20 sách, 1000 cặp" in text
    assert "RMSE trên tập huấn luyện (không phải đánh giá)" in text
    assert run.artifact_path in text


def test_svd_without_enough_data_raises_command_error():
    BookFactory()
    with pytest.raises(CommandError, match="Chưa đủ dữ liệu"):
        call_command("train_recommender", "--model", "svd", stdout=StringIO(), stderr=StringIO())
    assert ModelTrainingRun.objects.get().status == "failed"


def test_all_trains_both_models():
    _svd_data()
    out = StringIO()
    call_command("train_recommender", "--model", "all", stdout=out)
    runs = ModelTrainingRun.objects.order_by("id")
    assert [(r.model_type, r.status) for r in runs] == [("tfidf", "success"), ("svd", "success")]
    assert "Đã huấn luyện tfidf" in out.getvalue()
    assert "Đã huấn luyện svd" in out.getvalue()


def test_all_continues_after_one_model_fails():
    """Thiếu dữ liệu cho SVD không chặn TF-IDF; lệnh báo lỗi sau cùng."""
    for i in range(3):
        BookFactory(title=f"Sách {i}", description=f"Nội dung riêng số {i} về chủ đề {i}.")
    out, err = StringIO(), StringIO()
    with pytest.raises(CommandError, match="svd thất bại"):
        call_command("train_recommender", "--model", "all", stdout=out, stderr=err)
    runs = ModelTrainingRun.objects.order_by("id")
    assert [(r.model_type, r.status) for r in runs] == [("tfidf", "success"), ("svd", "failed")]
    assert "Đã huấn luyện tfidf" in out.getvalue()
    assert "Chưa đủ dữ liệu" in err.getvalue()
