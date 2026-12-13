"""Đường dẫn quản trị người dùng, gắn dưới /api/admin/ (03-api.md mục 10.2)."""

from django.urls import path

from accounts import admin_views as views

urlpatterns = [
    path("users", views.AdminUserListView.as_view(), name="admin-user-list"),
    path("users/<int:pk>", views.AdminUserDetailView.as_view(), name="admin-user-detail"),
]
