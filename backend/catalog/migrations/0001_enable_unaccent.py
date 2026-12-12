# Bật extension unaccent của PostgreSQL để tìm kiếm không phân biệt dấu (04-goi-y.md mục 8)
from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [UnaccentExtension()]
