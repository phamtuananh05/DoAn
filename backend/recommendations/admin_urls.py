"""Đường dẫn quản trị mô hình gợi ý, gắn dưới /api/admin/recommender/ (03-api.md mục 10.3)."""

from django.urls import path

from recommendations import admin_views as views

urlpatterns = [
    path("status", views.RecommenderStatusView.as_view(), name="admin-recommender-status"),
    path("runs", views.TrainingRunListView.as_view(), name="admin-recommender-runs"),
    path("train", views.TrainView.as_view(), name="admin-recommender-train"),
]
