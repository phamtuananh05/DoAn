import pytest

from accounts.factories import AdminFactory
from recommendations.factories import ModelTrainingRunFactory
from recommendations.models import ModelTrainingRun

pytestmark = pytest.mark.django_db


def test_triggered_by_column_name():
    assert ModelTrainingRun._meta.get_field("triggered_by").column == "triggered_by"


def test_delete_admin_sets_triggered_by_null():
    run = ModelTrainingRunFactory(triggered_by=AdminFactory(), metrics={"rmse": 0.92})
    run.triggered_by.delete()
    run.refresh_from_db()
    assert run.triggered_by is None
    assert run.metrics == {"rmse": 0.92}
