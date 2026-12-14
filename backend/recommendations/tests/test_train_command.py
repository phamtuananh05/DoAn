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
        call_command("train_recommender", stdout=StringIO())
    assert ModelTrainingRun.objects.get().status == "failed"


def test_rejects_unknown_model():
    with pytest.raises(CommandError):
        call_command("train_recommender", "--model", "abc", stdout=StringIO())
