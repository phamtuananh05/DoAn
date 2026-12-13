"""Đường dẫn quản trị đánh giá, gắn dưới /api/admin/ (03-api.md mục 10.2)."""

from django.urls import path

from reviews import admin_views as views

urlpatterns = [
    path("reviews", views.AdminReviewListView.as_view(), name="admin-review-list"),
    path("reviews/<int:pk>", views.AdminReviewDetailView.as_view(), name="admin-review-detail"),
]
