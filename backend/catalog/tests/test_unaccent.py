import pytest
from django.db import connection


@pytest.mark.django_db
def test_unaccent_extension_enabled():
    with connection.cursor() as cursor:
        cursor.execute("SELECT unaccent(%s)", ["Đắc Nhân Tâm"])
        assert cursor.fetchone()[0] == "Dac Nhan Tam"
